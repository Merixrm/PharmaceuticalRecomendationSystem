"""List products whose name disagrees with the rest of their generic group.

Reads the dosage form, release type, strength and active ingredient from each
product's Persian name and flags products that differ from their group. The
names are free text, so many flags are spelling or unit variants: the list is
for a pharmacist to check, and only the checked rows in generic_overrides.csv
change the grouping.
"""

from collections import Counter
import re

import pandas as pd

FORMS = {
    "tablet": ["قرص", "دراژه"], "capsule": ["کپسول"],
    "injection": ["آمپول", "ویال", "سرنگ", "قلم", "کارتریج"],
    "syrup": ["شربت", "الگزیر"], "suspension": ["سوسپانسیون"], "cream": ["کرم"],
    "drop": ["قطره"], "ointment": ["پماد"], "spray": ["اسپری", "نازال"],
    "suppository": ["شیاف"], "gel": ["ژل"], "solution": ["محلول", "دهانشویه"],
    "sachet": ["ساشه", "پودر"], "infusion": ["سرم"], "shampoo": ["شامپو"],
    "lotion": ["لوسیون"], "enema": ["انما"],
}
FORM_OF = {word: form for form, words in FORMS.items() for word in words}
# Release types that make products not interchangeable; the route words only
# tell eye, ear and nose products apart.
RELEASE = {
    "extended": r"پیوسته ?رهش|آهسته ?رهش|طولانی ?اثر|\b(?:ER|XR|SR|CR|XL|MR)\b",
    "enteric": r"روکش ?دار ?روده|تاخیری|\bEC\b",
    "chewable": r"جویدنی", "effervescent": r"جوشان", "vaginal": r"واژینال",
}
ROUTES = {"eye": r"چشمی", "ear": r"گوشی", "nose": r"بینی"}
UNITS = {"mg": r"م ?\.? ?گ|مگ|میلی ?گرم|mg", "mcg": r"میکرو ?گرم|mcg",
         "%": r"درصد|%", "unit": r"واحد|IU"}
STRENGTH = re.compile(r"(\d+(?:\.\d+)?)\s*\(?\s*(" + "|".join(UNITS.values()) + ")", re.I)
NOISE = set("و با بدون طعم دار ساده اطفال کودکان بزرگسال یخچالی ع عدد موضعی خوراکی "
            "تزریقی وریدی عضلانی پوستی ژلاتینی نرم سخت".split())


# Unify Arabic and Persian letters and digits, and read "0/5" as 0.5.
def normalize(name):
    text = str(name or "").translate(str.maketrans(
        "يكۀة٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹‌", "یکهه01234567890123456789 "))
    text = re.sub(r"(?<=\d)\s*[/٫]\s*(?=\d)", ".", text)
    return re.sub(r"\s+", " ", text).strip()


# Return (form, release types, strengths, ingredient words) read from a name.
def parse_name(name):
    text = normalize(name)
    first = text.split(" ", 1)[0]
    form = FORM_OF.get(first) or next(
        (form for word, form in FORM_OF.items() if first.startswith(word)), None)
    release = frozenset(k for k, rx in {**RELEASE, **ROUTES}.items() if re.search(rx, text, re.I))
    body = text.split(" - ")[0]
    strengths = set()
    for number, unit in STRENGTH.findall(body):
        kind = next(k for k, rx in UNITS.items() if re.fullmatch(rx, unit, re.I))
        strengths.add(f"{float(number):g}{kind}")
    words = re.sub(r"\([^)]*\)", " ", body)          # brand names are in brackets
    for rx in {**RELEASE, **ROUTES}.values():
        words = re.sub(rx, " ", words, flags=re.I)
    words = re.split(r"\d", words)[0]
    ingredient = frozenset(w for w in re.findall(r"[آ-ی]+|[A-Za-z]+", words)[1:]
                           if w not in NOISE and len(w) > 1)
    return form, release, frozenset(strengths), ingredient


# Return the most common non-empty value and its share of the non-empty values.
def _majority(values):
    values = [v for v in values if v]
    if not values:
        return None, 0.0
    value, count = Counter(values).most_common(1)[0]
    return value, count / len(values)


# Flag the products of every multi-product GEN group whose form, release type,
# strength or ingredient differs from the rest of the group. sales maps a
# product ID to its number of sales lines; most-sold flags come first. When
# sales are given, only sold products are compared: the model never
# recommends unsold ones, so they can neither cause nor define a wrong group.
def review_groups(products, sales=None, skip=()):
    sales = sales or {}
    grouped = products[products["generic_id"].astype(str).str.startswith("GEN-")]
    if sales:
        grouped = grouped[grouped["ProductMain_ID"].astype(int).map(sales).fillna(0) > 0]
    rows = []
    for generic_id, group in grouped.groupby("generic_id"):
        if len(group) < 2:
            continue
        parsed = {int(p): parse_name(n) for p, n in zip(group["ProductMain_ID"], group["name"])}
        form, form_share = _majority(v[0] for v in parsed.values())
        release = Counter(v[1] for v in parsed.values()).most_common(1)[0][0]
        strength, strength_share = _majority(v[2] for v in parsed.values())
        sold = sum(sales.get(p, 0) > 0 for p in parsed)
        names = dict(zip(group["ProductMain_ID"].astype(int), group["name"]))
        for product, (p_form, p_release, p_strength, p_ingredient) in parsed.items():
            if product in skip:
                continue
            # The most-sold other product shows what the group is meant to be.
            example = max((p for p in parsed if p != product), key=lambda p: (sales.get(p, 0), -p))
            others = set().union(*(v[3] for p, v in parsed.items() if p != product))
            reasons = []
            if p_form and form and p_form != form and form_share >= 0.5:
                reasons.append(f"form {p_form} (group: {form})")
            if (p_release ^ release) - set(ROUTES):
                reasons.append(f"release {'/'.join(sorted(p_release - set(ROUTES))) or 'plain'} "
                               f"(group: {'/'.join(sorted(release - set(ROUTES))) or 'plain'})")
            if p_strength and strength and p_strength != strength and strength_share > 0.5:
                reasons.append(f"strength {'+'.join(sorted(p_strength))} "
                               f"(group: {'+'.join(sorted(strength))})")
            if p_ingredient and others and not p_ingredient & others:
                reasons.append("ingredient differs")
            if reasons:
                rows.append({"ProductMain_ID": product, "generic_id": generic_id,
                             "sales_lines": sales.get(product, 0), "group_products": len(parsed),
                             "group_products_sold": sold, "checks_failed": len(reasons),
                             "reasons": "; ".join(reasons), "name": names[product],
                             "group_example": names[example]})
    columns = ["ProductMain_ID", "generic_id", "sales_lines", "group_products",
               "group_products_sold", "checks_failed", "reasons", "name", "group_example"]
    review = pd.DataFrame(rows, columns=columns)
    return review.sort_values(["sales_lines", "checks_failed", "ProductMain_ID"],
                              ascending=[False, False, True], ignore_index=True)
