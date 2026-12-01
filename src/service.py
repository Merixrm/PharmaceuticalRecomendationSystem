"""Turn the site data and the trained engine into JSON-ready views for the web API."""

import contextlib
import io
import logging
import math
import re
import time

import pandas as pd

from config import (
    NEIGHBOR_RADIUS_KM,
    FEEDBACK_DB,
    LOCAL_STORE_DB,
    MODEL_FILE,
    REBUILD_FLAG,
    FEEDBACK_IN_MODEL,
    REMINDER_LIMIT,
    REORDER_PAGE_REMINDERS,
    SUGGESTION_DIVERSITY_DECAY,
    TREND_MIN_NEIGHBORS,
    TREND_RISING_ITEMS,
    TREND_RISING_MIN_GROWTH,
    TREND_RISING_MIN_SHARE,
    TREND_WINDOW_DAYS,
)
from data_source import data_source, load_data
from database import DatabaseUnavailable
import db_store
import local_store
from engine import ProductEngine
from feedback import FeedbackStore
from site_data import load_site_data


# A season is named as a reason only when the product sells at least this
# much more than usual at this time of year (1.1 = 10% more).
REASON_MIN_SEASON_LIFT = 1.1
# A rising trend is mentioned when the buyers of the last 30 days are at
# least this many times the monthly average of the 60 days before.
REASON_MIN_TREND = 1.3
# A basket pair is described by its share of invoices when at least this
# share of the basket product's invoices had the suggestion, else by how many
# times more often than usual they are bought together.
REASON_MIN_BASKET_SHARE = 0.2
# Levels of a suggestion card by its main reason (rank < 3 is always "top").
LEVEL_BY_REASON = {"cycle": "frequent", "frequency": "frequent",
                   "neighbors": "trending", "popularity": "trending"}


# ======================================================================
# JSON helpers
# ======================================================================

# Return a plain float, or None for missing values.
def _float(value):
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(value) else value


# Return an int for whole numbers so quantities are not shown as 2.0.
def _number(value):
    value = _float(value)
    if value is None:
        return None
    return int(value) if value.is_integer() else value


# Round a score for display.
def _round(value, digits=4):
    value = _float(value)
    return None if value is None else round(value, digits)


# Convert a 0-1 feature into a whole percentage.
def _percent(value):
    return int(round(100 * (_float(value) or 0.0)))


# Write a number with Persian digits.
def _fa(value):
    return str(value).translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))


# Serialize a timestamp as ISO 8601, or None when missing.
def _date(value):
    if value is None or pd.isna(value):
        return None
    return pd.Timestamp(value).isoformat()


# Return stripped text, or None for missing or blank values.
def _text(value):
    if value is None or value is pd.NA or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return text or None


# Return a table read by src/database.py; a missing table yields an empty frame.
def _frame(frame, columns):
    return pd.DataFrame(columns=columns) if frame is None else frame


# ======================================================================
# Website data
# ======================================================================

# Read the product catalog (from src/database.py): product ID -> display fields.
# Category of a product without a therapeutic category, from a broad generic
# name such as "FOOD SUPPLEMENTS" (matched on its letters, misspellings included).
CATEGORY_BY_GENERIC_NAME = [
    (re.compile(r"FOOD ?SUPP?L"), "مکمل غذایی"),
    (re.compile(r"HERBAL"), "گياهي"),          # spelled as in the database's own category
    (re.compile(r"MEDICAL ?DEVICE"), "تجهیزات پزشکی"),
    (re.compile(r"COSMETIC"), "آرایشی و بهداشتی"),
]
OTHER_CATEGORY = "سایر"


# Return a product's catalog category: its therapeutic category, else the
# broad category of its generic name, else OTHER_CATEGORY.
def product_category(category, generic_name):
    category = _text(category)
    if category:
        return category
    letters = " ".join(re.sub(r"[^A-Z]", " ", str(generic_name or "").upper()).split())
    for pattern, name in CATEGORY_BY_GENERIC_NAME:
        if pattern.search(letters):
            return name
    return OTHER_CATEGORY


def load_catalog(products):
    frame = _frame(products, ["ProductMain_ID"])
    catalog = {}
    for row in frame.drop_duplicates("ProductMain_ID", keep="last").to_dict("records"):
        catalog[int(row["ProductMain_ID"])] = {
            "name": _text(row.get("name")),
            "generic": _text(row.get("generic_name")),
            "category": product_category(row.get("category"), row.get("generic_name")),
            "producer": _text(row.get("producer")),
            "price": _number(row.get("price_toman")),
            "consumerPrice": _number(row.get("consumer_price_toman")),
            "active": bool(row.get("is_active", True)) and not bool(row.get("is_deleted", False)),
        }
    return catalog


# Read sellable stock: (warehouse ID, product ID) -> quantity.
def load_stock(stock):
    frame = _frame(stock, ["WareHouse_ID", "ProductMain_ID", "available"])
    return {(int(w), int(p)): float(q) for w, p, q in
            frame[["WareHouse_ID", "ProductMain_ID", "available"]].itertuples(index=False)}


