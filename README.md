# Pharmacy Recommendation System

A purchase recommendation engine for pharmacies that order from a pharmaceutical distributor. It learns from historical sales invoices and pharmacy locations, works on **product IDs only** (no drug-specific grouping), so it fits any product catalog, and produces:

- **Homepage suggestions:** products the pharmacy is likely to want, apart from those it buys on a cycle of its own.
- **Reorder list:** the products the pharmacy buys on a cycle that are due, overdue or due within two weeks.
- **Basket suggestions:** products to add to the pharmacy's current order.

Every suggestion carries its **reasons** (the pharmacy's buying cycle, how often it buys the product, pharmacies with similar purchases, its buying persona, nearby pharmacies, popularity, season, the basket), each with its share of the score and the figures behind it, written as Persian sentences. Users can **like or dislike** a suggestion; a disliked product is not suggested again, and the votes and clicks are kept to train the model later.

The repository also contains **`web-base44/`**, the web front-end of the pharmacy ordering interface (see [Web Front-End](#web-front-end-web-base44)).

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
| Pharmacy profiles | Buying personas (NMF of the TF-IDF-weighted pharmacy-product matrix) and the 30 pharmacies with the most similar purchases (cosine) | `src/profiles.py` |
| Purchase model | Candidates per pharmacy, features in reason groups, gradient-boosted classifier of a purchase within 30 days, trained on past snapshots | `src/ranker.py` |
| Basket model | Product pairs bought together (smoothed confidence and lift), multi-item FP-Growth rules, and a gradient-boosted classifier over them and the pharmacy features | `src/basket.py` |
| Engine | Trains both models, scores every candidate once, answers homepage, reorder and basket requests with reasons | `src/engine.py` |
| Reasons | Each feature group's contribution: the drop in the predicted log-odds when the group is set to "no signal" | `src/ranker.py`, `src/engine.py` |
| Feedback | Local log of impressions, clicks, additions to the order and like / dislike votes; dislikes hide products | `src/feedback.py` |
| Evaluation | Precision, Recall, HitRate and NDCG at K on a chronological hold-out, against popular-product baselines, with 95% intervals | `src/evaluation.py` |

## Project Structure

```text
.
├── api.py                         # Web API for the website (FastAPI, under /rec-api)
├── Dockerfile.api                 # Docker image of the web API
├── requirements.txt               # Pinned Python dependencies
├── docker-compose.yml             # Docker: builds, pushes and runs the API and the website
├── .env.example                   # Template for the Docker Compose settings (.env)
├── generic_overrides.csv          # Hand-checked corrections of the database's generic groups
├── scripts/                       # Start the API and website, rebuild the model nightly (cron)
├── src/
│   ├── config.py                  # Data paths and all settings
│   ├── data_preparation.py        # Loading, cleaning and the temporal split
│   ├── geospatial.py              # Pharmacy locations and nearby-pharmacy lookup
│   ├── profiles.py                # Pharmacy buying personas and similar pharmacies
│   ├── ranker.py                  # Candidates, features and the purchase model with reasons
│   ├── basket.py                  # Basket pairs, multi-item rules and the basket model
│   ├── engine.py                  # The engine served to the website (homepage, reorders, basket)
│   ├── feedback.py                # Local log of the website's events and like / dislike votes
│   ├── cart.py                    # Each pharmacy's cart on the website, kept across reloads
│   ├── site_data.py               # Sales, neighbors, generic groups and rules for the other pages
│   ├── association_rules.py       # FP-Growth mining of the generic rules page
│   ├── products.py                # Generic groups of the products, blocked products
│   ├── service.py                 # JSON views of the engine and website data for the API
│   ├── evaluation.py              # Hold-out evaluation CLI
│   ├── data_source.py             # Picks the data source (DATA_SOURCE: database or csv)
│   ├── database.py                # Reads the data straight from the sales database (read-only)
│   ├── csv_store.py               # Writes the tables as CSV files in Data/ and reads them back
│   ├── local_store.py             # Keeps the processed data and the trained model across restarts
│   ├── db_store.py                # The model's outputs and the feedback in a database schema (DB_STORE_SCHEMA)
│   └── name_check.py              # Lists products whose name disagrees with their generic group
├── tests/                         # Unit tests on small generated data
├── Data/                          # Local store, saved model, feedback log, CSV files (private, not in Git)
└── web-base44/                    # Web front-end (Node.js / React), with its Dockerfile
```

## Requirements

- **Python 3.12**
- The packages in [`requirements.txt`](requirements.txt): `pandas`, `numpy`, `scikit-learn`, `mlxtend`, and `fastapi` / `uvicorn` for the API
- Read access to the sales database (see [Input Data](#input-data)). Only needed to run the model or the evaluation; the tests don't use it.

## Installation

Clone the repository:

```bash
git clone https://git.samiansoft.com/mvp/pharmaceuticalrecomendationsystem.git
cd pharmaceuticalrecomendationsystem
```

Then create the virtual environment from the project root (the directory containing `api.py`).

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

The data comes from the company's SQL Server database, read with read-only queries in [`src/database.py`](src/database.py). The `DATA_SOURCE` setting picks how the API gets it each time it builds the model:

| `DATA_SOURCE` | The API reads | Refreshing the data |
| --- | --- | --- |
| `database` (default) | the tables **straight from the database**, into memory; no files are written (about 3 minutes for ~5.4 million sales lines, ~1 GB of RAM while reading) | restart the API |
| `csv` | the CSV files in `Data/` ([`src/csv_store.py`](src/csv_store.py)), written from the database beforehand; the database is not needed while the API starts | write the files again, then restart the API |

Set it in `.env` (`DATA_SOURCE=csv`), as an environment variable of the same name (which wins), or in `src/config.py`. Both sources give the model exactly the same tables (see [What is read](#what-is-read)); the generic groups are always computed from the products' codes and the current [`generic_overrides.csv`](generic_overrides.csv). [`scripts/refresh_data.sh`](scripts/refresh_data.sh) handles both (see [Rebuild the model automatically](#rebuild-the-model-automatically)).

To write the CSV files by hand (with the database reachable):

```bash
./myenv/bin/python src/database.py --save-csv
```

The files keep the format of the earlier exports: `Customers.csv`, `SalesResult.csv` (no header row: `SalesOrders_ID`, `MainAccount_ID`, `ProductMain_ID`, `Qty`, `CreateDate`), `Products.csv`, `Stock.csv`, `Pharmacies.csv` and `Orders.csv`, with the columns listed in [What is read](#what-is-read). Each file is written next to its target and then moved into place, so a reader never sees a half-written file. `Customers.csv` and `SalesResult.csv` are required; without the others the website shows less (no names, prices, stock or order status).

### Local store: data and model kept across restarts

The data and the trained model live in memory while the API runs; [`src/local_store.py`](src/local_store.py) also keeps them on disk, so a restart does not lose them:

| File | Contents |
| --- | --- |
| `Data/local_store.sqlite` | The latest processed tables (customers, sales, products, stock, pharmacies, orders, generic groups), saved each time fresh data is read, and a `store_info` table: when and from where they were saved, and when the model was saved |
| `Data/model.pkl` | The trained model |

When the API starts:

1. **A saved model exists and no rebuild was asked:** it is loaded in seconds, without reading the database. This is every ordinary restart (a crash, a reboot, `docker compose restart api`).
2. **The first start, a rebuild request, or a code change:** the API reads fresh data from `DATA_SOURCE`, saves it in `Data/local_store.sqlite`, trains (about 15 minutes) and saves the model. [`scripts/refresh_data.sh`](scripts/refresh_data.sh) asks for a rebuild by writing `Data/.rebuild`; to ask by hand: `./myenv/bin/python src/local_store.py --rebuild`, then restart the API. The saved model is tied to a fingerprint of the code in `src/`, so a new version never loads a model made by the old one.
3. **The database can't be reached during a rebuild:** the API keeps serving the saved model and tries the rebuild again at its next start; without a saved model it trains on the data in the local store; with neither it retries every 5 minutes.

`/rec-api/meta` reports `"model": "saved"` or `"built"`, `modelSavedAt` and `dataSource` (`database`, `csv`, or `local` when trained on the local store). `./myenv/bin/python src/local_store.py` prints what is saved. The users' likes and clicks stay in `Data/feedback.sqlite`, as before, and so does each pharmacy's cart on the website (`GET` / `PUT /rec-api/pharmacies/{id}/cart`, [`src/cart.py`](src/cart.py)): it is saved after every change and comes back after a page reload or a restart, even while the model is loading.

### The model's outputs in the database

With `DB_STORE_SCHEMA` set in `.env` (for example `DB_STORE_SCHEMA=rec`), [`src/db_store.py`](src/db_store.py) saves what the model produces, and the website's feedback, in that schema of the database `DB_NAME` names. It creates the schema and the tables when they are missing. Without the setting nothing is written to the database; the sales tables are only read either way.

| Table | One row per | Kept |
| --- | --- | --- |
| `ModelRuns` | Model build: `RunDate`, `Status` (`writing`, `complete`, `failed`), data range, counts, `ModelVersion` | All runs |
| `PharmacySuggestions` | Homepage suggestion of a pharmacy: `Position`, `RecommendationType`, `Rank`, `ProductMain_ID`, `GenericID`, `Score`, `ReasonCodes`, `ReasonText` | `REC_HISTORY_DAYS` (90) |
| `ReorderReminders` | Product on a pharmacy's reorder list: `PurchaseCount`, `IntervalDays`, `LastPurchaseDate`, `DueDate`, `DaysUntilDue`, `OverdueDays`, `Score`, reasons | `REC_HISTORY_DAYS` (90) |
| `BasketRules` | Rule between generic groups bought together: `Support`, `Confidence`, `Lift` | Latest run |
| `BasketRuleItems` | Generic group on a rule's `antecedent` or `consequent` side, with its name | Latest run |
| `SimilarPharmacies` | One of a pharmacy's 30 most alike pharmacies by what they buy: `Rank`, `SimilarMainAccount_ID`, `Similarity` | Latest run |
| `UserFeedback` | Website event: `EventType` (`impression`, `click`, `add_to_cart`, `like`, `dislike`, `clear`), pharmacy, product, page, rank, score, reasons | All events |

Every table but `UserFeedback` has a `RunID` that points to `ModelRuns`. Read only runs with `Status = 'complete'`, for example the latest suggestions:

```sql
SELECT s.* FROM rec.PharmacySuggestions s
WHERE s.RunID = (SELECT MAX(RunID) FROM rec.ModelRuns WHERE Status = 'complete')
```

- **The outputs** are written after each build of the model (not when a saved model is loaded), in a background thread: the website serves the new model meanwhile. Writing every pharmacy's lists takes about 20 minutes. If it fails, the API logs a `WARNING` and the run is marked `failed`.
- **The feedback** is still saved in `Data/feedback.sqlite` first; a background thread sends new events every `FEEDBACK_SYNC_SECONDS` (5). While the database can't be reached they wait in the file and are sent later, each exactly once (`SourceID` and `LocalEventID` are unique).
- The database user needs `CREATE SCHEMA` (or an existing schema), `CREATE TABLE` and write access to that schema.
- `./myenv/bin/python src/db_store.py` prints the latest runs and row counts; `--export` writes the saved model's outputs now, without a rebuild; `--sync-feedback` sends the events not sent yet.

### Database access

1. Fill in the `DB_*` settings in `.env` (see `.env.example`). Never commit `.env`: it holds the database password. Environment variables of the same name win over `.env`.
2. Open the SSH tunnel to the database and keep it open while the model is built, for example:

   ```bash
   ssh <ssh-user>@<ssh-server> -p <ssh-port> -L 127.0.0.1:6033:<db-host>:<db-port>
   ```

3. Check the access: this reads every table and prints the row counts.

   ```bash
   ./myenv/bin/python src/database.py
   ```

If the database can't be reached while the API builds the model, `/rec-api/health` reports the error and the API tries again every `DB_RETRY_SECONDS` (5 minutes).

### What is read

| Table (CSV file) | Source | Contents |
| --- | --- | --- |
| sales (`SalesResult.csv`) | `WM.SalesOrders`, `WM.SalesOrderDetails`, `Product.BarcodeMain` | Paid purchase lines since `DATA_START_DATE`: undeleted, non-draft orders of customers of type `CUSTOMER_COMPANY_TYPE`, undeleted lines with a positive quantity, without free gift lines (`IsSysOffer = 1`), because the pharmacy did not choose them. Columns `SalesOrders_ID`, `MainAccount_ID`, `ProductMain_ID`, `Qty`, `CreateDate`. Read in chunks of `SALES_CHUNK_ROWS`. |
| customers (`Customers.csv`) | `Accounts.MainAccount` | Location of every customer of type `CUSTOMER_COMPANY_TYPE` |
| products (`Products.csv`) | `Product.ProductMain` | `name`, `generic_code`, `generic_name`, `generic_id`, `category` (`Product.RemedyCategory`), `producer`, `price_toman`, `consumer_price_toman` (newest priced barcode), `is_active`, `is_deleted` |
| stock (`Stock.csv`) | `WM.Stock` | `available` (on hand minus reserved) per warehouse and product |
| pharmacies (`Pharmacies.csv`) | `Accounts.MainAccount` | `name`, `address`, `phone`, `mobile`, `town`, `province`, `warehouse_id`, `warehouse_title` |
| orders (`Orders.csv`) | `WM.SalesOrders`, `WM.SalesOrders_StateInfo` | `SalesOrders_ID`, `MainAccount_ID`, `CreateDate`, `WareHouse_ID`, `status`, `net_amount_toman` |

Prices are converted from Rial (database) to Toman (website). A pharmacy's `warehouse_id` is the warehouse it ordered from most often in the `SERVING_WAREHOUSE_DAYS` before its latest order; its stock is that warehouse's stock. Pharmacies with missing, `(0, 0)` or out-of-range coordinates are kept for recommendations but excluded from the neighbor search. For the evaluation, sales must span more than one timestamp so they can be split by time.

Each product is mapped to its generic group, for example `GEN-571` (furosemide 40 mg tablets, shared by all its brands) or `P-38896` (a group of its own), from its `GenericCode`, the catch-all rules (`CATCH_ALL_*` in `src/config.py`) and the hand-checked [`generic_overrides.csv`](generic_overrides.csv). See [Recommendation Logic](#recommendation-logic), point 4.

### Rebuild the model automatically

[`scripts/refresh_data.sh`](scripts/refresh_data.sh) keeps the website current without manual work. It opens the SSH tunnel when needed; with `DATA_SOURCE=csv` it writes the CSV files from the database (and the review list); then it asks for a rebuild and restarts the API, which reads the data again, saves it in the local store and rebuilds and saves the model (the website shows a loading message meanwhile), waits until the model is ready (`REFRESH_HEALTH_URL`, at most `REFRESH_WAIT_MINUTES`), checks that it was rebuilt (not the saved one kept because the database was down) and closes the tunnel it opened.

1. Set up key-based SSH login to the tunnel server for the user that runs cron (`ssh-copy-id -p <ssh-port> <ssh-user>@<ssh-server>`), because cron can't type a password.
2. In `.env`, set `DB_SSH_TUNNEL` (the ssh arguments of the tunnel, see `.env.example`) and, if the API does not run with Docker Compose, `REFRESH_RESTART_COMMAND=scripts/start_api.sh` ([`scripts/start_api.sh`](scripts/start_api.sh) stops the running API and starts it again in the background, logging to `api.log`) and `REFRESH_HEALTH_URL=http://127.0.0.1:8000/rec-api/health`. With `DATA_SOURCE=csv` the machine needs Python with `requirements.txt` installed to write the files (`REFRESH_PYTHON`, default `myenv`).
3. Run it once by hand to check it: `scripts/refresh_data.sh`
4. Schedule it, for example every night at 03:30 (`crontab -e`):

   ```cron
   30 3 * * * cd /path/to/PharmaceuticalRecomendationSystem && scripts/refresh_data.sh >> refresh.log 2>&1
   ```

To start the API and the website automatically when the machine boots (without Docker), add these lines to the same crontab. [`scripts/start_api.sh`](scripts/start_api.sh) and [`scripts/start_web.sh`](scripts/start_web.sh) stop any running copy and start it again in the background (logs: `api.log`, `web.log`); the website script uses the Node.js installed with nvm, because cron's `PATH` does not include it. Run either script by hand to restart that service. At boot the API loads the saved model, so the tunnel is not needed then.

   ```cron
   @reboot cd /path/to/PharmaceuticalRecomendationSystem && scripts/start_api.sh >> startup.log 2>&1
   @reboot cd /path/to/PharmaceuticalRecomendationSystem && scripts/start_web.sh >> startup.log 2>&1
   ```

A run that starts while another is still busy exits at once. If the tunnel can't be opened, the run stops with an error before restarting the API, so the running model stays in service.

After changing the grouping rules (`CATCH_ALL_*` in `src/config.py`) or `generic_overrides.csv`, restart the API (or run `scripts/refresh_data.sh`): the groups are computed each time the data is read.

### Check the generic groups

The database's generic codes contain data-entry errors: a product filed under another drug's code (buspirone 10 mg under tadalafil 20 mg), another dose or release type (extended-release metformin under plain metformin), or placeholder codes holding unrelated products (code `1`, code `2000`). Such a product would be suggested as a substitute for the wrong drug.

1. List the suspicious products for a pharmacist:

   ```bash
   ./myenv/bin/python src/database.py --review
   ```

   `Data/generic_review.csv` has one row per product whose Persian name disagrees with the rest of its group on the dosage form, release type, strength or active ingredient, most-sold first. Only products with sales can be recommended, so only sold products are compared, and only in groups with at least two of them; `group_example` is the group's most-sold other product. The names are free text, so many rows are spelling or unit variants that need no change (for example `1000 واحد` against `1000 ميكروگرم` of vitamin B12).

2. Write each real error into [`generic_overrides.csv`](generic_overrides.csv): `new_group` is the correct group (`GEN-<code>`, usually where the same product already is under another ID) or `own` when the product has no substitute; `checked_by` records who confirmed it. Products in this file are left out of the next review.

3. Restart the API (see above): the file is applied every time the data is read.

## Usage

### Run the web API

```bash
./myenv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

The model is built in the background (about 11-13 minutes and a peak of about 3.4 GB of RAM on the full data). Meanwhile `http://localhost:8000/rec-api/health` reports `loading`, and it reports `ready` once the API can answer. Interactive documentation is at `http://localhost:8000/rec-api/docs`. See [Web API](#web-api). On the server, `scripts/start_api.sh` (re)starts it detached.

### Run the evaluation

```bash
./myenv/bin/python src/evaluation.py --max-cases 2000
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--max-cases N` | all cases | Seeded sample size **per task** (and of pharmacies for the reorder list); limits evaluation cases, not training data |
| `--top-n K` | `10` | Number of suggestions requested and the K of the metrics |
| `--window D` | `30` | Days after the cutoff in which a reorder product must be bought to count |

It trains the engine on the invoices before the cutoff (`TEMPORAL_SPLIT_RATIO` of the date range, about 11 minutes) and prints the tables described in [Evaluation Method](#evaluation-method). Judge every change to the engine by the "model minus" rows: `*_better` is true only when the whole 95% interval of the paired difference is above 0.

## Configuration

All settings live in [`src/config.py`](src/config.py). The main ones:

| Setting | Default | Purpose |
| --- | --- | --- |
| `DATA_SOURCE`, `CSV_DIR` | `database`, `Data/` | Where the data is read: the database or the CSV files (`.env` overrides it) |
| `DATA_START_DATE` | `2025-01-01` | First invoice date read from the database |
| `CUSTOMER_COMPANY_TYPE` | `5` | Customer type read (5 = regular private customers) |
| `SALES_CHUNK_ROWS`, `DB_RETRY_SECONDS` | `500000`, `300` | Sales lines fetched per chunk; wait before the API retries an unreachable database |
| `CATCH_ALL_GENERIC_CODES`, `CATCH_ALL_GENERIC_NAME`, `CATCH_ALL_MIN_SHARE` | | Generic codes that are broad categories (for the product pages and the rules page) |
| `SERVING_WAREHOUSE_DAYS`, `RIAL_PER_TOMAN` | `90`, `10` | Serving warehouse window; currency conversion |
| `NEIGHBOR_RADIUS_KM` | `1` | Radius for "nearby pharmacies" |
| `PROFILE_WINDOW_DAYS`, `PROFILE_PERSONAS`, `PROFILE_SIMILAR` | `365`, `16`, `30` | Pharmacy profiles |
| `RANK_HORIZON_DAYS`, `RANK_LOOKBACK_DAYS` | `30`, `365` | The model predicts purchases within the horizon; the pharmacy's products of the lookback are candidates |
| `RANK_POPULAR_CANDIDATES`, `RANK_SIMILAR_CANDIDATES`, `RANK_PERSONA_CANDIDATES` | `100`, `50`, `30` | Further candidates per pharmacy |
| `RANK_TRAINING_SNAPSHOTS`, `RANK_NEGATIVE_SAMPLE` | `3`, `0.2` | Training snapshots (30 days apart) and the share of non-purchases kept |
| `BASKET_*` | | Basket pairs, multi-item rules and candidates |
| `REMINDER_MIN_PURCHASES` | `4` | Purchase days in a year that make a product cyclic for a pharmacy: then it is only on the reorder list, never a homepage suggestion |
| `REMINDER_MIN_DUE_RATIO`, `REMINDER_MIN_PROBABILITY`, `REMINDER_LIMIT` | `0.7`, `0.4`, `5` | Due reminders (also shown on the homepage and with the basket) |
| `UPCOMING_DAYS`, `UPCOMING_MIN_PROBABILITY`, `UPCOMING_LIMIT` | `14`, `0.2`, `30` | Further products of the reorder list: due within 14 days or overdue by less than one cycle |
| `REORDER_PAGE_REMINDERS`, `SUGGESTION_DIVERSITY_DECAY` | `18`, `0.9` | Reminders on the reorder list; category diversity of the suggestions |
| `REASON_MIN_CONTRIBUTION`, `REASON_LIMIT` | `0.1`, `3` | Which feature groups are named as reasons |
| `FEEDBACK_DB`, `FEEDBACK_DISLIKE_DAYS` | `Data/feedback.sqlite`, `90` | Feedback log; how long a dislike hides a product |
| `FEEDBACK_IN_MODEL`, `FEEDBACK_WINDOW_DAYS` | `False`, `180` | Use the feedback as model features (turn on once enough events are collected) |
| `TEMPORAL_SPLIT_RATIO` | `0.8` | Fraction of the date range used for training in the evaluation |
| `TREND_*` | | Nearby trends page |

## Using the Code as a Library

Run this example from the project root after installing dependencies, with the database reachable (see [Database access](#database-access)):

```python
import sys

sys.path.insert(0, "src")
from data_preparation import load_and_merge
from data_source import load_data
from engine import ProductEngine
from geospatial import build_neighbor_dict, build_pharmacy_locations

source = load_data()   # every table, from the configured DATA_SOURCE
customers, _, _, sales = load_and_merge(source.customers, source.sales)
engine = ProductEngine(sales, build_neighbor_dict(build_pharmacy_locations(customers)))

reorders = engine.reminders(140300946) + engine.upcoming(140300946)
home = engine.homepage(140300946, top_n=10, without_cycle=True)
basket = engine.cross_sell(140300946, [31376, 32230], top_n=10)
```

`ProductEngine(sales, neighbor_dict, allowed=None)` trains on all the sales rows; `allowed` limits the products that may be recommended (the website passes the active ones). Every method takes `available` (a function product ID → bool, for stock), `exclude` (product IDs) and `as_of` (default today, for the days since a purchase).

Each method returns a list of dictionaries: `product_id`, `score` (the model's probability), `recommendation_type` (`regular`, `reorder` or `upcoming`) and `reasons`, a list of `{"code", "share", "values"}` with the figures behind each reason. Reorder rows add `last_purchase_date`, `due_date`, `interval_days`, `overdue_days`, `days_until_due` and `purchases`. `src/service.py` turns them into the website's JSON with Persian reason sentences.

## Web API

[`api.py`](api.py) serves the engine over HTTP for the website. It loads the saved model, or reads the data (from the configured `DATA_SOURCE`) and builds the model, in a background thread, when the server starts, and keeps both in memory. [`src/service.py`](src/service.py) converts engine output into JSON and adds the website data read with it: product names, prices and producers, stock per warehouse, pharmacy profiles and order headers. All routes are under `/rec-api`, because the Base44 development proxy already uses `/api`.

| Method and path | Returns | Used by |
| --- | --- | --- |
| `GET /rec-api/health` | `{"status": "loading" \| "ready" \| "error", "error"}` | Status banner, Docker health check |
| `GET /rec-api/meta` | Data range and counts | Profile, data notice |
| `GET /rec-api/pharmacies?query=&limit=` | Pharmacies with sales, most active first; `query` matches the name or the code | Pharmacy picker |
| `GET /rec-api/pharmacies/{id}` | Name, address, phone, town, serving warehouse, location, neighbor and order counts | Profile, sidebar, header |
| `GET /rec-api/pharmacies/{id}/suggestions?top_n=12` | Homepage: the due reminders, then up to `top_n` suggestions without the pharmacy's cyclic products, re-ranked so one category does not fill the list (each further item of a category listed counts `SUGGESTION_DIVERSITY_DECAY` times less) | Dashboard, suggestions |
| `POST /rec-api/pharmacies/{id}/cross-sell` | Body `{"products": [31376, ...], "top_n": 12}`; the due reminders not in the basket, then basket suggestions, each with a page `section` | New order |
| `GET /rec-api/pharmacies/{id}/reorders` | One list: the due reminders and the other cyclic products due within 14 days or recently overdue, the longest overdue first | Reorder page, dashboard |
| `POST /rec-api/pharmacies/{id}/events` | Body `{"events": [{"type", "productId", "page", "recommendationType", "rank", "score", "reasons"}]}`; `type` is `impression`, `click`, `add_to_cart`, `like`, `dislike` or `clear`. Stored in the local feedback log (and sent to `UserFeedback` with `DB_STORE_SCHEMA`) | All suggestion cards |
| `GET /rec-api/pharmacies/{id}/votes` | The pharmacy's current votes, `{"items": {product ID: "like" \| "dislike"}}` | |
| `GET /rec-api/pharmacies/{id}/history?limit=&offset=` | Orders, newest first, with status, paid total and paid lines | Purchase history, dashboard |
| `GET /rec-api/pharmacies/{id}/nearby-trends?top_n=&scope=` | What the neighbors that bought anything in the last `TREND_WINDOW_DAYS` (`activeNeighborCount`) bought, per generic and category: `orderPercent`, the share of their order days that included it (the ranking; `barPercent` scales it to the top item), and `buyers` / `percent`, how many of them bought it; `growthPercent` / `isNew`, its change against the `TREND_WINDOW_DAYS` before (same neighbors); `yourOrderPercent`, the pharmacy's own share of its orders, and `belowArea` when that is under half the area's. `scope=bought` / `not_bought` keeps the generics the pharmacy ever bought / never bought (`counts` gives the size of each); `rising` lists up to `TREND_RISING_ITEMS` generics that are new in the area or grew by at least `TREND_RISING_MIN_GROWTH`%, bought by at least `TREND_RISING_MIN_SHARE` of the active neighbors; `hidden` below `TREND_MIN_NEIGHBORS` active neighbors | Nearby trends, dashboard |
| `GET /rec-api/products?query=&limit=&offset=&pharmacy_id=&category=` | Active products, most purchased first; `category` keeps one category | Products, new-order search |
| `GET /rec-api/categories` | Categories of the active products with their `productCount`, largest first, `سایر` last | Category filters |
| `GET /rec-api/products/{id}?pharmacy_id=` | One product and the other products of its generic group | |
| `GET /rec-api/rules?limit=&min_lift=` | Strongest association rules, with generic names | |

`pharmacy_id`, where accepted, makes `stock` the stock of that pharmacy's serving warehouse. Unknown pharmacies or products return `404`, and invalid parameters return `422`. While the model is loading or has failed, the data routes return `503`; the website then retries every few seconds.

Each recommendation item contains `type` (`reorder` or `regular`), `productId`, `product` (`name`, `generic`, `category`, `producer`, `price` and `consumerPrice` in Toman, `stock` and `inStock` for the pharmacy), `score`, `level` (card badge), `reasons` (reason codes, most important first), `reasonTexts` (the Persian sentences), `reasonDetails` (`code`, `text` and `percent`, its share of the score), `vote` (the pharmacy's `like` / `dislike`, or null) and, for the basket, `section`. Reorder items add `lastPurchaseDate`, `dueDate`, `intervalDays`, `overdueDays`, `daysUntilDue` and `purchaseCount`. A product the pharmacy disliked is left out of every list for `FEEDBACK_DISLIKE_DAYS`. A neighbor reason is shown only with at least `TREND_MIN_NEIGHBORS` active neighbors, so it never reveals one competitor's purchases. Every product has a `category`: its therapeutic category, else the broad category of its generic name, else `سایر`.

Things to know:

- **Only products in stock are recommended.** A product counts as in stock when the pharmacy's serving warehouse has sellable stock of it; a pharmacy without a known warehouse uses the stock of all warehouses. Inactive and deleted products are never recommended; products without a price are, and are shown without one.
- **No authentication.** Any caller can read any pharmacy's data by changing the ID. Keep the API on an internal network, and add login and a pharmacy check before exposing it (see [Limitations](#limitations)).
- Purchase history, stock and prices are those read at the last rebuild (from the database or the CSV files); restart the API to show newer ones (`scripts/refresh_data.sh` does this every night).
- The API writes to `Data/`: the feedback log, the local store and the saved model. The sales tables are only read, by `src/database.py`; with `DB_STORE_SCHEMA` set, the API also writes its outputs and the feedback in that schema only (see [The model's outputs in the database](#the-models-outputs-in-the-database)).
- Run a single worker (`--workers 1`): each worker would build its own copy of the model.
- To call the API from another origin, list it in `API_CORS_ORIGINS` (comma-separated). The website normally needs no CORS because it calls `/rec-api` on its own origin through a proxy.

## Recommendation Logic

1. **Cleaning.** Duplicate rows, invalid identifiers or dates, and invalid or nonpositive quantities are removed. The model represents positive purchases; it does not offset returns.
2. **Candidates.** For each pharmacy: the products it bought in the last `RANK_LOOKBACK_DAYS`, the `RANK_POPULAR_CANDIDATES` products bought by the most pharmacies, and products it did not buy that its similar pharmacies buy (`RANK_SIMILAR_CANDIDATES`) or that fit its personas (`RANK_PERSONA_CANDIDATES`).
3. **Features, in reason groups.** Its buying cycle (days since the last purchase, median gap, regularity, how due it is); its purchase frequency; the share of its 30 most similar pharmacies that bought the product recently; how well the product fits its personas; the share of its active neighbors within 1 km that bought it; popularity, trend and age of the product; the product's seasonal lift (its sales in the same 30 days a year earlier against that year's average); and the pharmacy's activity (context, never a reason). Later, optionally, the feedback features.
4. **Purchase model.** A gradient-boosted classifier learns, from `RANK_TRAINING_SNAPSHOTS` past snapshots (features up to a date, label: bought in the next 30 days), the probability of a purchase. It never sees the future of a snapshot, and its probabilities are corrected for the sampled non-purchases.
5. **Lists.** A product the pharmacy bought on at least `REMINDER_MIN_PURCHASES` days of the last year is *cyclic* and appears only on the reorder list: as a due reminder when at least `REMINDER_MIN_DUE_RATIO` of its usual gap has passed and the probability is at least `REMINDER_MIN_PROBABILITY`, or as coming up when it is due within `UPCOMING_DAYS` or overdue by less than one gap and the probability is at least `UPCOMING_MIN_PROBABILITY`. The homepage suggestions are the other candidates, most probable first. Pharmacies with little history are filled with popular products scored by the model.
6. **Basket.** Candidates are the products most bought with the basket (summed smoothed confidence of each basket product's pairs), those of the multi-item FP-Growth rules ("a and b, then c") the basket matches, and the pharmacy's own recent products. A second classifier, trained on past invoices with half of their products hidden, ranks them from the pair and rule signals together with the pharmacy features of point 3, so the same basket gets different suggestions in different pharmacies.
7. **Reasons.** For each shown product, each reason group is set to "no signal" in turn (the pharmacy's history as never bought, shares as 0, popularity and season at their median) and the drop in the predicted log-odds is its contribution. The groups adding at least `REASON_MIN_CONTRIBUTION` are the reasons, largest first, at most `REASON_LIMIT`, with their share of the total. A product never bought has no cycle or frequency reason, and one bought on fewer than `REMINDER_MIN_PURCHASES` days has no cycle reason (it counts as frequency).
8. **Feedback.** A dislike hides the product from the pharmacy for `FEEDBACK_DISLIKE_DAYS`. With `FEEDBACK_IN_MODEL`, the pharmacy's own vote and impressions and each product's share of likes and of clicks per impression become model features, with the "feedback" reason.

## Evaluation Method

`src/evaluation.py` trains the engine on the invoices before the cutoff and measures `Precision@K`, `Recall@K`, `HitRate@K` and `NDCG@K` at the product level on the later ones (precision always divides by K). Every metric has a 95% interval, and the model is compared case by case with simple lists built from the same training data:

- **Suggestions:** each sampled pharmacy's first later invoice against its homepage suggestions (as on the website: no cyclic products, none of its reorder list), against the most popular products and the most popular products without the pharmacy's cyclic ones.
- **Basket:** about half of a later invoice of 2+ products is the basket and the rest are the targets, against the most popular products not in the basket.
- **Reorders:** the share of the reorder list's products bought within `--window` days of the cutoff, and `system`, the share of suggestion cases where the reorder list or the suggestions held a product of the invoice.

The cutoff moves with the data (it is a share of the date range), so compare results only on the same data. On the data up to 2026-10-31 (2000 cases per task): the basket suggestions reached a hit rate of 0.34 against 0.20 for popular products; the suggestions 0.34, as the popular products without the pharmacy's cyclic ones (NDCG 0.061 against 0.054); 38% of due reminders and 26% of coming-up products were bought within 30 days; and the reorder list and suggestions together held a product of 39% of the invoices.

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
| [`constraints.txt`](constraints.txt) | Exact version of every installed package, dependencies included, so every image build gets the same set |
| [`.dockerignore`](.dockerignore) | Lets only `api.py`, `src/`, `requirements.txt` and `constraints.txt` into the API image |
| [`web-base44/Dockerfile`](web-base44/Dockerfile) | Two-stage build: Node builds `dist/`, nginx serves it |
| [`web-base44/nginx.conf`](web-base44/nginx.conf) | nginx site: client-side routes, `/rec-api/` proxy, caching, gzip |
| [`web-base44/.dockerignore`](web-base44/.dockerignore) | Keeps `node_modules/`, `dist/` and `.env*` files out of the image |

The server needs **about 4 GB of free RAM** for the API (the model's build peaks at about 3.4 GB; 8 GB or more in total), and the `api` container must reach the sales database (see [Database access from Docker](#database-access-from-docker)). `Data/` is mounted read-write: the API keeps the users' likes, dislikes and clicks there, in `Data/feedback.sqlite`, and the local store and saved model (a few hundred MB to a few GB of disk). The feedback log cannot be rebuilt from the sales database, so include it in the server's backups.

### Settings (`.env`)

Both machines read their settings from `.env` next to `docker-compose.yml`. `.env` is ignored by Git.

```bash
cp .env.example .env    # then edit the values
```

| Variable in `.env` | Example | Meaning |
| --- | --- | --- |
| `IMAGE_TAG` | `1.2.0` | Version of the images to build, push and run. Required. Use a new value for every build that changes the code |
| `WEB_PORT` | `80` | Host port the website is published on |
| `TZ` | `Asia/Tehran` | Time zone of the API container; the sales dates are local times |
| `PIP_INDEX_URL` | official PyPI | Python package index of the API image build; only for networks that block PyPI's file host |
| `DB_*` | | Database settings, read by the `api` container (see [Database access](#database-access)) |
| `DATA_SOURCE` | `database` | `database` or `csv` (see [Input Data](#input-data)) |
| `DB_STORE_SCHEMA` | empty | Save the model's outputs and the website's feedback in this schema of `DB_NAME` (see [The model's outputs in the database](#the-models-outputs-in-the-database)) |
| `DOCKER_DB_HOST` | `host.docker.internal` | The database host as seen from the `api` container |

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

The build downloads the `node:22-slim`, `nginx:stable-alpine` and `python:3.12-slim` base images from Docker Hub, the npm packages from the npm registry and the Python packages from PyPI (`pypi.org` **and** `files.pythonhosted.org`, where the package files are), so the build machine needs access to all of them. The server only pulls the finished images, so it doesn't need them. If a network blocks `files.pythonhosted.org`, set `PIP_INDEX_URL` in `.env` to a PyPI mirror (see `.env.example`); the pinned versions are the same, and the package files of the mirror named there were compared with the hashes PyPI publishes (all 44 identical).

To check the images locally before pushing, run `docker compose up -d` and open `http://localhost:<WEB_PORT>`. The pages fill in once the model is ready, about 15 minutes after start (reading the database, then training).

### 2. Start the services (server)

The server needs `docker-compose.yml`, `.env` (with the `DB_*` settings) and `generic_overrides.csv`. Cloning the repository is the simplest way to get them:

```bash
git clone https://git.samiansoft.com/mvp/pharmaceuticalrecomendationsystem.git
cd pharmaceuticalrecomendationsystem
cp .env.example .env         # set IMAGE_TAG to the pushed version, WEB_PORT and DB_*
mkdir -p Data                # the feedback log is kept here
docker compose up -d         # pulls the images and starts the API and the website
docker compose ps            # web becomes "healthy" in ~30 s, api in ~15 minutes
sudo systemctl enable docker # start Docker, and so the services, after a reboot
```

Open `http://<server-ip>` (or `http://<server-ip>:<WEB_PORT>`). If the server has a firewall, allow that port, for example `sudo ufw allow 80/tcp`. With `restart: unless-stopped`, the website restarts after a crash or a reboot, unless it was stopped with `docker compose stop` or `docker compose down`.

If the image can't be pulled (for example because the server isn't logged in to the registry), Compose builds it from `web-base44/` instead. That build needs Docker Hub and npm access.

### Database access from Docker

Ready-made server files: [`deploy/server.env`](deploy/server.env) (copy as `.env`, then fill in the `DB_*` values) and [`deploy/db-tunnel.service`](deploy/db-tunnel.service) (the permanent SSH tunnel as a systemd service; install steps inside).

With `DATA_SOURCE=database`, the `api` container reads the database when it starts. (With `DATA_SOURCE=csv` it only reads `Data/`; the `refresh` service writes the files, with host networking, so a tunnel on the host's `127.0.0.1` is enough.) It uses the `DB_*` settings of `.env` (mounted read-only), except the host: that is `DOCKER_DB_HOST`, by default `host.docker.internal`, the server itself.

- **Server reaches the database directly:** set `DOCKER_DB_HOST` and `DB_PORT` to the database.
- **Through the SSH tunnel on the server:** the tunnel must listen on an address the container reaches. `127.0.0.1` is only the server's own loopback and is not reachable from a container; bind the tunnel to the Docker bridge address instead, for example `-L 172.17.0.1:6033:<db-host>:<db-port>` (see `ip addr show docker0`), and keep it open (for example with a systemd service or `autossh`). Then set `DB_HOST=172.17.0.1` in `.env` too, so that `scripts/refresh_data.sh` sees the tunnel is open.

### Keep the data current on the server

Set `REFRESH_HEALTH_URL=http://127.0.0.1:<WEB_PORT>/rec-api/health` in `.env` and leave `REFRESH_RESTART_COMMAND` at its default, `docker compose restart api`; with `DATA_SOURCE=csv` also set `REFRESH_EXPORT_COMMAND=docker compose run --rm refresh` (the files are written with the API image, so the server needs no Python). Then schedule `scripts/refresh_data.sh` nightly with cron, as in [Rebuild the model automatically](#rebuild-the-model-automatically). Each run restarts the API, which reads the database again.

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
| The site shows "سرویس پیشنهاد در دسترس نیست" | The API failed to start or to build the model. Run `docker compose logs api`; the usual cause is that the container can't reach the database (see [Database access from Docker](#database-access-from-docker)); it retries every 5 minutes. |
| The site keeps showing the model-loading message | The model takes about 15 minutes to read the data and build and needs about 3.4 GB of free memory. If it never finishes, check `docker compose logs api` and the server's free memory. |

## Testing

```bash
./myenv/bin/python -m unittest discover -s tests -v
```

The tests use small, generated datasets and don't need the database, nor write to `Data/`. They cover the engine (profiles, basket signals, ranking, reminders, reasons), the feedback log, the evaluation helpers and time split, the database reader (with a stand-in connection), the CSV files and `DATA_SOURCE`, the local store and the saved model, the model's outputs and feedback in the database schema (with a stand-in connection), the generic name check, and the web service and API (`tests/test_service.py`; the HTTP tests are skipped when `fastapi` or `httpx` is not installed).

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

- The engine is measured on past data only; whether users act on the suggestions shows only in the feedback log, which needs some weeks of use.
- The homepage suggestions (without the pharmacy's cyclic products) are only as accurate as a list of popular products; their value is the personalization and the reasons.
- Products first sold after the model was built are recommended only after the nightly rebuild.
- The model uses positive purchases only; returns are not netted against earlier purchases.
- No substitute is offered when a product is out of stock, and brand variants of the same product are not merged.
- The web API has no authentication, and logins are not linked to pharmacies yet: the user picks a pharmacy in the website.

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `FileNotFoundError: Data/SalesResult.csv is missing` | `DATA_SOURCE` is `csv` but the files were not written yet: run `./myenv/bin/python src/database.py --save-csv`, or set `DATA_SOURCE=database`. |
| The site shows old data after a refresh | The database was not reachable, so the API kept the saved model (`/rec-api/meta`: `"model": "saved"`, see its log). Open the tunnel and run `scripts/refresh_data.sh` again. |
| The model should be rebuilt now | `./myenv/bin/python src/local_store.py --rebuild`, then restart the API (or run `scripts/refresh_data.sh`). |
| `RuntimeError: Set DB_... in .env` | Fill in the missing database settings in `.env`. |
| `DatabaseUnavailable: Can't connect to the database` | Check that the SSH tunnel is open and listening on `DB_HOST:DB_PORT` (`./myenv/bin/python src/database.py` tests it). The API retries every 5 minutes. |
| `ValueError: Each invoice must have one CreateDate ...` | An invoice has lines with different timestamps; fix the source data. |
| `ValueError: Temporal evaluation needs at least two distinct invoice dates.` | The sales read cover only one timestamp. |
| `./myenv/bin/pip: cannot execute` | The virtual environment was moved or copied. Use `./myenv/bin/python -m pip`, or recreate `myenv`. |
