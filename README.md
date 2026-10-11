# Pharmacy Recommendation System

A purchase recommendation engine for pharmacies that order from a pharmaceutical distributor. It learns from historical sales invoices and pharmacy locations and produces two kinds of recommendations:

- **Cross-selling:** complementary products for the pharmacy's current shopping basket.
- **Homepage:** personalized product suggestions for a pharmacy's landing page.

Both outputs also include **reorder reminders**, which are generics the pharmacy is due to buy again based on its own reorder cycle.

The repository also contains **`web-base44/`**, a separate web front-end that demonstrates the recommendations in a pharmacy ordering interface (see [Web Demo](#web-demo-web-base44)).

## Table of Contents

- [Features](#features)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Installation](#installation)
- [Input Data](#input-data)
- [Usage](#usage)
- [Configuration](#configuration)
- [Using the Code as a Library](#using-the-code-as-a-library)
- [Web API](#web-api)
- [Recommendation Logic](#recommendation-logic)
- [Evaluation Method](#evaluation-method)
- [Docker Deployment](#docker-deployment)
- [Testing](#testing)
- [Web Front-End (web-base44)](#web-front-end-web-base44)
- [Limitations](#limitations)
- [Troubleshooting](#troubleshooting)

## Features

| Component | Technique | Module |
| --- | --- | --- |
| Association rules | FP-Growth frequent itemsets filtered by confidence and lift | `src/association_rules.py` |
| Pharmacy history | Invoice frequency of each generic for the pharmacy | `src/cross_selling.py`, `src/homepage.py` |
| Neighbor history | Purchases of pharmacies within 1 km (haversine BallTree) | `src/geospatial.py` |
| Global popularity | Distinct-invoice purchase counts across all pharmacies | `src/homepage.py` |
| Reorder reminders | Each pharmacy's own median purchase gap per generic | `src/temporal.py` |
| Product selection | Picks one product per generic group from preference and popularity signals | `src/products.py` |
| Evaluation | Precision, Recall, HitRate and NDCG at K on a chronological hold-out | `src/evaluation.py` |

## Project Structure

```text
.
├── main.py                        # Entry point: builds the model and runs all demos
├── api.py                         # Web API for the website (FastAPI, under /rec-api)
├── Dockerfile.api                 # Docker image of the web API
├── requirements.txt               # Pinned Python dependencies
├── docker-compose.yml             # Docker: builds, pushes and runs the API and the website
├── .env.example                   # Template for the Docker Compose settings (.env)
├── src/
│   ├── config.py                  # Data paths, thresholds, scoring weights, demo inputs
│   ├── pipeline.py                # Model-building pipeline and shared RecommenderContext
│   ├── data_preparation.py        # Loading, cleaning, temporal split, baskets, EDA
│   ├── geospatial.py              # Pharmacy locations and nearby-pharmacy lookup
│   ├── association_rules.py       # FP-Growth mining and rule indexing
│   ├── temporal.py                # Reorder statistics, live reorder cache, reminders
│   ├── products.py                # Generic mapping loader and product selection
│   ├── db_export.py               # Exports model and website data from the sales database
│   ├── cross_selling.py           # Basket (cross-selling) recommender
│   ├── homepage.py                # Homepage recommender
│   ├── evaluation.py              # Source explanations and hold-out evaluation CLI
│   ├── service.py                 # JSON views of the model and website data for the API
│   └── tuning.py                  # Scoring-weight tuning CLI (validation/test pharmacies)
├── tests/
│   ├── test_recommendation.py     # Regression tests (use small in-memory fixtures)
│   ├── test_tuning.py             # Tests of the weight tuning
│   ├── test_db_export.py          # Tests of the export helpers
│   └── test_service.py            # Tests of the web service and the API
├── Data/
│   ├── fake_generic_mapping.json  # Old synthetic generic groups (tracked, no longer used)
│   ├── generic_mapping.json       # Real generic groups, written by db_export.py (not in Git)
│   ├── Customers.csv              # Written by db_export.py (private, not in Git)
│   ├── SalesResult.csv            # Written by db_export.py (private, not in Git)
│   └── Products.csv, Stock.csv, Pharmacies.csv, Orders.csv  # Website data (private, not in Git)
└── web-base44/                    # Separate web front-end (Node.js / React), with its Dockerfile
```

## Requirements

- **Python 3.12**
- The packages in [`requirements.txt`](requirements.txt): `pandas`, `numpy`, `matplotlib`, `scikit-learn` and `mlxtend`
- The private input files described in [Input Data](#input-data), exported from the sales database. Only needed to run the model or the evaluation; the tests don't use them.

## Installation

Clone the repository:

```bash
git clone https://github.com/Merixrm/PharmaceuticalRecomendationSystem.git
cd PharmaceuticalRecomendationSystem
```

Then create the virtual environment from the project root (the directory containing `main.py`).

**Linux / macOS**

```bash
python3 -m venv myenv
./myenv/bin/python -m pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
py -3.12 -m venv myenv
.\myenv\Scripts\python.exe -m pip install -r requirements.txt
```

The commands in this README call the virtual environment's Python directly, so activating the environment is optional. On Windows, replace `./myenv/bin/python` with `.\myenv\Scripts\python.exe`.

## Input Data

The files in `Data/` contain confidential customer and sales records, so `.gitignore` keeps them out of Git. They are produced from the company's SQL Server database with `src/db_export.py` (see [Export the data from the database](#export-the-data-from-the-database)). The model reads `Customers.csv`, `SalesResult.csv` and `generic_mapping.json`; the other exported files are for the website.

### `Data/Customers.csv`

Customer (pharmacy) records **with a header row**. All five columns must be present:

| Column | Description |
| --- | --- |
| `MainAccount_ID` | Pharmacy identifier (unique per row) |
| `LatitudePoint` | Latitude in degrees |
| `LongitudePoint` | Longitude in degrees |
| `CompanyType_ID` | Required, but dropped during loading |
| `DepID` | Required, but dropped during loading |

Pharmacies with missing, `(0, 0)` or out-of-range coordinates are kept for recommendations but excluded from the neighbor search.

### `Data/SalesResult.csv`

Sales invoice lines **without a header row**, with the columns in this exact order:

| # | Column | Description |
| --- | --- | --- |
| 1 | `SalesOrders_ID` | Invoice identifier |
| 2 | `MainAccount_ID` | Pharmacy identifier |
| 3 | `ProductMain_ID` | Product identifier |
| 4 | `Qty` | Quantity; rows with zero, negative or non-numeric values are removed |
| 5 | `CreateDate` | Invoice timestamp; each invoice must have a single timestamp |

Example rows:

```text
1001,140300946,31376,2,2024-03-01 10:15:00
1001,140300946,32230,1,2024-03-01 10:15:00
1002,140300947,31376,5,2024-03-02 09:00:00
```

For the evaluation (`holdout=True`), sales must span more than one timestamp so they can be split by time.

### `Data/generic_mapping.json`

Maps each product ID to its generic group, for example `"37345": "GEN-571"` (furosemide 40 mg tablets, shared by all its brands) or `"38896": "P-38896"` (a group of its own). See [Recommendation Logic](#recommendation-logic), point 4. A product missing from this file is treated as a group of its own.

### Website data

| File | One row per | Main columns |
| --- | --- | --- |
| `Products.csv` | product | `name`, `generic_code`, `generic_name`, `generic_id`, `category`, `producer`, `price_toman`, `consumer_price_toman`, `is_active`, `is_deleted` |
| `Stock.csv` | warehouse and product with stock | `WareHouse_ID`, `ProductMain_ID`, `available` (on hand minus reserved) |
| `Pharmacies.csv` | served pharmacy | `name`, `address`, `phone`, `mobile`, `town`, `province`, `warehouse_id`, `warehouse_title` |
| `Orders.csv` | order | `SalesOrders_ID`, `MainAccount_ID`, `CreateDate`, `WareHouse_ID`, `status`, `net_amount_toman` |

Prices are converted from Rial (database) to Toman (website). A pharmacy's `warehouse_id` is the warehouse it ordered from most often in the `SERVING_WAREHOUSE_DAYS` before its latest order; its stock is that warehouse's stock.

### Export the data from the database

1. Fill in the `DB_*` settings in `.env` (see `.env.example`). Never commit `.env`: it holds the database password.
2. Open the SSH tunnel to the database in a separate terminal and keep it open, for example:

   ```bash
   ssh <ssh-user>@<ssh-server> -p <ssh-port> -L 127.0.0.1:6033:<db-host>:<db-port>
   ```

3. Run the export (it only reads from the database):

   ```bash
   ./myenv/bin/python src/db_export.py                      # from EXPORT_START_DATE
   ./myenv/bin/python src/db_export.py --start 2026-01-01   # another start date
   ```

What is exported:

- **Sales** (`WM.SalesOrders`, `WM.SalesOrderDetails`, `Product.BarcodeMain`): undeleted, non-draft orders of customers of type `CUSTOMER_COMPANY_TYPE`, with their undeleted lines with a positive quantity. Free gift lines (`IsSysOffer = 1`) are left out, because the pharmacy did not choose them.
- **Customers and pharmacies** (`Accounts.MainAccount`): the customers of type `CUSTOMER_COMPANY_TYPE`.
- **Products** (`Product.ProductMain`): price of the newest priced barcode, therapeutic category (`Product.RemedyCategory`) and producer.
- **Stock** (`WM.Stock`), **orders** and their status (`WM.SalesOrders_StateInfo`).

Every file is first written next to its target and then moved into place, so the model never reads a half-written file.

## Usage

### Run the application and recommendation demos

```bash
./myenv/bin/python main.py
```

This builds the model on all available invoices, prints exploratory data analysis and shows charts. It then prints example recommendations from the association rules, pharmacy history and neighbors, followed by the combined cross-selling and homepage outputs. If a chart window pauses execution, close it to continue.

On a terminal or server without a graphical display (Linux/macOS), use:

```bash
MPLBACKEND=Agg ./myenv/bin/python main.py
```

To choose the pharmacy and basket used by the demos, set `DEMO_PHARMACY_ID` and `DEMO_BASKET` in `src/config.py`.

### Run the recommendation quality evaluation

Evaluate a reproducible random sample of up to 100 eligible invoices per task, returning up to 10 recommendations per case:

```bash
./myenv/bin/python src/evaluation.py --max-cases 100 --top-n 10
```

Evaluate all eligible cases (this may take longer):

```bash
./myenv/bin/python src/evaluation.py
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--max-cases N` | all cases | Seeded sample size **per task**; limits evaluation cases, not training data |
| `--top-n K` | `10` | Number of regular recommendations requested and the K used by the metrics |
| `--help` | | Show all options |

The command builds a separate model with `build_pipeline(holdout=True)`, which trains only on the earlier invoices (see `TEMPORAL_SPLIT_RATIO`) and keeps the later ones as unseen test data. It then prints a summary table of held-out metrics for the `cross_selling` and `homepage` tasks.

### Tune the scoring weights

The blend weights in `src/config.py` (cross-selling, homepage and product selection) can be chosen from data instead of by hand:

```bash
./myenv/bin/python src/tuning.py --max-cases 1000 --step 0.1
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--max-cases N` | `1000` | Seeded sample size **per task** of held-out cases |
| `--top-n K` | `10` | Number of regular recommendations and the K of the metrics |
| `--step S` | `0.1` | Grid step of the weights (must divide 1); smaller is finer but slower |

How it works:

1. It builds the evaluation model (`holdout=True`) and the same held-out cases as the evaluation.
2. The cases are split **by pharmacy** into two halves: **validation** and **test**. No pharmacy is in both.
3. On the validation half it tries every weight combination on the grid (each blend sums to 1) and keeps the one with the highest mean NDCG@K. The current weights win ties, so they only change for a real improvement. The cross-selling and homepage blends are tuned first, then the product selection weights shared by both.
4. It prints the metrics of the current and the tuned weights on **both** halves. Only the test half shows whether the improvement is real: it played no part in choosing the weights.
5. It prints the suggested settings. Nothing is written automatically; copy them into `src/config.py` if the test half confirms the improvement.

Rerun the tuning whenever the data changes substantially. The weights in `src/config.py` were tuned on the old synthetic generic groups and should be retuned on the exported data.

### Run the web API

```bash
MPLBACKEND=Agg ./myenv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

The model is built in the background (about three minutes and ~6 GB of RAM on the full data). Meanwhile `http://localhost:8000/rec-api/health` reports `loading`, and it reports `ready` once the API can answer. Interactive documentation is at `http://localhost:8000/rec-api/docs`. See [Web API](#web-api).

### Use individual modules

Files such as `src/homepage.py`, `src/cross_selling.py` and `src/pipeline.py` provide reusable functions and classes. They have no command-line entry points of their own; use them through `main.py` or import them as shown in [Using the Code as a Library](#using-the-code-as-a-library).

## Configuration

All settings live in [`src/config.py`](src/config.py).

| Setting | Default | Purpose |
| --- | --- | --- |
| `CUSTOMERS_CSV`, `SALES_CSV`, `GENERIC_MAPPING_PATH` | files in `Data/` | Input file locations |
| `PRODUCTS_CSV`, `STOCK_CSV`, `PHARMACIES_CSV`, `ORDERS_CSV` | files in `Data/` | Website data written by `src/db_export.py` |
| `EXPORT_START_DATE` | `2025-01-01` | First invoice date exported (`--start` overrides it) |
| `CUSTOMER_COMPANY_TYPE` | `5` | Customer type exported (5 = regular private customers) |
| `CATCH_ALL_GENERIC_CODES` | `2100`, `2101`, `8000` | Generic codes that are broad categories; their products get groups of their own |
| `SERVING_WAREHOUSE_DAYS` | `90` | Window for choosing a pharmacy's serving warehouse |
| `RIAL_PER_TOMAN` | `10` | Currency conversion for prices |
| `NEIGHBOR_RADIUS_KM` | `1` | Radius for "nearby pharmacies" |
| `FP_MIN_SUPPORT` | `0.0003` | Minimum FP-Growth itemset support |
| `RULE_MIN_CONFIDENCE` / `RULE_MIN_LIFT` | `0.4` / `1.2` | Association-rule filters |
| `RECENT_PREFERENCE_DAYS` | `90` | Window for the recent-preference product signal |
| `PHARMACY_PREFERENCE_WEIGHT`, `RECENT_PREFERENCE_WEIGHT`, `LOCAL_POPULARITY_WEIGHT`, `GLOBAL_POPULARITY_WEIGHT` | `0.20`, `0.20`, `0.30`, `0.30` | Product selection within a generic |
| `TEMPORAL_SPLIT_RATIO` | `0.8` | Fraction of the **date range** used for training in evaluation (`holdout=True`) only |
| `MIN_REORDER_PATTERN_SAMPLES` | `3` | Minimum purchase gaps of the pharmacy's own (purchases − 1) before its cycle for a generic is trusted |
| `MIN_REORDER_REGULARITY` | `0.0` | Minimum regularity of the pharmacy's cycle; `0` disables the filter |
| `MAX_REORDER_OVERDUE_CYCLES` | `1` | Further intervals after the due date during which a reminder is still shown |
| `MAX_REORDER_REMINDERS` | `10` | Most reminders shown per pharmacy, most due right now first |
| `RULE_WEIGHT`, `SELF_WEIGHT`, `NEIGHBOR_WEIGHT` | `0.70`, `0.10`, `0.20` | Cross-selling blend (sums to 1) |
| `SELF_HOME_WEIGHT`, `NEIGHBOR_HOME_WEIGHT`, `POPULARITY_HOME_WEIGHT` | `0.60`, `0.00`, `0.40` | Homepage blend (sums to 1) |
| `DEMO_PHARMACY_ID`, `DEMO_BASKET` | | Inputs used by `main.py` demos |

## Using the Code as a Library

Run this example from the project root after installing dependencies and providing the input CSV files:

```python
import sys

sys.path.insert(0, "src")
from pipeline import build_pipeline

artifacts = build_pipeline(verbose=False)

cross = artifacts["recommender"].cross_selling_recommend_products(
    pharmacy_id=140300946,
    current_basket=[31376, 32230],
    top_n=10,
)
home = artifacts["homepage"].homepage_recommend_products(
    pharmacy_id=140300946,
    top_n=10,
)

print(cross)
print(home)
```

`build_pipeline()` returns a dictionary of artifacts. The most useful entries are `recommender` (a `CrossSellingRecommender`), `homepage` (a `HomepageRecommender`), `train_data`, `test_data`, `rules`, `neighbor_dict` and `product_to_generic`.

By default the model is trained on **all** invoices, so recommendations use the most recent purchases and every known product; `test_data` is then empty and `cutoff_date` is `None`. Pass `holdout=True` only for evaluation: the model is then trained on the earlier invoices and the later ones are returned as `test_data` for `evaluate_holdout()`.

Both methods accept an optional `as_of_date`. Without it the call is **live**; with it the call is **historical** (see [Live and historical mode](#live-and-historical-mode)).

### Output format

Each call returns a list of dictionaries. The list contains **all due reorder reminders first**, followed by up to `top_n` regular suggestions, with no duplicate generics. Its length can therefore exceed `top_n`, and even `top_n=0` returns the due reminders. Use `recommendation_type` to render the two sections separately. A generic already in the current basket is excluded from both sections.

Fields present in every item:

| Field | Description |
| --- | --- |
| `generic_id` | Recommended generic group, e.g. `GEN-571`, or `P-<product id>` for a product in a group of its own |
| `generic_score` | Score used to rank the generic |
| `generic_scores` | Per-source components of `generic_score` |
| `selected_product_id` | Product chosen to represent the generic |
| `product_score` | Final score of the selected product within its generic |
| `product_scores` | Product selection features and final score |
| `source` | Sources that contributed a nonzero score (e.g. `["self", "neighbor"]`) |
| `graph` | Generic–product graph used for the product choice (for explanation) |
| `recommendation_type` | `reorder` or `regular` |
| `is_mandatory` | `True` for reorder reminders, `False` for regular suggestions |

Additional fields on `reorder` items: `due_date`, `last_purchase_date`, `expected_reorder_interval`, `regularity_score`, `reorder_score` and `overdue_days`.

### Live and historical mode

**Live calls** (no `as_of_date`) read the system clock on every request and check the configured sales CSV:

- The first call reads the complete positive purchase history, including purchases made after the model was built. Appended or corrected sales trigger a refresh. Both engines share the cache.
- Last purchase dates and median intervals are recomputed for known generics, so new purchases move reminders forward without retraining the regular recommendations.
- Future-dated rows are ignored until their timestamp arrives.
- Missing, unreadable or concurrently modified files raise an explicit error rather than silently serving stale reminders. Update the CSV atomically where possible.
- This reads a local sales file, not an external sales system; new purchases must first reach that file.

**Historical calls** (explicit `as_of_date`) use only the frozen training reorder statistics and never read the live CSV. The evaluation always passes explicit dates. Dates earlier than the training reference date are rejected.

In both modes:

- New product IDs absent from the model's generic mapping are excluded until the model is rebuilt. New purchases of known products and new pharmacies are supported.
- Naive timestamps follow the server's local time; timezone-aware histories use their timezone.
- Qty handling is the same.

Single-source functions (`fp_growth_based_recommendations`, `self_recommend_products`, `neighbor_recommend_products`) and the explanation tables in `src/evaluation.py` also work at the generic-group level. These explanations are not quality metrics.

## Web API

[`api.py`](api.py) serves the engine over HTTP for the website. It builds the model once, in a background thread, when the server starts, and keeps it in memory. [`src/service.py`](src/service.py) converts engine output into JSON and adds the website data exported by `src/db_export.py`: product names, prices and producers, stock per warehouse, pharmacy profiles and order headers. All routes are under `/rec-api`, because the Base44 development proxy already uses `/api`.

| Method and path | Returns | Used by |
| --- | --- | --- |
| `GET /rec-api/health` | `{"status": "loading" \| "ready" \| "error", "error"}` | Status banner, Docker health check |
| `GET /rec-api/meta` | Data range and counts | Profile, data notice |
| `GET /rec-api/pharmacies?query=&limit=` | Pharmacies with sales, most active first; `query` matches the name or the code | Pharmacy picker |
| `GET /rec-api/pharmacies/{id}` | Name, address, phone, town, serving warehouse, location, neighbor and order counts | Profile, sidebar, header |
| `GET /rec-api/pharmacies/{id}/suggestions?top_n=12` | Homepage recommendations: due reminders, then regular suggestions | Dashboard, suggestions |
| `POST /rec-api/pharmacies/{id}/cross-sell` | Body `{"products": [31376, ...], "top_n": 12}`; basket recommendations, each with a page `section` | New order |
| `GET /rec-api/pharmacies/{id}/reorders` | Due reorder reminders | Reorder page, dashboard |
| `GET /rec-api/pharmacies/{id}/history?limit=&offset=` | Orders, newest first, with status, paid total and paid lines | Purchase history, dashboard |
| `GET /rec-api/pharmacies/{id}/nearby-trends?top_n=` | Share of neighbors buying each generic and each category; `hidden` below `TREND_MIN_NEIGHBORS` | Nearby trends, dashboard |
| `GET /rec-api/products?query=&limit=&offset=&pharmacy_id=` | Active products, most purchased first | Products, new-order search |
| `GET /rec-api/products/{id}?pharmacy_id=` | One product and the other products of its generic group | |
| `GET /rec-api/rules?limit=&min_lift=` | Strongest association rules, with generic names | |

`pharmacy_id`, where accepted, makes `stock` the stock of that pharmacy's serving warehouse. Unknown pharmacies or products return `404`, and invalid parameters return `422`. While the model is loading or has failed, the data routes return `503`; the website then retries every few seconds.

Each recommendation item contains `type` (`reorder` or `regular`), `product` (`name`, `generic`, `category`, `producer`, `price` and `consumerPrice` in Toman, `stock` and `inStock` for the pharmacy), `level` and `reasons` (for the badge and explanation), `factors` (product-choice features as percentages), the raw `genericScores`, and, for reminders, `lastPurchaseDate`, `dueDate`, `intervalDays` and `overdueDays`.

Things to know:

- **Only products in stock are recommended.** A product counts as in stock when the pharmacy's serving warehouse has sellable stock of it; a pharmacy without a known warehouse uses the stock of all warehouses. If no product of a generic is in stock, the generic is not recommended. Products without a price are recommended and shown without one.
- **No authentication.** Any caller can read any pharmacy's data by changing the ID. Keep the API on an internal network, and add login and a pharmacy check before exposing it (see [Limitations](#limitations)).
- Purchase history, stock and prices come from the files loaded at startup; export the data again and restart the API to show newer ones. Reorder reminders follow the live sales file as described in [Live and historical mode](#live-and-historical-mode).
- Run a single worker (`--workers 1`): each worker would build its own copy of the model.
- To call the API from another origin, list it in `API_CORS_ORIGINS` (comma-separated). The website normally needs no CORS because it calls `/rec-api` on its own origin through a proxy.

## Recommendation Logic

1. **Cleaning.** Duplicate rows, invalid identifiers or dates, and invalid or nonpositive quantities are removed before use. The model represents positive purchases; it does not offset returns against earlier purchases.
2. **Chronological split (evaluation only).** With `holdout=True`, invoices are split by time; the default serving model is trained on all of them. The cutoff is the start of the date range plus 80% of its duration, rather than 80% of rows or invoices. Each invoice must have a single timestamp. Data with only one timestamp is rejected with an explicit error.
3. **Training-only statistics.** Regular recommendation statistics, association rules, product preferences and historical reorder patterns are built only from training data (all invoices by default, the earlier ones with `holdout=True`). Live reorder reminders use the latest available sales separately. Single-product invoices and infrequent products remain in the history; the FP-Growth support threshold controls the frequency required for pattern extraction.
4. **Real generic groups.** Products that share a generic code (`Product.ProductMain.GenericCode`, for example all brands of furosemide 40 mg tablets) form one group `GEN-<code>` and are treated as substitutes. Products without a code, with the placeholder code `0` or with one of the `CATCH_ALL_GENERIC_CODES` (food supplements, herbal medicines, medical devices, which are broad categories rather than substitutes) each form a group of their own `P-<product id>`. The mapping is written to `Data/generic_mapping.json` by the export. Only training products can be recommended, even if the mapping contains additional products.
5. **Cross-selling score.** Regular cross-selling combines three normalized sources:
   - association rules (weight 0.70): the strongest applicable rule's `confidence × log(1 + lift)`, divided by the maximum over all rules
   - pharmacy history (weight 0.10): the generic's invoice count relative to the pharmacy's most frequent generic
   - neighbor history (weight 0.20): the fraction of nearby pharmacies that bought the generic

   The weights were chosen with `src/tuning.py` (see [Tune the scoring weights](#tune-the-scoring-weights)) on the old synthetic generic groups; retune them on the exported data. Generic groups already in the basket are excluded.
6. **Homepage score.** Homepage recommendations combine pharmacy history (0.60), neighbor history (0.00) and overall popularity (0.40), as chosen with `src/tuning.py`. Neighbor history is kept as a source, so a retuning can bring it back. Purchase frequency is measured by distinct invoices.
7. **Generic first, then product.** Both outputs rank generic groups first, then select one product from each group. Product selection uses historical preference, purchases in the last 90 days of training, local popularity and overall popularity. The product selection score does not change the generic ranking.
8. **Reorder reminders.** Reorder is an independent reminder component shared by both engines:
   - Each pharmacy's reorder cycle is learned separately for every generic, from its own consecutive purchase days. The **median gap** becomes its expected reorder interval. Pharmacies of different sizes reorder the same generic at very different rates, so pooling their gaps (the previous approach) produced reminders that were rarely followed by a purchase.
   - The **regularity score** is `1 − std(gaps) / mean(gaps)` of the pharmacy's own gaps, clipped to [0, 1].
   - A pharmacy–generic pair qualifies only with at least `MIN_REORDER_PATTERN_SAMPLES` gaps (four purchases with the default), a positive median and a regularity score of at least `MIN_REORDER_REGULARITY`.
   - The due date is the last purchase day plus the interval. The reminder is shown from the due date until `MAX_REORDER_OVERDUE_CYCLES` more intervals have passed; after that the pharmacy has most likely stopped buying the generic and the reminder is dropped.
   - Reminders inside that window are shown in the reorder section, regardless of the regular `top_n` limit: the most due right now (highest `reorder_score`) first, at most `MAX_REORDER_REMINDERS` per pharmacy.
   - The `reorder_score` rises toward the due date, then halves for each additional interval, multiplied by regularity. It orders the reminders and chooses which ones are shown when there are more than `MAX_REORDER_REMINDERS`.


## Evaluation Method

`Precision@K`, `Recall@K`, `HitRate@K` and `NDCG@K` are measured at the **actual product level**. Precision uses K as the denominator even when fewer than K recommendations are returned. Fixed-K metrics score only the first K displayed entries (reminders first); extra mandatory reminders remain in the output and are counted in `displayed_reorders`.

- **Cross-selling:** part of each multi-product test invoice is revealed as the basket, and the remaining products are the prediction targets, using a roughly half-and-half split. Single-product invoices are skipped and counted in `skipped_singletons`. Hiding uses a fixed random seed and does not model the actual order in which products were added.
- **Homepage:** the model fixed at the end of training predicts each pharmacy's first future invoice. This explicitly uses the training reference date for homepage reminders, which measures future prediction rather than simulating daily model updates. Cross-selling explicitly uses the test invoice date. Neither evaluation calls the live clock.
- Unknown products remain in the targets, and failing to predict them counts as an error. The output reports `evaluated_cases`, `eligible_cases` and `unknown_targets`.
- Metrics are averaged across invoices. A hidden product whose generic group is already in the visible basket may be unrecoverable under the policy that excludes duplicate generic groups.

## Docker Deployment

Docker runs two services, defined in [`docker-compose.yml`](docker-compose.yml):

| Service | Image | Contents |
| --- | --- | --- |
| `api` | `cr.samiansoft.com/pharmacuticalrs-api:<IMAGE_TAG>` | The Python engine and web API ([`Dockerfile.api`](Dockerfile.api)). `./Data` is mounted into the container; it is never copied into the image. The service is not published on the host. |
| `web` | `cr.samiansoft.com/pharmacuticalrs-web:<IMAGE_TAG>` | The website ([`web-base44/Dockerfile`](web-base44/Dockerfile)), served by nginx on `WEB_PORT`. nginx forwards `/rec-api/` to the `api` service. |

Both images are built on one machine, pushed to the registry and pulled on the server. You need Docker with Docker Compose v2 (`docker compose`).

| File | Purpose |
| --- | --- |
| [`docker-compose.yml`](docker-compose.yml) | The `api` and `web` services: image names and tags, data volume, host port, restart policy |
| [`.env.example`](.env.example) | Template for the `.env` settings file |
| [`Dockerfile.api`](Dockerfile.api) | Python image that runs `uvicorn api:app` |
| [`.dockerignore`](.dockerignore) | Lets only `api.py`, `src/` and `requirements.txt` into the API image |
| [`web-base44/Dockerfile`](web-base44/Dockerfile) | Two-stage build: Node builds `dist/`, nginx serves it |
| [`web-base44/nginx.conf`](web-base44/nginx.conf) | nginx site: client-side routes, `/rec-api/` proxy, caching, gzip |
| [`web-base44/.dockerignore`](web-base44/.dockerignore) | Keeps `node_modules/`, `dist/` and `.env*` files out of the image |

The server needs **about 6 GB of free RAM** for the API (8 GB or more in total), and the exported data files in `Data/` next to `docker-compose.yml` (see [Export the data from the database](#export-the-data-from-the-database)). The containers never connect to the database.

### Settings (`.env`)

Both machines read their settings from `.env` next to `docker-compose.yml`. `.env` is ignored by Git.

```bash
cp .env.example .env    # then edit the values
```

| Variable in `.env` | Example | Meaning |
| --- | --- | --- |
| `IMAGE_TAG` | `1.0.0` | Version of the image to build, push and run. Required. Use a new value for every build that changes the website |
| `WEB_PORT` | `80` | Host port the website is published on |

Both machines must be logged in to the registry:

```bash
docker login cr.samiansoft.com
```

### 1. Build and push the images (build machine)

After changing the code, raise `IMAGE_TAG` in `.env`, then run:

```bash
docker compose build
docker compose push
```

The build downloads the `node:22-slim`, `nginx:stable-alpine` and `python:3.12-slim` base images from Docker Hub, the npm packages from the npm registry and the Python packages from PyPI, so the build machine needs access to all three. The server only pulls the finished images, so it doesn't need them.

To check the images locally before pushing, run `docker compose up -d` and open `http://localhost:<WEB_PORT>`. The pages fill in once the model is ready, about three minutes after start.

### 2. Start the services (server)

The server needs `docker-compose.yml`, `.env` and the data files. Cloning the repository is the simplest way to get the first two:

```bash
git clone https://github.com/Merixrm/PharmaceuticalRecomendationSystem.git
cd PharmaceuticalRecomendationSystem
cp .env.example .env         # set IMAGE_TAG to the pushed version, and WEB_PORT
# copy the files exported by src/db_export.py into Data/
docker compose up -d         # pulls the images and starts the API and the website
docker compose ps            # web becomes "healthy" in ~30 s, api in ~3 minutes
sudo systemctl enable docker # start Docker, and so the services, after a reboot
```

Open `http://<server-ip>` (or `http://<server-ip>:<WEB_PORT>`). If the server has a firewall, allow that port, for example `sudo ufw allow 80/tcp`. With `restart: unless-stopped`, the website restarts after a crash or a reboot, unless it was stopped with `docker compose stop` or `docker compose down`.

If the image can't be pulled (for example because the server isn't logged in to the registry), Compose builds it from `web-base44/` instead. That build needs Docker Hub and npm access.

### Updating and stopping

```bash
git pull                   # latest docker-compose.yml and .env.example
# set IMAGE_TAG in .env to the new version
docker compose up -d       # pulls the new image and replaces the container
docker compose logs -f web # view website logs
docker compose logs -f api # view API logs (model loading errors appear here)
docker compose down        # stop and remove the container
```

### Docker troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `required variable IMAGE_TAG is missing a value` | There is no `.env` file, or it has no `IMAGE_TAG`. Run `cp .env.example .env` next to `docker-compose.yml`. |
| `unauthorized` or `denied` when pushing | Run `docker login cr.samiansoft.com`. The repository `pharmacuticalrs-web` must exist in the registry, or you must be allowed to create it. |
| The server starts building the image (`Building`, `npm ci`) instead of pulling it | The pull failed: the server isn't logged in to the registry, or `IMAGE_TAG` in `.env` doesn't match a pushed tag. Press Ctrl+C, fix the login or the tag, then run `docker compose up -d` again. |
| `port is already allocated` or `address already in use` | Another program uses `WEB_PORT`. Stop it, or set a different `WEB_PORT` in `.env`. |
| The site doesn't open from other computers | Allow `WEB_PORT` in the server firewall, and use the server's IP address, not `localhost`. |
| Changes don't appear after `docker compose up -d` | The image wasn't rebuilt under a new tag. Raise `IMAGE_TAG`, then build, push and run `docker compose up -d` again. |
| The site shows "سرویس پیشنهاد در دسترس نیست" | The API failed to start or to build the model. Run `docker compose logs api`; the usual cause is missing files in `Data/`. |
| The site keeps showing the model-loading message | The model takes about three minutes to build. If it never finishes, check `docker compose logs api` and the server's free memory. |

## Testing

```bash
./myenv/bin/python -m unittest discover -s tests -v
```

The tests use small, independent datasets and don't require the customer or sales CSV files. They cover data cleaning, rule mining, the temporal split, reorder statistics and reminders, live CSV refresh, both recommenders, product selection, the evaluation metrics, the `main.py` demos, the export helpers, and the web service and API (`tests/test_service.py`; the HTTP tests are skipped when `fastapi` or `httpx` is not installed).

## Web Front-End (web-base44)

`web-base44/` is a React + Vite front-end built on [Base44](https://base44.com): dashboard, suggestions, new order with cross-selling, reorder reminders, purchase history, nearby trends, products and profile.

- These pages read real data from the [Web API](#web-api): product names, generic names, producers, prices in Toman, stock of the pharmacy's warehouse, recommendation reasons, order status and the pharmacy profile. In development, Vite forwards `/rec-api` to `http://localhost:8000`; in Docker, nginx forwards it to the `api` service.
- There is no link between a login and a pharmacy yet, so the user picks the active pharmacy by name or code (the "تغییر" button in the sidebar). By default, the most active pharmacy is shown.
- The knowledge-graph page (`/knowledge-graph`) still uses its own demonstration data (`web-base44/src/data/`).
- It has its own dependencies (`package.json`) and setup instructions. See [`web-base44/README.md`](web-base44/README.md).

To run both locally, start the API ([Run the web API](#run-the-web-api)), then in another terminal:

```bash
cd web-base44
npm install
npm run dev
```

## Limitations

- About a third of sales are products in groups of their own (catch-all codes or no code), so no substitutes are known for them.
- The live reorder cache reads a local CSV file; there is no connection to a live sales database.
- Products first sold after the model was built are recommended only after the model is rebuilt.
- The model uses positive purchases only; returns are not netted against earlier purchases.
- The web API has no authentication, and logins are not linked to pharmacies yet: the user picks a pharmacy in the website.
- Association rules cover only about 300 generics (mostly product families bought together), so most baskets match no rule and cross-selling then relies on the pharmacy's own history and its neighbors.
- Data quality follows the database: for example, a product whose `GenericName` in the database is wrong is grouped with the wrong generic.

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `FileNotFoundError` for `Customers.csv` or `SalesResult.csv` | Export them with `src/db_export.py` (see [Export the data from the database](#export-the-data-from-the-database)). |
| `RuntimeError: Set DB_... in .env` | Fill in the missing database settings in `.env`. |
| Export fails to connect | Check that the SSH tunnel is open and listening on `DB_HOST:DB_PORT`. |
| `KeyError: 'CompanyType_ID'` or `'DepID'` | `Customers.csv` must include these columns, even though they are dropped. |
| `ValueError: Each invoice must have one CreateDate ...` | An invoice has lines with different timestamps; fix the source data. |
| `ValueError: Temporal evaluation needs at least two distinct invoice dates.` | The sales file covers only one timestamp. |
| `ValueError: as_of_date cannot precede the training reference date.` | Pass a date on or after the last training date, or omit `as_of_date`. |
| `RuntimeError: Sales file changed during refresh` | The CSV was written during a live request; retry the call. |
| Execution stops while plots are shown | Close the chart windows, or run with `MPLBACKEND=Agg`. |
| `./myenv/bin/pip: cannot execute` | The virtual environment was moved or copied. Use `./myenv/bin/python -m pip`, or recreate `myenv`. |