# Read pharmacy profiles: pharmacy ID -> profile fields and serving warehouse.
def load_pharmacies(pharmacies):
    frame = _frame(pharmacies, ["MainAccount_ID"])
    profiles = {}
    for row in frame.drop_duplicates("MainAccount_ID", keep="last").to_dict("records"):
        warehouse = _number(row.get("warehouse_id"))
        profiles[int(row["MainAccount_ID"])] = {
            "name": _text(row.get("name")),
            "address": _text(row.get("address")),
            "phone": _text(row.get("phone")),
            "mobile": _text(row.get("mobile")),
            "town": _text(row.get("town")),
            "province": _text(row.get("province")),
            "warehouseId": warehouse,
            "warehouseTitle": _text(row.get("warehouse_title")),
        }
    return profiles


# Read order headers (status, paid total) for the purchase history.
def load_orders(orders):
    frame = _frame(orders, ["SalesOrders_ID", "MainAccount_ID", "CreateDate", "status",
                            "net_amount_toman"]).copy()
    frame["CreateDate"] = pd.to_datetime(frame["CreateDate"], format="mixed")
    return frame


# Re-rank suggestions so no single category takes over the list: each
# further item of a category already chosen counts decay times less (decay=1
# keeps the model's order). category_of maps a row to its category; score
# names the row's ranking score.
def diversify(rows, category_of, decay, top_n, score="score"):
    remaining = list(rows)
    chosen, shown = [], {}
    while remaining and len(chosen) < top_n:
        best = max(range(len(remaining)), key=lambda i: (
            remaining[i][score] * decay ** shown.get(category_of(remaining[i]), 0), -i))
        row = remaining.pop(best)
        category = category_of(row)
        shown[category] = shown.get(category, 0) + 1
        chosen.append(row)
    return chosen


# ======================================================================
# Service
# ======================================================================

