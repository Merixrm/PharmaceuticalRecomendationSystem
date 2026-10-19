"""Check how product names are read and how misgrouped products are flagged."""

from pathlib import Path
import sys
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from name_check import parse_name, review_groups


# Verify src/name_check.py on real catalog names.
class NameCheckTests(unittest.TestCase):
    # Form, release type, strength and ingredient are read from Persian names.
    def test_parse_name(self):
        self.assertEqual(parse_name("قرص متفورمين (متفيدكس)پيوسته رهش 500 م گ30ع-طب مفيد نيكان"),
                         ("tablet", frozenset({"extended"}), frozenset({"500mg"}),
                          frozenset({"متفورمین"})))
        form, _, strength, ingredient = parse_name("ژل موضعي پيروكسيكام 0.5 (درصد) 60 گ 1ع - ايران ناژو")
        self.assertEqual((form, strength, ingredient), ("gel", frozenset({"0.5%"}), frozenset({"پیروکسیکام"})))
        _, release, strength, _ = parse_name("قطره چشمي لاتانوپروست (گلوك-آي) 0/005% 2.5 م ل 1ع - نوآوري")
        self.assertEqual((release, strength), (frozenset({"eye"}), frozenset({"0.005%"})))

    # A product with another drug, dose or release type is flagged, its
    # substitutes are not, and products already corrected are skipped. With
    # sales given, unsold products are neither flagged nor define the group.
    def test_review_groups(self):
        products = pd.DataFrame({
            "ProductMain_ID": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
            "generic_id": ["GEN-1"] * 4 + ["GEN-2"] * 2 + ["P-7"] + ["GEN-3"] * 4,
            "name": ["قرص تادالافيل 20 م گ 4ع - جالينوس", "قرص تادالافيل (تاداركس)20 م گ 4ع -لقمان",
                     "قرص تادالافيل 20 م گ 10ع - اسوه", "قرص بوسپيرون (بوسپيراكس) 10م گ 50ع - تهران دارو",
                     "قرص متفورمين 500 م گ 100ع - ايران ناژو", "قرص متفورمين پيوسته رهش 500 م گ 100ع- ريحانه",
                     "كرم وازلين 121 ساده - كاپوس",
                     "قرص متوپرولول سوكسينات (متواكستند) 47.5 ER م گ 30ع - البرز دارو",
                     "قرص متوپرولول سوكسينات پيوسته رهش (آنژيپول) 47/5 م گ 30ع - رها",
                     "قرص متوپرولول سوكسينات 47.5 م گ 30ع - الف", "قرص متوپرولول سوكسينات 47.5 م گ 30ع - ب"],
        })
        sales = {1: 9, 2: 5, 4: 2, 5: 3, 6: 1, 8: 7, 9: 6}
        review = review_groups(products, sales)
        self.assertEqual(review["ProductMain_ID"].tolist(), [4, 6])
        self.assertIn("ingredient differs", review.loc[0, "reasons"])
        self.assertIn("strength 10mg (group: 20mg)", review.loc[0, "reasons"])
        self.assertEqual(review.loc[0, "group_example"], "قرص تادالافيل 20 م گ 4ع - جالينوس")
        self.assertIn("release extended", review.loc[1, "reasons"])
        self.assertEqual(review.loc[1, "group_example"], "قرص متفورمين 500 م گ 100ع - ايران ناژو")
        self.assertEqual(review_groups(products[products["generic_id"] != "GEN-3"],
                                       skip={4, 5, 6}).shape[0], 0)


if __name__ == "__main__":
    unittest.main()
