"""Check the web service views and HTTP API on a small generated dataset."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import SALES_COLUMNS
from database import DatabaseUnavailable, SourceData
from service import RecommendationService, load_catalog

HAS_FASTAPI = all(importlib.util.find_spec(name) for name in ("fastapi", "httpx"))


# Build the tables src/database.py reads from the database; pharmacies 10-13
# are neighbors, 20 is alone.
def make_source():
    customers = pd.DataFrame({
        'MainAccount_ID': [10, 11, 12, 13, 20],
        'LatitudePoint': [35.7, 35.7, 35.7, 35.7, 29.6],
        'LongitudePoint': [51.400, 51.401, 51.402, 51.403, 52.5],
        'CompanyType_ID': 5, 'DepID': 1,
    })

    rows, orders, order = [], [], 0
    # Live reminders use today's date: the last purchase (day 95) is six days ago,
    # one day past pharmacy 10's five-day cycle and before the reminder expires.
    start = pd.Timestamp.now().normalize() - pd.Timedelta(days=101)
    for day in range(0, 100, 5):
        date = start + pd.Timedelta(days=day, hours=10)
        # Pharmacy 10 buys product 1 every five days: a perfectly regular reorder cycle.
        order += 1
        rows += [(order, 10, 1, 2.0, date), (order, 10, 2, 1.0, date)]
        orders.append((order, 10, date, 7, 'پايان', 42000))
        for pharmacy, products in ((11, (1, 3, 4)), (12, (3, 5)), (13, (4, 6, 7)), (20, (8, 9))):
            order += 1
            rows += [(order, pharmacy, product, 1.0, date) for product in products]
            orders.append((order, pharmacy, date, 7, 'پايان', None))
    sales = pd.DataFrame(rows, columns=SALES_COLUMNS)
    orders = pd.DataFrame(orders, columns=['SalesOrders_ID', 'MainAccount_ID', 'CreateDate', 'WareHouse_ID',
                                           'status', 'net_amount_toman'])
    orders['net_amount_toman'] = orders['net_amount_toman'].astype('Int64')

    # Products 3 and 5 share a generic; product 9 is deleted.
    products = pd.DataFrame({
        'ProductMain_ID': [1, 2, 3, 5, 9],
        'name': ['استامینوفن ۵۰۰', 'ایبوپروفن ۴۰۰', 'برند الف', 'برند ب', 'حذف‌شده'],
        'generic_name': ['ACETAMINOPHEN 500MG TAB', 'IBUPROFEN 400MG TAB', 'X 10MG TAB', 'X 10MG TAB', None],
        'category': ['مسکن', 'مسکن', 'قلبي و عروقي', 'قلبي و عروقي', None],
        'producer': ['داروسازی ۱', 'داروسازی ۲', 'داروسازی ۳', 'داروسازی ۴', None],
        'price_toman': pd.array([12000, 18000, None, 5000, 1000], dtype='Int64'),
        'consumer_price_toman': pd.array([15000, 22000, None, 6000, 1200], dtype='Int64'),
        'is_active': [True, True, True, True, True],
        'is_deleted': [False, False, False, False, True],
    })

    # Warehouse 7 serves pharmacies 10-13: product 2 and product 3 are out of stock there.
    stock = [(7, p, 50.0) for p in (1, 4, 5, 6, 7, 8)] + [(8, 2, 9.0), (8, 3, 4.0)]
    pharmacies = pd.DataFrame({
        'MainAccount_ID': [10, 11, 12, 13, 20],
        'name': ['داروخانه دکتر الف', 'داروخانه ب', 'داروخانه ج', 'داروخانه د', 'داروخانه دور'],
        'address': ['تهران، خیابان یک', None, None, None, 'شیراز'],
        'phone': ['02100000000', None, None, None, None],
        'mobile': [None] * 5,
        'town': ['تهران', 'تهران', 'تهران', 'تهران', 'شیراز'],
        'province': ['تهران'] * 4 + ['فارس'],
        'warehouse_id': pd.array([7, 7, 7, 7, None], dtype='Int64'),
        'warehouse_title': ['انبار ۷'] * 4 + [None],
    })
    return SourceData(
        customers=customers, sales=sales, products=products,
        generic_mapping={3: 'GEN-100', 5: 'GEN-100'},
        stock=pd.DataFrame(stock, columns=['WareHouse_ID', 'ProductMain_ID', 'available']),
        pharmacies=pharmacies, orders=orders)


# Build a service on the generated dataset.
def build_service(root):
    return RecommendationService.build(make_source(), feedback_path=root / 'feedback.sqlite')


# Verify the JSON views produced for each page of the website.
class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.service = build_service(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # Every response must survive json.dumps without custom encoders.
    def assertJson(self, value):
        json.dumps(value, allow_nan=False)
        return value

    def test_meta_and_pharmacy_profile(self):
        meta = self.assertJson(self.service.meta())
        self.assertEqual(meta['pharmacyCount'], 5)
        self.assertFalse(meta['syntheticGenerics'])
        self.assertEqual(meta['dataSource'], 'given')   # tables passed in, not read
        self.assertEqual(meta['currency'], 'toman')

        pharmacy = self.assertJson(self.service.pharmacy(10))
        self.assertEqual(pharmacy['name'], 'داروخانه دکتر الف')
        self.assertEqual(pharmacy['address'], 'تهران، خیابان یک')
        self.assertEqual(pharmacy['warehouseId'], 7)
        self.assertEqual(pharmacy['neighborCount'], 3)
        self.assertEqual(pharmacy['invoiceCount'], 20)
        self.assertEqual(pharmacy['orderCount'], 20)
        self.assertIsNone(self.service.pharmacy(999))

        listing = self.assertJson(self.service.pharmacies(limit=2))
        self.assertEqual(listing['total'], 5)
        self.assertEqual(len(listing['items']), 2)
        self.assertEqual(self.service.pharmacies('دور')['items'][0]['id'], 20)
        self.assertEqual(self.service.pharmacies('20')['items'][0]['id'], 20)

    def test_product_views_use_catalog_and_pharmacy_stock(self):
        named = self.service.product_view(1, 10)
        self.assertEqual(named['name'], 'استامینوفن ۵۰۰')
        self.assertEqual(named['generic'], 'ACETAMINOPHEN 500MG TAB')
        self.assertEqual((named['price'], named['consumerPrice']), (12000, 15000))
        self.assertEqual(named['brand'], 'داروسازی ۱')
        self.assertEqual((named['stock'], named['inStock']), (50, True))
        # Product 2 is out of stock in pharmacy 10's warehouse but in stock elsewhere.
        self.assertEqual(self.service.product_view(2, 10)['stock'], 0)
        self.assertEqual(self.service.product_view(2)['stock'], 9)
        self.assertEqual(self.service.product_view(2, 20)['stock'], 9)   # no warehouse: all stock
        self.assertIsNone(self.service.product_view(3)['price'])         # no price is fine
        self.assertEqual(self.service.product_view(3)['genericId'], 'GEN-100')

        found = self.assertJson(self.service.products('استامینوفن', pharmacy_id=10))
        self.assertEqual([p['id'] for p in found['items']], [1])
        self.assertNotIn(9, [p['id'] for p in self.service.products(limit=100)['items']])
        detail = self.assertJson(self.service.product(3, 10))
        self.assertEqual([p['id'] for p in detail['alternatives']], [5])
        self.assertIsNone(self.service.product(12345))

    def test_out_of_stock_products_are_never_recommended(self):
        for items in (self.service.suggestions(10, top_n=20)['items'],
                      self.service.cross_sell(10, [1], top_n=20)['items']):
            for item in items:
                self.assertTrue(item['product']['inStock'], item['product']['id'])
                self.assertNotIn(item['product']['id'], {2, 3})
        # Generic GEN-100 is still recommended through its in-stock brand, product 5.
        ids = [i['product']['id'] for i in self.service.suggestions(12, top_n=20)['items']]
        self.assertNotIn(3, ids)

    def test_suggestions_put_due_reorders_first(self):
        items = self.assertJson(self.service.suggestions(10, top_n=2))['items']
        self.assertEqual(items[0]['type'], 'reorder')
        self.assertEqual(items[0]['product']['id'], 1)
        self.assertEqual(items[0]['intervalDays'], 5)
        self.assertEqual(items[0]['overdueDays'], 1)
        regular = [item for item in items if item['type'] == 'regular']
        self.assertEqual([item['rank'] for item in regular], list(range(len(regular))))
        for item in items:
            self.assertTrue(item['reasons'])
            self.assertEqual(len(item['reasonTexts']), len(item['reasons']))
            self.assertTrue(all(0 <= d['percent'] <= 100 and d['text'] for d in item['reasonDetails']))
        for item in regular:
            self.assertEqual(item['level'], 'top')
            self.assertNotIn('cycle', item['reasons'])   # cycles are on the reorder page only

    def test_reorders_match_suggestion_reminders(self):
        reorders = self.assertJson(self.service.reorders(10))['items']
        # The page holds the homepage's reminders, and possibly more.
        self.assertLessEqual({s['productId'] for s in self.service.suggestions(10)['items']
                              if s['type'] == 'reorder'}, {r['productId'] for r in reorders})
        self.assertTrue(all(r['type'] == 'reorder' and r['dueDate'] for r in reorders))
        due = [r['daysUntilDue'] for r in reorders]
        self.assertEqual(due, sorted(due))   # one list, the longest overdue first

    def test_cross_sell_excludes_basket_products_and_assigns_sections(self):
        items = self.assertJson(self.service.cross_sell(11, [4], top_n=10))['items']
        self.assertTrue(items)
        self.assertNotIn(4, [item['productId'] for item in items])
        for item in items:
            self.assertIn(item['section'], {'reorder', 'association', 'history', 'nearby'})
            self.assertTrue(item['reasonTexts'])
            if item['type'] == 'regular' and item['reasons'][0] in ('basket', 'rules'):
                self.assertEqual(item['section'], 'association')

    # A disliked product leaves every list until the vote is cleared; votes
    # are shown on the suggestions.
    def test_disliked_products_are_not_suggested(self):
        product = next(i['productId'] for i in self.service.suggestions(10)['items'])
        self.service.record_events(10, [{'event': 'dislike', 'product_id': product, 'page': 'suggestions'}])
        try:
            self.assertEqual(self.service.votes(10)['items'], {str(product): 'dislike'})
            for items in (self.service.suggestions(10)['items'], self.service.reorders(10)['items'],
                          self.service.cross_sell(10, [2])['items']):
                self.assertNotIn(product, [i['productId'] for i in items])
        finally:
            self.service.record_events(10, [{'event': 'clear', 'product_id': product}])
        self.assertIn(product, [i['productId'] for i in self.service.suggestions(10)['items']])
        self.service.record_events(10, [{'event': 'like', 'product_id': product}])
        liked = [i for i in self.service.suggestions(10)['items'] if i['productId'] == product]
        self.assertEqual(liked[0]['vote'], 'like')
        self.service.record_events(10, [{'event': 'clear', 'product_id': product}])

    def test_history_uses_orders(self):
        history = self.assertJson(self.service.history(10, limit=3))
        self.assertEqual(history['total'], 20)
        dates = [order['date'] for order in history['items']]
        self.assertEqual(dates, sorted(dates, reverse=True))
        first = history['items'][0]
        self.assertEqual((first['itemCount'], first['totalQty']), (2, 3))
        self.assertEqual(first['totalPrice'], 42000)
        self.assertEqual(first['status'], 'پايان')
        self.assertIsNone(self.service.history(11, limit=1)['items'][0]['totalPrice'])
        self.assertEqual(self.service.history(999), {'total': 0, 'items': []})

    def test_nearby_trends_hide_small_neighborhoods(self):
        trends = self.assertJson(self.service.nearby_trends(10))
        self.assertFalse(trends['hidden'])
        self.assertTrue(trends['items'])
        self.assertTrue(all(0 < item['percent'] <= 100 and item['product']['inStock']
                            for item in trends['items']))
        heart = next(c for c in trends['categories'] if c['name'] == 'قلبي و عروقي')
        self.assertEqual((heart['percent'], heart['buyers']), (67, 2))
        self.assertTrue(0 < heart['orderPercent'] <= 100)
        shares = [item['orderPercent'] for item in trends['items']]
        self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertEqual(trends['items'][0]['barPercent'], 100)
        self.assertEqual(trends['activeNeighborCount'], 3)
        self.assertTrue(all(item['buyers'] <= trends['activeNeighborCount'] for item in trends['items']))
        bought = self.assertJson(self.service.nearby_trends(10, scope='bought'))
        unbought = self.assertJson(self.service.nearby_trends(10, scope='not_bought'))
        self.assertTrue(all(item['boughtBySelf'] for item in bought['items']))
        self.assertTrue(all(not item['boughtBySelf'] for item in unbought['items']))
        self.assertEqual(trends['counts']['all'],
                         trends['counts']['bought'] + trends['counts']['not_bought'])
        self.assertTrue(all('growthPercent' in item and 'yourOrderPercent' in item
                            for item in trends['items']))
        lonely = self.service.nearby_trends(20)
        self.assertTrue(lonely['hidden'])
        self.assertEqual(lonely['items'], [])

    def test_rules_have_named_sides(self):
        rules = self.assertJson(self.service.rules(limit=5))
        for rule in rules['items']:
            self.assertTrue(all(set(side) == {'id', 'name'} for side in rule['antecedents']))

    # Products without a category get the broad one of their generic name, else "سایر".
    def test_product_category(self):
        from service import product_category
        self.assertEqual(product_category('قلبي و عروقي', 'FOOD SUPPLEMENTS'), 'قلبي و عروقي')
        self.assertEqual(product_category(None, "'FOODSUPPLEMENT"), 'مکمل غذایی')
        self.assertEqual(product_category('  ', 'Food suplemant'), 'مکمل غذایی')
        self.assertEqual(product_category(None, 'MEDICAL DEVICES'), 'تجهیزات پزشکی')
        self.assertEqual(product_category(None, 'METFORMIN 500MG TAB'), 'سایر')

    # The category filter keeps only that category; every product has one.
    def test_category_filter(self):
        categories = self.assertJson(self.service.categories())['items']
        self.assertTrue(categories)
        name = categories[0]['name']
        filtered = self.service.products(category=name, limit=200)
        self.assertEqual(filtered['total'], categories[0]['productCount'])
        self.assertTrue(all(item['category'] == name for item in filtered['items']))
        self.assertEqual(sum(c['productCount'] for c in categories), self.service.products(limit=1)['total'])

    # The change of an area share against the window before: growth, new, unknown.
    def test_trend_change(self):
        from service import RecommendationService as S
        self.assertEqual(S._trend_change(10, 100, 5, 100), {"growthPercent": 100, "isNew": False})
        self.assertEqual(S._trend_change(10, 200, 5, 100), {"growthPercent": 0, "isNew": False})
        self.assertEqual(S._trend_change(3, 100, 0, 100), {"growthPercent": None, "isNew": True})
        self.assertEqual(S._trend_change(3, 100, 2, 0), {"growthPercent": None, "isNew": False})

    def test_missing_catalog_is_empty(self):
        self.assertEqual(load_catalog(None), {})


# Verify routing, status codes and model loading through HTTP.
@unittest.skipUnless(HAS_FASTAPI, 'fastapi and httpx are not installed')
class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from api import create_app
        cls.tmp = tempfile.TemporaryDirectory()
        service = build_service(Path(cls.tmp.name))
        cls.client_context = TestClient(create_app(lambda: service, background=False,
                                                   cart_path=Path(cls.tmp.name) / 'carts.sqlite'))
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        cls.tmp.cleanup()

    def test_health_and_endpoints(self):
        self.assertEqual(self.client.get('/rec-api/health').json()['status'], 'ready')
        for path in ('/rec-api/meta', '/rec-api/pharmacies', '/rec-api/pharmacies/10',
                     '/rec-api/pharmacies/10/suggestions', '/rec-api/pharmacies/10/reorders',
                     '/rec-api/pharmacies/10/history', '/rec-api/pharmacies/10/nearby-trends',
                     '/rec-api/products?query=1&pharmacy_id=10', '/rec-api/products/1?pharmacy_id=10',
                     '/rec-api/rules'):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        response = self.client.post('/rec-api/pharmacies/11/cross-sell', json={'products': [4]})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['items'])
        events = {'events': [{'type': 'impression', 'productId': 1, 'page': 'suggestions', 'rank': 0,
                              'reasons': ['frequency']}, {'type': 'add_to_cart', 'productId': 1}]}
        response = self.client.post('/rec-api/pharmacies/11/events', json=events)
        self.assertEqual(response.json(), {'stored': 2})
        self.assertEqual(self.client.get('/rec-api/pharmacies/11/votes').json(), {'items': {}})
        bad = {'events': [{'type': 'purchase', 'productId': 1}]}
        self.assertEqual(self.client.post('/rec-api/pharmacies/11/events', json=bad).status_code, 422)

    # A saved cart comes back after a reload, survives a new app (a restart),
    # and an empty cart removes it; invalid items are refused.
    def test_cart_is_kept(self):
        from fastapi.testclient import TestClient
        from api import create_app

        self.assertEqual(self.client.get('/rec-api/pharmacies/10/cart').json(), {'items': [], 'updatedAt': None})
        items = [{'productId': 1, 'qty': 2, 'product': {'id': 1, 'name': 'استامینوفن ۵۰۰', 'price': 12000}},
                 {'productId': 4, 'qty': 1, 'product': {}}]
        saved = self.client.put('/rec-api/pharmacies/10/cart', json={'items': items}).json()
        self.assertEqual(saved['items'][0]['product']['name'], 'استامینوفن ۵۰۰')
        self.assertEqual(self.client.get('/rec-api/pharmacies/10/cart').json()['items'], saved['items'])
        self.assertEqual(self.client.get('/rec-api/pharmacies/11/cart').json()['items'], [])

        def loading():
            raise RuntimeError('still loading')

        # Another app on the same file, with no model: the cart is still there.
        path = Path(self.tmp.name) / 'carts.sqlite'
        with TestClient(create_app(loading, background=False, cart_path=path)) as restarted:
            self.assertEqual(len(restarted.get('/rec-api/pharmacies/10/cart').json()['items']), 2)
        self.client.put('/rec-api/pharmacies/10/cart', json={'items': []})
        self.assertEqual(self.client.get('/rec-api/pharmacies/10/cart').json()['items'], [])
        bad = {'items': [{'productId': 1, 'qty': 0}]}
        self.assertEqual(self.client.put('/rec-api/pharmacies/10/cart', json=bad).status_code, 422)

    def test_unknown_ids_and_invalid_input(self):
        self.assertEqual(self.client.get('/rec-api/pharmacies/999/suggestions').status_code, 404)
        self.assertEqual(self.client.get('/rec-api/products/12345').status_code, 404)
        self.assertEqual(self.client.get('/rec-api/pharmacies/abc').status_code, 422)
        self.assertEqual(self.client.get('/rec-api/pharmacies/10/suggestions?top_n=-1').status_code, 422)

    def test_failed_model_reports_error_and_503(self):
        from fastapi.testclient import TestClient
        from api import create_app

        def broken():
            raise DatabaseUnavailable("Can't connect to the database at 127.0.0.1:6033")

        with TestClient(create_app(broken, background=False)) as client:
            health = client.get('/rec-api/health').json()
            self.assertEqual(health['status'], 'error')
            self.assertIn("Can't connect", health['error'])
            self.assertEqual(client.get('/rec-api/meta').status_code, 503)

    # While the database can't be reached, the build is tried again.
    def test_unreachable_database_is_retried(self):
        from api import ModelState

        attempts = []

        def flaky():
            attempts.append(1)
            if len(attempts) < 3:
                raise DatabaseUnavailable('tunnel closed')
            return 'service'

        state = ModelState()
        state.load(flaky, retry_seconds=0)
        self.assertEqual((state.status, state.error, state.service, len(attempts)),
                         ('ready', None, 'service', 3))


if __name__ == '__main__':
    unittest.main()