# Answer web requests from one in-memory model; every method returns JSON-ready data.
class RecommendationService:

    # Index sales, locations, products, stock and orders once so requests stay fast.
    # site is the site_data.SiteData of the pages; engine is the product-level
    # ProductEngine that ranks every suggestion; feedback is the FeedbackStore
    # of the users' events and votes (None keeps none).
    def __init__(self, site, catalog=None, stock=None, profiles=None, orders=None,
                 build_seconds=None, engine=None, feedback=None):
        self.site = site
        self.engine = engine
        self.feedback = feedback
        self._persona_labels = {}
        self.catalog = catalog or {}
        self.profiles = profiles or {}
        self.build_seconds = build_seconds
        self.data_source = None
        self.model_state = None    # "built" at this start, or "saved" (loaded from MODEL_FILE)
        self.model_saved_at = None

        self._stock = stock or {}
        self._stock_total = {}
        for (_, product), qty in self._stock.items():
            self._stock_total[product] = self._stock_total.get(product, 0) + qty
        self._popularity = site.popularity
        self._recommendable = {p for products in site.generic_to_products.values() for p in products}
        listed = {p for p, info in self.catalog.items() if info["active"]} | self._recommendable
        self._product_order = sorted(listed, key=lambda p: (-self._popularity.get(p, 0), p))
        self._generic_names = self._build_generic_names()

        sales = site.sales
        self._sales = sales
        self._sales_rows = sales.groupby("MainAccount_ID").indices
        self._invoice_counts = sales.groupby("MainAccount_ID")["SalesOrders_ID"].nunique().to_dict()
        self._pharmacy_order = sorted(
            self._invoice_counts, key=lambda pharmacy: (-self._invoice_counts[pharmacy], pharmacy)
        )

        self._orders = orders if orders is not None else load_orders(None)
        self._order_rows = self._orders.groupby("MainAccount_ID").indices if not self._orders.empty else {}

        customers = site.customers.drop_duplicates("MainAccount_ID")
        self._locations = {
            int(pharmacy): (lat, lon)
            for pharmacy, lat, lon in customers[
                ["MainAccount_ID", "LatitudePoint", "LongitudePoint"]
            ].itertuples(index=False)
        }
        end = pd.Timestamp(site.reference_date) if not pd.isna(site.reference_date) else None
        window = pd.Timedelta(days=TREND_WINDOW_DAYS)
        # Trends compare the last TREND_WINDOW_DAYS with the same length before them.
        self._recent = self._build_recent_purchases(sales, end, window)
        self._previous = self._build_recent_purchases(
            sales, end - window if end is not None else None, window)

    # The saved model leaves out the feedback connection (opened again on loading).
    def __getstate__(self):
        return {**self.__dict__, "feedback": None}

    # Start the service: load the saved model in seconds when there is one for
    # this code and no rebuild was asked (scripts/refresh_data.sh asks one);
    # otherwise read fresh data from DATA_SOURCE, save it in the local store,
    # train, and save the model. When the database can't be reached, keep the
    # saved model, or train on the local store's data; the rebuild is then
    # tried again at the next start.
    @classmethod
    def start(cls, *, feedback_path=FEEDBACK_DB, model_path=MODEL_FILE, store_path=LOCAL_STORE_DB,
              rebuild_flag=REBUILD_FLAG, log=None):
        log = log or logging.getLogger("rec-api").info
        rebuild = local_store.rebuild_requested(rebuild_flag)
        saved = local_store.load_model(model_path, store_path, log=log)
        if saved is not None and not rebuild:
            log("Loaded the saved model.")
            return saved._attach(feedback_path, store_path)

        origin = data_source()
        try:
            source = load_data(origin, log=log)
        except DatabaseUnavailable as error:
            if saved is not None:
                log(f"{error} Serving the saved model; the rebuild is tried at the next start.")
                return saved._attach(feedback_path, store_path)
            source = local_store.load_data(store_path)
            if source is None:
                raise
            log(f"{error} Training on the data saved in the local store.")
            origin = "local"
        else:
            log("Saving the data in the local store ...")
            local_store.save_data(source, origin, store_path)

        log("Training the model ...")
        service = cls.build(source, origin=origin, feedback_path=feedback_path)
        log("Saving the model ...")
        local_store.save_model(service, model_path, store_path)
        if origin != "local":
            local_store.clear_rebuild(rebuild_flag)
        service.model_state = "built"
        service.model_saved_at = local_store.store_info(store_path).get("model_saved_at")
        # The new outputs in the database schema (DB_STORE_SCHEMA), written in
        # the background while the website already serves them.
        db_store.export_in_background(service, log=log)
        return service

    # Reconnect a loaded model to the feedback log and note where it came from.
    def _attach(self, feedback_path, store_path):
        self.feedback = FeedbackStore(feedback_path)
        self.model_state = "saved"
        self.model_saved_at = local_store.store_info(store_path).get("model_saved_at")
        return self

    # Read the data from the configured DATA_SOURCE (or take source, a
    # database.SourceData, read from origin) and train the engine on it.
    @classmethod
    def build(cls, source=None, *, origin="given", verbose=False, feedback_path=FEEDBACK_DB):
        started = time.monotonic()
        feedback = FeedbackStore(feedback_path)
        if source is None:
            origin = data_source()
            source = load_data(origin, log=print if verbose else (lambda _message: None))
        # Loading prints progress tables; keep them out of server logs.
        output = contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())
        with output:
            site = load_site_data(source)
            # The cleaned copy in site.sales is kept; the raw lines are not needed any more.
            source.sales = None
            allowed = set(site.sales["ProductMain_ID"].unique()) - site.blocked
            engine = ProductEngine(site.sales, site.neighbor_dict, allowed, verbose=verbose,
                                   feedback=feedback.events() if FEEDBACK_IN_MODEL else None)
        service = cls(site, load_catalog(source.products), load_stock(source.stock),
                      load_pharmacies(source.pharmacies), load_orders(source.orders), engine=engine,
                      feedback=feedback)
        service.build_seconds = round(time.monotonic() - started, 1)
        service.data_source = origin
        return service

    # Name each generic group by its generic name, or by its only product's name.
    def _build_generic_names(self):
        names = {}
        for generic, products in self.site.generic_to_products.items():
            for product in products:
                info = self.catalog.get(product, {})
                name = info.get("generic") if generic.startswith("GEN-") else info.get("name")
                if name:
                    names[generic] = name
                    break
        return names

    # Per pharmacy, the generics and categories it bought in the window before
    # end with the number of order days of each, and its number of order days
    # in that time ("days"), for trends.
    def _build_recent_purchases(self, train_data, end, window):
        if train_data.empty or end is None:
            return {}
        dates = train_data["CreateDate"]
        recent = train_data.loc[(dates > end - window) & (dates <= end),
                                ["MainAccount_ID", "ProductMain_ID", "Generic_ID", "CreateDate"]]
        recent = recent.assign(day=recent["CreateDate"].dt.normalize())
        categories = {product: info["category"] for product, info in self.catalog.items()}
        recent = recent.assign(category=recent["ProductMain_ID"].map(categories))
        purchases = {pharmacy: {"generics": {}, "categories": {}, "days": count}
                     for pharmacy, count in recent.groupby("MainAccount_ID")["day"].nunique().items()}
        for column, key in (("Generic_ID", "generics"), ("category", "categories")):
            days = (recent.dropna(subset=[column]).drop_duplicates(["MainAccount_ID", column, "day"])
                    .groupby(["MainAccount_ID", column]).size())
            for (pharmacy, value), count in days.items():
                purchases[pharmacy][key][value] = count
        return purchases

    # ------------------------------------------------------------------
    # Stock
    # ------------------------------------------------------------------

    # Stock of a product for a pharmacy: its serving warehouse, or all warehouses
    # when the pharmacy has no known warehouse or no pharmacy is given.
    def stock_for(self, pharmacy_id, product_id):
        if not self._stock:
            return None
        warehouse = self.profiles.get(pharmacy_id, {}).get("warehouseId") if pharmacy_id is not None else None
        if warehouse is None:
            return self._stock_total.get(int(product_id), 0)
        return self._stock.get((int(warehouse), int(product_id)), 0)

    # ------------------------------------------------------------------
    # Model and pharmacy information
    # ------------------------------------------------------------------

    # Summarize the loaded model and its data.
    def meta(self):
        dates = self._sales["CreateDate"]
        return {
            "referenceDate": _date(self.site.reference_date),
            "dataStartDate": _date(dates.min()) if not dates.empty else None,
            "dataEndDate": _date(dates.max()) if not dates.empty else None,
            "pharmacyCount": len(self._invoice_counts),
            "productCount": len(self._product_order),
            "genericCount": len(self.site.generic_to_products),
            "ruleCount": len(self.site.rules_list),
            "catalogProductCount": len(self.catalog),
            "syntheticGenerics": False,
            "engine": "product" if self.engine is not None else "generic",
            "currency": "toman",
            "neighborRadiusKm": NEIGHBOR_RADIUS_KM,
            "trendMinNeighbors": TREND_MIN_NEIGHBORS,
            "buildSeconds": self.build_seconds,
            "dataSource": self.data_source,   # "database", "csv" or "local": where the data was read
            "model": getattr(self, "model_state", None),   # "built" at this start or "saved"
            "modelSavedAt": getattr(self, "model_saved_at", None),
        }

    # A pharmacy is known if it is a customer or has sales.
    def has_pharmacy(self, pharmacy_id):
        return (pharmacy_id in self._locations or pharmacy_id in self._sales_rows
                or pharmacy_id in self.profiles)

    # Return the cleaned sales rows of one pharmacy.
    def _pharmacy_sales(self, pharmacy_id):
        rows = self._sales_rows.get(pharmacy_id)
        return self._sales.iloc[rows] if rows is not None else self._sales.iloc[0:0]

    # Short description of a pharmacy for lists and the header.
    def _pharmacy_summary(self, pharmacy_id):
        profile = self.profiles.get(pharmacy_id, {})
        return {
            "id": int(pharmacy_id),
            "name": profile.get("name") or f"داروخانه {int(pharmacy_id)}",
            "town": profile.get("town"),
            "invoiceCount": int(self._invoice_counts.get(pharmacy_id, 0)),
            "neighborCount": len(self.site.neighbor_dict.get(pharmacy_id, [])),
        }

    # List pharmacies with sales, most active first, filtered by ID or name.
    def pharmacies(self, query="", limit=20):
        query = str(query).strip()
        ids = self._pharmacy_order
        if query:
            ids = [p for p in ids if query in str(int(p))
                   or query in (self.profiles.get(p, {}).get("name") or "")]
        return {"total": len(ids),
                "items": [self._pharmacy_summary(p) for p in ids[:max(0, limit)]]}

    # Describe one pharmacy, or return None when it is unknown.
    def pharmacy(self, pharmacy_id):
        if not self.has_pharmacy(pharmacy_id):
            return None
        latitude, longitude = self._locations.get(pharmacy_id, (None, None))
        rows = self._pharmacy_sales(pharmacy_id)
        profile = self.profiles.get(pharmacy_id, {})
        orders = self._order_rows.get(pharmacy_id)
        return {
            **self._pharmacy_summary(pharmacy_id),
            "address": profile.get("address"),
            "phone": profile.get("phone"),
            "mobile": profile.get("mobile"),
            "province": profile.get("province"),
            "warehouseId": profile.get("warehouseId"),
            "warehouseTitle": profile.get("warehouseTitle"),
            "latitude": _float(latitude),
            "longitude": _float(longitude),
            "orderCount": len(orders) if orders is not None else 0,
            "productCount": int(rows["ProductMain_ID"].nunique()),
            "firstPurchaseDate": _date(rows["CreateDate"].min()) if not rows.empty else None,
            "lastPurchaseDate": _date(rows["CreateDate"].max()) if not rows.empty else None,
            "hasTrainingHistory": self.engine is not None and pharmacy_id in self.engine.by_pharmacy,
        }

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------

    # Describe a product for a pharmacy (its warehouse stock) or in general.
    def product_view(self, product_id, pharmacy_id=None):
        product_id = int(product_id)
        info = self.catalog.get(product_id, {})
        generic_id = self.site.product_to_generic.get(product_id)
        stock = self.stock_for(pharmacy_id, product_id)
        return {
            "id": product_id,
            "name": info.get("name") or f"کالای {product_id}",
            "generic": info.get("generic") or self._generic_names.get(generic_id),
            "genericId": generic_id,
            "category": info.get("category", OTHER_CATEGORY),
            "categoryId": info.get("category", OTHER_CATEGORY),
            "brand": info.get("producer"),
            "producer": info.get("producer"),
            "price": info.get("price"),
            "consumerPrice": info.get("consumerPrice"),
            "stock": _number(stock),
            "inStock": None if stock is None else stock > 0,
            "active": info.get("active", True),
            "popularity": int(self._popularity.get(product_id, 0)),
            "hasCatalogInfo": bool(info),
            "seed": product_id % 997,
        }

    # Text searched by the product list.
    def _search_text(self, product_id):
        info = self.catalog.get(product_id, {})
        return " ".join(str(part) for part in (
            product_id, info.get("name") or "", info.get("generic") or "", info.get("producer") or "",
        ))

    # List active products, most purchased first, with the pharmacy's stock if given.
    def products(self, query="", limit=24, offset=0, pharmacy_id=None, category=None):
        query = str(query).strip()
        ids = self._product_order
        if category:
            ids = [p for p in ids if self.catalog.get(p, {}).get("category", OTHER_CATEGORY) == category]
        if query:
            ids = [p for p in ids if query in self._search_text(p)]
        page = ids[max(0, offset):max(0, offset) + max(0, limit)]
        return {"total": len(ids), "items": [self.product_view(p, pharmacy_id) for p in page]}

    # The categories of the recommendable products with their product counts,
    # largest first and OTHER_CATEGORY last, for the website's category filter.
    def categories(self):
        counts = {}
        for product in self._product_order:
            category = self.catalog.get(product, {}).get("category", OTHER_CATEGORY)
            counts[category] = counts.get(category, 0) + 1
        ordered = sorted(counts.items(), key=lambda item: (item[0] == OTHER_CATEGORY, -item[1], item[0]))
        return {"items": [{"name": name, "productCount": count} for name, count in ordered]}

    # Describe one product and the recommendable products of its generic group.
    def product(self, product_id, pharmacy_id=None):
        if product_id not in self.site.product_to_generic and product_id not in self.catalog:
            return None
        generic_id = self.site.product_to_generic.get(product_id)
        alternatives = [p for p in self.site.generic_to_products.get(generic_id, []) if p != product_id]
        return {
            "product": self.product_view(product_id, pharmacy_id),
            "alternatives": [self.product_view(p, pharmacy_id) for p in alternatives],
        }

    # ------------------------------------------------------------------
    # Recommendations
    # ------------------------------------------------------------------

    # Return whether a product can be offered to the pharmacy: in stock at its
    # serving warehouse (anything goes when no stock was read).
    def _available(self, pharmacy_id):
        if not self._stock:
            return None
        return lambda product: (self.stock_for(pharmacy_id, product) or 0) > 0

    # Return the products not to suggest to the pharmacy: those it disliked.
    def _disliked(self, pharmacy_id):
        return self.feedback.disliked(pharmacy_id) if self.feedback is not None else set()

    # Convert one engine row into the structure rendered by suggestion cards:
    # its reasons as keys ("reasons"), sentences ("reasonTexts") and with
    # their share of the score ("reasonDetails"), most important first, and
    # the pharmacy's vote on it ("vote": "like", "dislike" or None).
    def _recommendation_view(self, pharmacy_id, row, rank, sectioned=False, votes=None):
        product_id = row["product_id"]
        details = [{"code": reason["code"], "percent": _percent(reason["share"]), "text": text}
                   for reason in row["reasons"]
                   if (text := self._reason_text(pharmacy_id, reason)) is not None]
        if not details:
            details = [{"code": "pattern", "percent": 100,
                        "text": "بر اساس الگوی خرید داروخانه شما پیشنهاد شده است"}]
        view = {
            "id": f"{row['recommendation_type']}-{product_id}",
            "type": row["recommendation_type"],
            "rank": rank,
            "productId": product_id,
            "genericId": self.site.product_to_generic.get(product_id),
            "score": _round(row["score"]),
            "product": self.product_view(product_id, pharmacy_id),
            "reasons": [detail["code"] for detail in details],
            "reasonTexts": [detail["text"] for detail in details],
            "reasonDetails": details,
            "vote": (votes or {}).get(product_id),
        }
        if row["recommendation_type"] == "reorder":
            view.update({
                "level": "reorder",
                "section": "reorder",
                "daysUntilDue": int(row["days_until_due"]),
                "lastPurchaseDate": _date(row["last_purchase_date"]),
                "dueDate": _date(row["due_date"]),
                "intervalDays": _number(round(row["interval_days"])),
                "overdueDays": int(row["overdue_days"]),
                "purchaseCount": int(row["purchases"]),
                "usualProduct": None,
            })
            return view
        main = details[0]["code"]
        level = "top" if rank < 3 else LEVEL_BY_REASON.get(main, "recommended")
        section = None
        if sectioned:
            if main in ("basket", "rules"):
                section = "association"
            elif any(r["code"] in ("cycle", "frequency") for r in row["reasons"]):
                section = "history"
            else:
                section = "nearby"
        view.update({"level": level, "section": section})
        return view

    # The Persian sentence for one engine reason, with its figures, or None
    # when it must not be shown (too few neighbors to stay anonymous, or a
    # season effect too small to mention).
    def _reason_text(self, pharmacy_id, reason):
        code, values = reason["code"], reason["values"]
        if code == "cycle":
            since = values.get("days_since_last")
            interval = values.get("interval_days")
            if since is None:
                return None
            if interval:
                text = (f"حدوداً هر {_fa(round(interval))} روز این محصول را سفارش می‌دهید "
                        f"و {_fa(round(since))} روز از آخرین سفارش آن گذشته است")
                return text + ("؛ زمان سفارش بعدی رسیده است" if since >= interval
                               else "؛ زمان سفارش بعدی نزدیک است" if since >= 0.7 * interval else "")
            return f"{_fa(round(since))} روز از آخرین خرید این محصول گذشته است"
        if code == "frequency":
            if not values.get("purchases"):
                return None
            text = f"در یک سال گذشته {_fa(values['purchases'])} بار این محصول را خریده‌اید"
            if values.get("purchases_90"):
                text += f"، {_fa(values['purchases_90'])} بار در ۳ ماه اخیر"
            return text
        if code == "similar":
            return (f"{_fa(_percent(values['share']))}٪ داروخانه‌هایی که الگوی خریدشان شبیه شماست، "
                    "این محصول را در ۳ ماه اخیر خریده‌اند")
        if code == "persona":
            label = self._persona_label(values.get("persona"))
            if label:
                return (f"با الگوی خرید داروخانه شما همخوانی دارد: داروخانه‌هایی که مثل شما "
                        f"«{label}» می‌خرند، این محصول را هم زیاد می‌خرند")
            return "با الگوی خرید داروخانه شما همخوانی دارد"
        if code == "neighbors":
            if (values.get("neighbors") or 0) < TREND_MIN_NEIGHBORS or values.get("share") is None:
                return None
            return (f"{_fa(_percent(values['share']))}٪ داروخانه‌های اطراف شما (تا شعاع "
                    f"{_fa(NEIGHBOR_RADIUS_KM)} کیلومتر) این محصول را در ۳ ماه اخیر خریده‌اند")
        if code == "popularity":
            text = f"{_fa(values['pharmacies'])} داروخانه این محصول را در ۳ ماه اخیر خریده‌اند"
            if (values.get("trend") or 0) >= REASON_MIN_TREND:
                text += " و خرید آن رو به افزایش است"
            return text
        if code == "feedback":
            if values.get("own_vote") == 1:
                return "قبلاً این پیشنهاد را پسندیده‌اید"
            if values.get("like_share") is not None:
                return (f"{_fa(_percent(values['like_share']))}٪ رأی داروخانه‌های دیگر به این "
                        "پیشنهاد مثبت بوده است")
            return None
        if code == "season":
            lift = values.get("lift")
            if lift is None or lift < REASON_MIN_SEASON_LIFT:
                return None
            return (f"در همین موقع از سال گذشته، این محصول حدود {_fa(_percent(lift - 1))}٪ "
                    "بیشتر از معمول خریده شد")
        if code == "basket":
            if values.get("product") is None:
                return None
            name = self._name(values["product"])
            if values["share"] < REASON_MIN_BASKET_SHARE and (values.get("lift") or 0) >= 2:
                return (f"همراه «{name}» حدود {_fa(round(values['lift']))} برابر بیشتر از معمول "
                        "خریده می‌شود")
            return (f"{_fa(_percent(values['share']))}٪ سفارش‌هایی که «{name}» "
                    "داشته‌اند، این محصول را هم داشته‌اند")
        if code == "rules":
            products = values.get("products") or []
            if len(products) < 2:
                return None
            return (f"در {_fa(_percent(values['confidence']))}٪ سفارش‌هایی که «{self._name(products[0])}» و "
                    f"«{self._name(products[1])}» با هم بوده‌اند، این محصول هم بوده است")
        return None

    # Display name of a product.
    def _name(self, product_id):
        return self.catalog.get(int(product_id), {}).get("name") or f"کالای {int(product_id)}"

    # Name a buying persona by the two catalog categories most common among
    # its most typical products, or None when they have no known category.
    def _persona_label(self, persona):
        if persona is None or self.engine is None:
            return None
        if persona not in self._persona_labels:
            counts = {}
            for product in self.engine.persona_products(persona):
                category = self.catalog.get(product, {}).get("category", OTHER_CATEGORY)
                if category != OTHER_CATEGORY:
                    counts[category] = counts.get(category, 0) + 1
            top = sorted(counts, key=lambda c: (-counts[c], c))[:2]
            self._persona_labels[persona] = " و ".join(top) or None
        return self._persona_labels[persona]

    # Convert engine rows, ranking regular suggestions separately from reminders.
    def _views(self, pharmacy_id, rows, sectioned=False):
        votes = self.feedback.votes(pharmacy_id) if self.feedback is not None else {}
        views = []
        rank = 0
        for row in rows:
            views.append(self._recommendation_view(pharmacy_id, row, rank, sectioned, votes))
            if row["recommendation_type"] == "regular":
                rank += 1
        return views

    # Homepage suggestions: the due reminders first, then up to top_n regular
    # items, none of them suggested for the pharmacy's own buying cycle (those
    # are reorder reminders only).
    # The regular items are drawn from twice as many candidates and re-ranked
    # so that one category does not fill the list (SUGGESTION_DIVERSITY_DECAY).
    # Products the pharmacy disliked are left out of every list.
    def suggestions(self, pharmacy_id, top_n=12):
        available = self._available(pharmacy_id)
        disliked = self._disliked(pharmacy_id)
        reminders = self.engine.reminders(pharmacy_id, REMINDER_LIMIT, available, exclude=disliked)
        rows = self.engine.homepage(pharmacy_id, 2 * top_n, available, without_cycle=True,
                                    exclude=disliked | {r["product_id"] for r in reminders})
        regular = diversify(rows, self._row_category, SUGGESTION_DIVERSITY_DECAY, top_n)
        return {"items": self._views(pharmacy_id, reminders + regular)}

    # Catalog category of an engine row's product.
    def _row_category(self, row):
        return self.catalog.get(row["product_id"], {}).get("category", OTHER_CATEGORY)

    # Basket suggestions: the due reminders not in the basket, then up to top_n
    # additions, each tagged with the page section it belongs to.
    def cross_sell(self, pharmacy_id, basket, top_n=12):
        basket = [int(product) for product in basket]
        available = self._available(pharmacy_id)
        disliked = self._disliked(pharmacy_id)
        reminders = self.engine.reminders(pharmacy_id, REMINDER_LIMIT, available,
                                          exclude=disliked | set(basket))
        rows = self.engine.cross_sell(pharmacy_id, basket, top_n, available,
                                      exclude=disliked | {r["product_id"] for r in reminders})
        return {"items": self._views(pharmacy_id, reminders + rows, sectioned=True)}

    # The reorder page, one list: the due reminders and the other products the
    # pharmacy buys on a cycle that are due soon or became due recently, the
    # longest overdue first.
    def reorders(self, pharmacy_id):
        available = self._available(pharmacy_id)
        disliked = self._disliked(pharmacy_id)
        rows = self.engine.reminders(pharmacy_id, REORDER_PAGE_REMINDERS, available, exclude=disliked)
        rows += self.engine.upcoming(pharmacy_id, available=available,
                                     exclude=disliked | {r["product_id"] for r in rows})
        for row in rows:
            row["recommendation_type"] = "reorder"
        rows.sort(key=lambda row: (row["days_until_due"], -row["score"]))
        return {"items": self._views(pharmacy_id, rows)}

    # ------------------------------------------------------------------
    # Feedback
    # ------------------------------------------------------------------

    # Store the website's events of one pharmacy (see feedback.EVENTS) and
    # return how many were stored.
    def record_events(self, pharmacy_id, events):
        if self.feedback is None:
            return {"stored": 0}
        return {"stored": self.feedback.record(pharmacy_id, events)}

    # The pharmacy's current votes, {product ID: "like" or "dislike"}.
    def votes(self, pharmacy_id):
        votes = self.feedback.votes(pharmacy_id) if self.feedback is not None else {}
        return {"items": {str(product): vote for product, vote in votes.items()}}

    # ------------------------------------------------------------------
    # History, trends and rules
    # ------------------------------------------------------------------

    # Past orders of a pharmacy, newest first, with their paid lines.
    def history(self, pharmacy_id, limit=20, offset=0):
        rows = self._pharmacy_sales(pharmacy_id)
        lines = (
            rows.groupby(["SalesOrders_ID", "ProductMain_ID"], sort=False)
            .agg(qty=("Qty", "sum"), date=("CreateDate", "min"))
            .reset_index()
        ) if not rows.empty else pd.DataFrame(columns=["SalesOrders_ID", "ProductMain_ID", "qty", "date"])
        order_rows = self._order_rows.get(pharmacy_id)
        if order_rows is not None:
            orders = self._orders.iloc[order_rows][["SalesOrders_ID", "CreateDate", "status", "net_amount_toman"]]
            orders = orders.rename(columns={"CreateDate": "date"})
        else:
            # Without order headers, derive orders from the sales lines.
            orders = lines.groupby("SalesOrders_ID", as_index=False)["date"].min()
            orders["status"] = None
            orders["net_amount_toman"] = None
        if orders.empty:
            return {"total": 0, "items": []}
        orders = orders.sort_values(["date", "SalesOrders_ID"], ascending=False)
        page = orders.iloc[max(0, offset):max(0, offset) + max(0, limit)]
        page_lines = lines[lines["SalesOrders_ID"].isin(page["SalesOrders_ID"])]
        lines_by_order = dict(tuple(page_lines.groupby("SalesOrders_ID")))

        items = []
        for order_id, date, status, total in page.itertuples(index=False):
            order_lines = [
                {"product": self.product_view(product_id, pharmacy_id), "qty": _number(qty)}
                for product_id, qty in lines_by_order.get(order_id, pd.DataFrame(
                    columns=["ProductMain_ID", "qty"]))[["ProductMain_ID", "qty"]].itertuples(index=False)
            ]
            items.append({
                "id": int(order_id),
                "date": _date(date),
                "status": _text(status),
                "itemCount": len(order_lines),
                "totalQty": _number(sum(line["qty"] for line in order_lines)) if order_lines else 0,
                "totalPrice": _number(total),
                "lines": order_lines,
            })
        return {"total": len(orders), "items": items}

    # What nearby pharmacies bought in the last TREND_WINDOW_DAYS: per generic
    # and category, the share of the area's orders that included it (ranked by
    # it), how many of the active neighbors (those that bought anything in that
    # time) bought it, its change against the TREND_WINDOW_DAYS before, and the
    # pharmacy's own share for comparison. scope "bought" / "not_bought" keeps
    # the generics the pharmacy ever bought / never bought; "rising" lists the
    # generics whose share grew most. Hidden when too few neighbors are active
    # for the shares to stay anonymous.
    def nearby_trends(self, pharmacy_id, top_n=10, scope="all"):
        neighbors = self.site.neighbor_dict.get(pharmacy_id, [])
        active = [n for n in neighbors if n in self._recent]
        result = {
            "radiusKm": NEIGHBOR_RADIUS_KM,
            "neighborCount": len(neighbors),
            "activeNeighborCount": len(active),
            "windowDays": TREND_WINDOW_DAYS,
            "minNeighbors": TREND_MIN_NEIGHBORS,
            "hidden": len(active) < TREND_MIN_NEIGHBORS,
            "scope": scope,
            "counts": {"all": 0, "bought": 0, "not_bought": 0},
            "items": [],
            "rising": [],
            "categories": [],
        }
        if result["hidden"]:
            return result

        # Order days per key of the active neighbors in a window, their buyers
        # and the window's total order days.
        def totals(purchases, kind):
            buyers, days = {}, {}
            for neighbor in active:
                for key, count in purchases.get(neighbor, {}).get(kind, {}).items():
                    buyers[key] = buyers.get(key, 0) + 1
                    days[key] = days.get(key, 0) + count
            return buyers, days, sum(purchases.get(n, {}).get("days", 0) for n in active)

        buyers, days, area_days = totals(self._recent, "generics")
        _, before, before_days = totals(self._previous, "generics")
        own_rows = self._pharmacy_sales(pharmacy_id)
        own_ever = set(own_rows["Generic_ID"].dropna())
        own = self._recent.get(pharmacy_id, {"generics": {}, "days": 0})
        order = sorted(days, key=lambda key: (-days[key], -buyers[key], str(key)))
        result["counts"] = {"all": len(order),
                            "bought": sum(g in own_ever for g in order),
                            "not_bought": sum(g not in own_ever for g in order)}

        # One trend row for a generic, or None when none of its products can be offered.
        def row(generic_id):
            product = self._select_product(pharmacy_id, generic_id, own_rows)
            if product is None:
                return None
            shares = self._trend_shares(buyers[generic_id], len(active), days[generic_id], area_days)
            own_days = own["generics"].get(generic_id, 0)
            own_percent = round(100 * own_days / own["days"], 1) if own["days"] else 0.0
            return {
                "genericId": generic_id,
                "genericName": self._generic_names.get(generic_id),
                **shares,
                **self._trend_change(days[generic_id], area_days, before.get(generic_id, 0), before_days),
                "boughtBySelf": generic_id in own_ever,
                "yourOrderPercent": own_percent,
                # The pharmacy orders it in less than half as many of its orders as the area.
                "belowArea": generic_id in own_ever and own_percent < shares["orderPercent"] / 2,
                "product": self.product_view(product, pharmacy_id),
            }

        keep = {"all": lambda g: True, "bought": lambda g: g in own_ever,
                "not_bought": lambda g: g not in own_ever}.get(scope, lambda g: True)
        for generic_id in order:
            if len(result["items"]) >= top_n:
                break
            if keep(generic_id) and (item := row(generic_id)) is not None:
                result["items"].append(item)

        # Rising: bought by enough neighbors not to single one out; new ones
        # (not bought in the window before) first, then by growth.
        min_buyers = max(TREND_MIN_NEIGHBORS, round(TREND_RISING_MIN_SHARE * len(active)))
        changes = {g: self._trend_change(days[g], area_days, before.get(g, 0), before_days)
                   for g in order if buyers[g] >= min_buyers}
        rising = [g for g, change in changes.items()
                  if change["isNew"] or (change["growthPercent"] or 0) >= TREND_RISING_MIN_GROWTH]
        rising.sort(key=lambda g: (not changes[g]["isNew"], -(changes[g]["growthPercent"] or 0),
                                   -days[g], str(g)))
        for generic_id in rising:
            if len(result["rising"]) >= TREND_RISING_ITEMS:
                break
            if (item := row(generic_id)) is not None:
                result["rising"].append(item)

        cat_buyers, cat_days, _ = totals(self._recent, "categories")
        order = sorted(cat_days, key=lambda key: (-cat_days[key], -cat_buyers[key], str(key)))
        result["categories"] = [
            {"name": name, **self._trend_shares(cat_buyers[name], len(active), cat_days[name], area_days)}
            for name in order if name != OTHER_CATEGORY][:8]
        for items in (result["items"], result["rising"], result["categories"]):
            top = max((item["orderPercent"] for item in items), default=0) or 1
            for item in items:
                item["barPercent"] = round(100 * item["orderPercent"] / top)
        return result

    # The product shown for a generic in the trends: of its products in stock
    # for the pharmacy, the one the pharmacy bought most (own_rows are its
    # sales rows), else the most popular; None when none is in stock.
    def _select_product(self, pharmacy_id, generic_id, own_rows):
        available = self._available(pharmacy_id)
        products = [p for p in self.site.generic_to_products.get(generic_id, [])
                    if available is None or available(p)]
        if not products:
            return None
        bought = own_rows["ProductMain_ID"].value_counts()
        return max(products, key=lambda p: (bought.get(p, 0), self._popularity.get(p, 0), -p))

    # Change of a share of the area's order days against the window before:
    # "growthPercent" (None when it was not bought before) and "isNew".
    @staticmethod
    def _trend_change(days, area_days, before, before_days):
        if not before_days or not area_days:
            return {"growthPercent": None, "isNew": False}
        if before == 0:
            return {"growthPercent": None, "isNew": bool(days)}
        now, then = days / area_days, before / before_days
        return {"growthPercent": round(100 * (now / then - 1)), "isNew": False}

    # The two trend measures of a generic or category: "percent" of the active
    # neighbors ("buyers" of "activeNeighbors") that bought it, and
    # "orderPercent", the share of the area's order days that included it.
    @staticmethod
    def _trend_shares(buyers, active, order_days, area_days):
        return {"share": _round(buyers / active), "percent": _percent(buyers / active),
                "buyers": buyers, "orderDays": order_days,
                "orderPercent": round(100 * order_days / area_days, 1) if area_days else 0.0}

    # Strongest association rules between generic groups, with readable names.
    def rules(self, limit=50, min_lift=0.0):
        rules = [rule for rule in self.site.rules_list if rule["lift"] >= min_lift]
        rules.sort(key=lambda rule: (-rule["lift"], -rule["confidence"]))

        # Name and ID of each generic in a rule side.
        def side(generics):
            return [{"id": g, "name": self._generic_names.get(g)} for g in sorted(generics)]

        return {
            "total": len(rules),
            "items": [
                {
                    "antecedents": side(rule["antecedents"]),
                    "consequents": side(rule["consequents"]),
                    "support": _round(rule["support"], 6),
                    "confidence": _round(rule["confidence"]),
                    "lift": _round(rule["lift"]),
                }
                for rule in rules[:max(0, limit)]
            ],
        }
