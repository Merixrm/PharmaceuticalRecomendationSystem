"""Turn the trained recommendation artifacts into JSON-ready views for the web API."""

import contextlib
import io
import math
import re
import time
from pathlib import Path

import pandas as pd

from config import (
    NEIGHBOR_RADIUS_KM,
    ORDERS_CSV,
    PHARMACIES_CSV,
    PRODUCTS_CSV,
    STOCK_CSV,
    REORDER_PAGE_REMINDERS,
    SUGGESTION_DIVERSITY_DECAY,
    TREND_MIN_NEIGHBORS,
    TREND_RISING_ITEMS,
    TREND_RISING_MIN_GROWTH,
    TREND_RISING_MIN_SHARE,
    TREND_WINDOW_DAYS,
)
from homepage import diversify
from pipeline import build_pipeline
from temporal import resolve_request_date


# Thresholds for showing a reason (see RecommendationService._reasons): the
# basket's co-occurrence share, the pharmacy's own invoices with the generic,
# and the share of nearby pharmacies that bought it.
REASON_MIN_BASKET_SCORE = 0.05
REASON_MIN_OWN_PURCHASES = 3
REASON_MIN_NEIGHBOR_SHARE = 0.3
MAX_REASONS = 2

# Cross-selling page sections, chosen by the strongest weighted component.
CROSS_SELL_SECTIONS = {"rule": "association", "self": "history", "neighbor": "nearby"}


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


# Serialize a timestamp as ISO 8601, or None when missing.
def _date(value):
    if value is None or pd.isna(value):
        return None
    return pd.Timestamp(value).isoformat()


# Return stripped text, or None for missing or blank values.
def _text(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return text or None


# Read a CSV written by src/db_export.py; a missing file yields an empty frame.
def _read(path, columns):
    if path is None or not Path(path).exists():
        return pd.DataFrame(columns=columns)
    return pd.read_csv(path, low_memory=False)


# ======================================================================
# Website data
# ======================================================================

# Read the exported product catalog: product ID -> display fields.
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


def load_catalog(path=PRODUCTS_CSV):
    frame = _read(path, ["ProductMain_ID"])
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
def load_stock(path=STOCK_CSV):
    frame = _read(path, ["WareHouse_ID", "ProductMain_ID", "available"])
    return {(int(w), int(p)): float(q) for w, p, q in
            frame[["WareHouse_ID", "ProductMain_ID", "available"]].itertuples(index=False)}


# Read pharmacy profiles: pharmacy ID -> profile fields and serving warehouse.
def load_pharmacies(path=PHARMACIES_CSV):
    frame = _read(path, ["MainAccount_ID"])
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
def load_orders(path=ORDERS_CSV):
    frame = _read(path, ["SalesOrders_ID", "MainAccount_ID", "CreateDate", "status", "net_amount_toman"])
    frame["CreateDate"] = pd.to_datetime(frame["CreateDate"], format="mixed")
    return frame


# ======================================================================
# Service
# ======================================================================

# Answer web requests from one in-memory model; every method returns JSON-ready data.
class RecommendationService:

    # Index sales, locations, products, stock and orders once so requests stay fast.
    def __init__(self, artifacts, catalog=None, stock=None, profiles=None, orders=None,
                 build_seconds=None):
        self.ctx = artifacts["ctx"]
        self.recommender = artifacts["recommender"]
        self.homepage = artifacts["homepage"]
        self.catalog = catalog or {}
        self.profiles = profiles or {}
        self.build_seconds = build_seconds

        self._stock = stock or {}
        self._stock_total = {}
        for (_, product), qty in self._stock.items():
            self._stock_total[product] = self._stock_total.get(product, 0) + qty
        # Only products in stock for the pharmacy are ever recommended.
        self.ctx.product_graph_ranker.is_available = (
            lambda pharmacy, product: (self.stock_for(pharmacy, product) or 0) > 0)

        ranker = self.ctx.product_graph_ranker
        self._popularity = ranker.global_counts
        self._recommendable = {p for products in self.ctx.generic_to_products.values() for p in products}
        listed = {p for p, info in self.catalog.items() if info["active"]} | self._recommendable
        self._product_order = sorted(listed, key=lambda p: (-self._popularity.get(p, 0), p))
        self._generic_names = self._build_generic_names()

        sales = artifacts["merged_data"]
        self._sales = sales
        self._sales_rows = sales.groupby("MainAccount_ID").indices
        self._invoice_counts = sales.groupby("MainAccount_ID")["SalesOrders_ID"].nunique().to_dict()
        self._pharmacy_order = sorted(
            self._invoice_counts, key=lambda pharmacy: (-self._invoice_counts[pharmacy], pharmacy)
        )

        self._orders = orders if orders is not None else load_orders(None)
        self._order_rows = self._orders.groupby("MainAccount_ID").indices if not self._orders.empty else {}

        customers = artifacts["customers"].drop_duplicates("MainAccount_ID")
        self._locations = {
            int(pharmacy): (lat, lon)
            for pharmacy, lat, lon in customers[
                ["MainAccount_ID", "LatitudePoint", "LongitudePoint"]
            ].itertuples(index=False)
        }
        end = pd.Timestamp(self.ctx.reference_date) if self.ctx.reference_date is not None else None
        window = pd.Timedelta(days=TREND_WINDOW_DAYS)
        # Trends compare the last TREND_WINDOW_DAYS with the same length before them.
        self._recent = self._build_recent_purchases(self.ctx.train_data, end, window)
        self._previous = self._build_recent_purchases(
            self.ctx.train_data, end - window if end is not None else None, window)

    # Build the model from the configured files and warm the live reorder cache.
    @classmethod
    def build(cls, *, verbose=False, products_path=PRODUCTS_CSV, stock_path=STOCK_CSV,
              pharmacies_path=PHARMACIES_CSV, orders_path=ORDERS_CSV, warm_up=True,
              **pipeline_paths):
        started = time.monotonic()
        # The pipeline prints EDA and progress tables; keep them out of server logs.
        output = contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())
        with output:
            artifacts = build_pipeline(verbose, products_path=products_path, **pipeline_paths)
        service = cls(artifacts, load_catalog(products_path), load_stock(stock_path),
                      load_pharmacies(pharmacies_path), load_orders(orders_path))
        if warm_up:
            service.warm_up()
        service.build_seconds = round(time.monotonic() - started, 1)
        return service

    # Read the live sales file now, so the first user request is not the slow one.
    def warm_up(self):
        history = self.ctx.live_reorder_history
        if history is not None:
            history.statistics(resolve_request_date(self.ctx.reference_date))

    # Name each generic group by its generic name, or by its only product's name.
    def _build_generic_names(self):
        names = {}
        for generic, products in self.ctx.generic_to_products.items():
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
            "referenceDate": _date(self.ctx.reference_date),
            "dataStartDate": _date(dates.min()) if not dates.empty else None,
            "dataEndDate": _date(dates.max()) if not dates.empty else None,
            "pharmacyCount": len(self._invoice_counts),
            "productCount": len(self._product_order),
            "genericCount": len(self.ctx.generic_to_products),
            "ruleCount": len(self.ctx.rules_list),
            "catalogProductCount": len(self.catalog),
            "syntheticGenerics": False,
            "currency": "toman",
            "neighborRadiusKm": NEIGHBOR_RADIUS_KM,
            "trendMinNeighbors": TREND_MIN_NEIGHBORS,
            "buildSeconds": self.build_seconds,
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
            "neighborCount": len(self.ctx.neighbor_dict.get(pharmacy_id, [])),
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
            "hasTrainingHistory": pharmacy_id in self.ctx.pharmacy_history,
        }

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------

    # Describe a product for a pharmacy (its warehouse stock) or in general.
    def product_view(self, product_id, pharmacy_id=None):
        product_id = int(product_id)
        info = self.catalog.get(product_id, {})
        generic_id = self.ctx.product_to_generic.get(product_id)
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
        if product_id not in self.ctx.product_to_generic and product_id not in self.catalog:
            return None
        generic_id = self.ctx.product_to_generic.get(product_id)
        alternatives = [p for p in self.ctx.generic_to_products.get(generic_id, []) if p != product_id]
        return {
            "product": self.product_view(product_id, pharmacy_id),
            "alternatives": [self.product_view(p, pharmacy_id) for p in alternatives],
        }

    # ------------------------------------------------------------------
    # Recommendations
    # ------------------------------------------------------------------

    # Convert one engine row into the structure rendered by suggestion cards.
    def _recommendation_view(self, pharmacy_id, row, rank, sections=None):
        features = row.get("product_scores", {})
        generic_scores = row.get("generic_scores", {})
        view = {
            "id": f"{row['recommendation_type']}-{row['generic_id']}",
            "type": row["recommendation_type"],
            "rank": rank,
            "genericId": row["generic_id"],
            "genericName": self._generic_names.get(row["generic_id"]),
            "score": _round(row["generic_score"]),
            "product": self.product_view(row["selected_product_id"], pharmacy_id),
            "sources": list(row["source"]),
            "genericScores": {name: _round(value) for name, value in generic_scores.items()},
            "factors": {
                "you": _percent(features.get("pharmacy_preference")),
                "recent": _percent(features.get("recent_preference")),
                "local": _percent(features.get("local_popularity")),
                "overall": _percent(features.get("global_popularity")),
            },
        }

        if row["recommendation_type"] == "reorder":
            view.update({
                "level": "reorder",
                "section": "reorder",
                "reasons": ["reorder"],
                "lastPurchaseDate": _date(row["last_purchase_date"]),
                "dueDate": _date(row["due_date"]),
                "intervalDays": _number(row["expected_reorder_interval"]),
                "overdueDays": int(row["overdue_days"]),
                "regularity": _round(row["regularity_score"]),
                # The pharmacy's usual product when it can't be offered and
                # the reminder shows a substitute; otherwise None.
                "usualProduct": (self.product_view(row["usual_product_id"], pharmacy_id)
                                 if row.get("usual_product_id") is not None else None),
            })
            return view

        reasons = self._reasons(pharmacy_id, row["generic_id"], generic_scores, features)

        if rank < 3:
            level = "top"
        elif generic_scores.get("self", 0) >= 0.5:
            level = "frequent"
        elif generic_scores.get("neighbor", 0) >= 0.5:
            level = "trending"
        else:
            level = "recommended"

        # A basket match puts the suggestion with the basket, even when the
        # pharmacy's history outweighs it; then its own history; then the area.
        section = None
        if sections:
            if "cartTogether" in reasons:
                section = sections["rule"]
            elif row["generic_id"] in self.ctx.pharmacy_history.get(pharmacy_id, set()):
                section = sections["self"]
            else:
                section = sections["neighbor"]

        view.update({"level": level, "reasons": reasons, "section": section})
        return view

    # The reasons shown for a suggestion: only the ones that really hold, most
    # personal first, at most MAX_REASONS. "popular" is given only for a
    # generic the pharmacy never bought, where popularity is the actual reason.
    def _reasons(self, pharmacy_id, generic_id, generic_scores, features):
        bought = self.ctx.pharmacy_product_frequency.get((pharmacy_id, generic_id), 0)
        neighbors = self.ctx.neighbor_dict.get(pharmacy_id, [])
        reasons = []
        if (_float(generic_scores.get("rule")) or 0) >= REASON_MIN_BASKET_SCORE:
            reasons.append("cartTogether")
        if bought >= REASON_MIN_OWN_PURCHASES:
            reasons.append("frequentBuy")
        if (_float(features.get("recent_preference")) or 0) > 0:
            reasons.append("recent")
        if (len(neighbors) >= TREND_MIN_NEIGHBORS
                and (_float(generic_scores.get("neighbor")) or 0) >= REASON_MIN_NEIGHBOR_SHARE):
            reasons.append("nearbyPopular")
        if bought == 0:
            reasons.append("popular")
        return reasons[:MAX_REASONS] or ["recent" if bought else "popular"]

    # Convert engine rows, ranking regular suggestions separately from reminders.
    def _views(self, pharmacy_id, rows, sections=None):
        views = []
        rank = 0
        for row in rows:
            views.append(self._recommendation_view(pharmacy_id, row, rank, sections))
            if row["recommendation_type"] != "reorder":
                rank += 1
        return views

    # Homepage suggestions: all due reminders first, then up to top_n regular items.
    # The regular items are drawn from twice as many candidates and re-ranked
    # so that one category does not fill the list (SUGGESTION_DIVERSITY_DECAY).
    def suggestions(self, pharmacy_id, top_n=12):
        rows = self.homepage.homepage_recommend_products(pharmacy_id, top_n=2 * top_n)
        reminders = [row for row in rows if row["recommendation_type"] == "reorder"]
        regular = diversify([row for row in rows if row["recommendation_type"] != "reorder"],
                            self._row_category, SUGGESTION_DIVERSITY_DECAY, top_n)
        return {"items": self._views(pharmacy_id, reminders + regular)}

    # Catalog category of an engine row's selected product.
    def _row_category(self, row):
        return self.catalog.get(row["selected_product_id"], {}).get("category", OTHER_CATEGORY)

    # Basket suggestions, each tagged with the page section it belongs to.
    def cross_sell(self, pharmacy_id, basket, top_n=12):
        rows = self.recommender.cross_selling_recommend_products(
            pharmacy_id, [int(product) for product in basket], top_n=top_n)
        return {"items": self._views(pharmacy_id, rows, CROSS_SELL_SECTIONS)}

    # Due reorder reminders only.
    def reorders(self, pharmacy_id):
        rows = self.homepage.reorder.recommend(pharmacy_id, limit=REORDER_PAGE_REMINDERS)
        return {"items": self._views(pharmacy_id, rows)}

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
            # Without the exported order file, derive orders from the sales lines.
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
        neighbors = self.ctx.neighbor_dict.get(pharmacy_id, [])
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
        own_ever = self.ctx.pharmacy_history.get(pharmacy_id, set())
        own = self._recent.get(pharmacy_id, {"generics": {}, "days": 0})
        order = sorted(days, key=lambda key: (-days[key], -buyers[key], str(key)))
        result["counts"] = {"all": len(order),
                            "bought": sum(g in own_ever for g in order),
                            "not_bought": sum(g not in own_ever for g in order)}

        # One trend row for a generic, or None when none of its products can be offered.
        def row(generic_id):
            product = self.ctx.product_graph_ranker.select_product(pharmacy_id, generic_id)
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
                "product": self.product_view(product["selected_product_id"], pharmacy_id),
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
        rules = [rule for rule in self.ctx.rules_list if rule["lift"] >= min_lift]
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
