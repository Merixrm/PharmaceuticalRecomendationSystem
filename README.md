# Pharmacy Recommendation System

A purchase recommendation engine for pharmacies that order from a pharmaceutical distributor. It learns from past sales invoices and pharmacy locations, works on **product IDs only** (so it fits any catalog), and gives each pharmacy:

- **Homepage suggestions:** products it is likely to want, apart from those it buys on a cycle of its own.
- **Reorder list:** its cyclic products that are due, overdue or due within two weeks.
- **Basket suggestions:** products to add to its current order.

Every suggestion carries its **reasons** (buying cycle, purchase frequency, similar pharmacies, buying persona, nearby pharmacies, popularity, season, basket) with their share of the score, as Persian sentences. Users can **like or dislike** a suggestion; a disliked product is hidden, and votes and clicks are kept for training later. **`web-base44/`** holds the website (see [Website](#website-web-base44)).

## Contents

[Components](#components) · [Project structure](#project-structure) · [Installation](#installation) · [Data](#data) · [Running](#running) · [Configuration](#configuration) · [Web API](#web-api) · [Recommendation logic](#recommendation-logic) · [Evaluation](#evaluation) · [Docker deployment](#docker-deployment) · [Testing](#testing) · [Website](#website-web-base44) · [Limitations](#limitations) · [Troubleshooting](#troubleshooting)

## Components

| Component | Technique | Module |
| --- | --- | --- |
| Pharmacy profiles | 16 buying personas (NMF of the TF-IDF-weighted pharmacy-product matrix) and the 30 most similar pharmacies (cosine) | `src/profiles.py` |
| Purchase model | Candidates per pharmacy, features in reason groups, gradient-boosted classifier of a purchase within 30 days, trained on past snapshots | `src/ranker.py` |
| Basket model | Product pairs bought together, multi-item FP-Growth rules, and a gradient-boosted classifier over them and the pharmacy features | `src/basket.py` |
| Engine | Trains both models, scores every candidate once, answers homepage, reorder and basket requests | `src/engine.py` |
| Reasons | A feature group's contribution: the drop in predicted log-odds when it is set to "no signal" | `src/ranker.py`, `src/engine.py` |
| Feedback | Local log of impressions, clicks, additions to the order and votes; dislikes hide products | `src/feedback.py` |
| Evaluation | Precision, Recall, HitRate and NDCG at K on a time hold-out, against popular-product baselines | `src/evaluation.py` |

## Project structure

```text
api.py                  Web API for the website (FastAPI, under /rec-api)
Dockerfile.api          Docker image of the API
docker-compose.yml      Builds, pushes and runs the API and the website
requirements.txt        Every Python package, pinned (dependencies included)
generic_overrides.csv   Hand-checked corrections of the database's generic groups
scripts/                Start the API and the website; rebuild the model nightly (cron)
src/
  config.py             Paths and all settings
  database.py           Reads the sales database (read-only)
  csv_store.py          Writes the tables as CSV files in Data/ and reads them back
  data_source.py        Picks the source (DATA_SOURCE: database or csv)
  local_store.py        Keeps the processed data and the trained model across restarts
  data_preparation.py   Cleaning and the temporal split
  products.py           Generic groups of the products, blocked products
  geospatial.py         Pharmacy locations and nearby pharmacies
  association_rules.py  FP-Growth rules between generic groups (rules page)
  site_data.py          Sales, neighbors, groups and rules for the website's pages
  profiles.py           Buying personas and similar pharmacies
  ranker.py             Candidates, features, purchase model and reasons
  basket.py             Basket pairs, rules and basket model
  engine.py             The engine served to the website
  service.py            JSON views of the engine and the website data
  feedback.py           Local log of the website's events and votes
  cart.py               Each pharmacy's cart, kept across reloads
  db_store.py           The model's outputs in a database schema (DB_STORE_SCHEMA)
  evaluation.py         Hold-out evaluation CLI
  name_check.py         Products whose name disagrees with their generic group
tests/                  Unit tests on small generated data
Data/                   Local store, saved model, feedback log, CSV files (private, not in Git)
web-base44/             Website (React + Vite), with its own Dockerfile
```

## Installation

Python 3.12. From the project root:

```bash
git clone https://git.samiansoft.com/mvp/pharmaceuticalrecomendationsystem.git
cd pharmaceuticalrecomendationsystem
python3 -m venv myenv
./myenv/bin/python -m pip install -r requirements.txt
```

On Windows use `py -3.12 -m venv myenv` and `.\myenv\Scripts\python.exe` in place of `./myenv/bin/python`. The commands below call the environment's Python directly, so activating it is optional. After changing a package, update the pinned dependencies at the end of `requirements.txt` from `pip freeze`.

## Data

### Database access

The data comes from the company's SQL Server database, read with read-only queries (`src/database.py`).

1. Put the `DB_*` settings (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) in `.env` (see [Settings](#settings-env)). Never commit `.env`; environment variables of the same name win over it.
2. Open the SSH tunnel and keep it open while the model is built:
   `ssh <ssh-user>@<ssh-server> -p <ssh-port> -L 127.0.0.1:6033:<db-host>:<db-port>`
3. Check: `./myenv/bin/python src/database.py` reads every table and prints the row counts.

If the database can't be reached while the API builds the model, `/rec-api/health` reports the error and the API retries every `DB_RETRY_SECONDS` (5 minutes).

### Data source

`DATA_SOURCE` (in `.env`, the environment or `src/config.py`) picks where the API reads when it builds the model. Both give the same tables; the generic groups are always computed from the product codes and the current `generic_overrides.csv`.

| `DATA_SOURCE` | Reads | To refresh |
| --- | --- | --- |
| `database` (default) | the database, into memory (about 3 minutes, ~1 GB RAM) | restart the API |
| `csv` | the CSV files in `Data/`, written beforehand with `./myenv/bin/python src/database.py --save-csv` | write the files, restart the API |

### What is read

| Table (CSV file) | Source | Contents |
| --- | --- | --- |
| sales (`SalesResult.csv`, no header) | `WM.SalesOrders`, `WM.SalesOrderDetails`, `Product.BarcodeMain` | Paid lines since `DATA_START_DATE` of customers of type `CUSTOMER_COMPANY_TYPE`: undeleted, non-draft orders, positive quantities, no free gift lines (`IsSysOffer`). `SalesOrders_ID`, `MainAccount_ID`, `ProductMain_ID`, `Qty`, `CreateDate` |
| customers (`Customers.csv`) | `Accounts.MainAccount` | Location of each customer |
| products (`Products.csv`) | `Product.ProductMain` | Name, generic code and name, category, producer, prices in Toman (newest priced barcode), active / deleted |
| stock (`Stock.csv`) | `WM.Stock` | Sellable stock (on hand minus reserved) per warehouse and product |
| pharmacies (`Pharmacies.csv`) | `Accounts.MainAccount` | Name, address, phones, town, province, serving warehouse |
| orders (`Orders.csv`) | `WM.SalesOrders`, `WM.SalesOrders_StateInfo` | Order headers with status and net amount in Toman |

`Customers.csv` and `SalesResult.csv` are required; without the others the website shows less. A pharmacy's serving warehouse is the one it ordered from most in the `SERVING_WAREHOUSE_DAYS` before its latest order, and its stock is that warehouse's. Pharmacies with missing or invalid coordinates get recommendations but no neighbors.

Each product belongs to a generic group: `GEN-<GenericCode>` (shared by all its brands) or `P-<id>` (a group of its own: no code, placeholder code `0`, or a catch-all category code, `CATCH_ALL_*` in `src/config.py`), with the hand-checked `generic_overrides.csv` winning.

### Check the generic groups

The database's generic codes contain data-entry errors (a product under another drug's code, another strength or release type, placeholder codes). Such a product would be suggested as a substitute for the wrong drug.

1. `./myenv/bin/python src/database.py --review` writes `Data/generic_review.csv`: the sold products whose Persian name disagrees with their group on dosage form, release type, strength or ingredient, most-sold first. Many rows are only spelling variants.
2. Write each real error into `generic_overrides.csv`: `new_group` is the correct `GEN-<code>` or `own`; `checked_by` records who checked it. Listed products are left out of the next review.
3. Restart the API; the file is applied every time the data is read.

### Local store

The data and the model live in memory; `src/local_store.py` also keeps them on disk:

| File | Contents |
| --- | --- |
| `Data/local_store.sqlite` | The latest processed tables, and `store_info`: when and from where they were read, when the model was saved and the fingerprint of the code that made it |
| `Data/model.pkl` | The trained model |
| `Data/feedback.sqlite` | The website's events and votes, and the pharmacies' carts. It cannot be rebuilt: back it up |

When the API starts:

1. **Saved model, no rebuild asked:** loaded in seconds without the database (every ordinary restart).
2. **First start, rebuild request or code change:** reads fresh data, saves it in the local store, trains (about 15 minutes) and saves the model. A rebuild is asked with `Data/.rebuild` (`./myenv/bin/python src/local_store.py --rebuild`, or `scripts/refresh_data.sh`). The model is tied to a fingerprint of `src/` (all but `db_store.py`, `evaluation.py` and `name_check.py`), so new code never loads an old model.
3. **Database unreachable during a rebuild:** keeps serving the saved model and retries at the next start; without one it trains on the local store; with neither it retries every 5 minutes.

`/rec-api/meta` reports `model` (`saved` or `built`), `modelSavedAt` and `dataSource` (`database`, `csv` or `local`). `./myenv/bin/python src/local_store.py` prints what is saved.

### The model's outputs in the database

With `DB_STORE_SCHEMA` set (for example `Recommend`), `src/db_store.py` writes the model's outputs in that schema of `DB_NAME`, creating the schema and tables when missing. Unset, nothing is written; the sales tables are only read either way. The database user needs `CREATE SCHEMA` (or an existing schema), `CREATE TABLE` and write access to it.

| Table | One row per | Kept |
| --- | --- | --- |
| `ModelRuns` | Model build: date, `Status` (`writing`, `complete`, `failed`), data range, counts, version | All runs |
| `CustomerSuggestions` | Homepage suggestion: position, type, rank, product, generic, score, reason codes and text | `REC_HISTORY_DAYS` (90) |
| `ReorderReminders` | Reorder list item: purchases, interval, last purchase, due date, days until due / overdue, score, reasons | `REC_HISTORY_DAYS` (90) |
| `BasketRules` | Rule between generic groups: support, confidence, lift | Latest run |
| `BasketRuleItems` | Generic group on a rule's `antecedent` or `consequent` side, with its name | Latest run |
| `SimilarCustomers` | One of a pharmacy's 30 most alike pharmacies: rank, pharmacy, similarity | Latest run |

The other tables point to `ModelRuns` by `RunID`; read only complete runs:

```sql
SELECT s.* FROM Recommend.CustomerSuggestions s
WHERE s.RunID = (SELECT MAX(RunID) FROM Recommend.ModelRuns WHERE Status = 'complete')
```

A run is written in a background thread after each build (not when a saved model is loaded) while the website already serves the model; a failure is logged as a `WARNING` and marks the run `failed`. The website's feedback stays in `Data/feedback.sqlite` only. `./myenv/bin/python src/db_store.py` prints the latest runs and row counts; `--export` writes the saved model's outputs now.

## Running

### API

```bash
./myenv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

The model is loaded or built in the background (a build takes about 11–15 minutes and peaks at about 3.4 GB of RAM). Meanwhile `/rec-api/health` reports `loading`, then `ready`. Interactive docs: `http://localhost:8000/rec-api/docs`. `scripts/start_api.sh` (re)starts it detached, logging to `api.log`.

### Nightly rebuild

`scripts/refresh_data.sh` keeps the website current: it opens the SSH tunnel if needed, writes the CSV files (only with `DATA_SOURCE=csv`), asks for a rebuild and restarts the API, waits until the model is ready, checks that it was really rebuilt and closes the tunnel. A run that starts while another is busy exits at once; if the tunnel can't be opened, the running model stays in service.

1. Set up key-based SSH login for the cron user (`ssh-copy-id -p <ssh-port> <ssh-user>@<ssh-server>`).
2. In `.env`, set `DB_SSH_TUNNEL` (the ssh arguments, e.g. `-p <ssh-port> -L 127.0.0.1:6033:<db-host>:<db-port> <ssh-user>@<ssh-server>`). Without Docker also set `REFRESH_RESTART_COMMAND=scripts/start_api.sh` and `REFRESH_HEALTH_URL=http://127.0.0.1:8000/rec-api/health`.
3. Run it once by hand, then schedule it:

```cron
30 3 * * * cd /path/to/project && scripts/refresh_data.sh >> refresh.log 2>&1
@reboot cd /path/to/project && scripts/start_api.sh >> startup.log 2>&1
@reboot cd /path/to/project && scripts/start_web.sh >> startup.log 2>&1
```

The `@reboot` lines start the API (which loads the saved model, no tunnel needed) and the website without Docker; `start_web.sh` uses the Node.js installed with nvm.

### Library use

```python
import sys
sys.path.insert(0, "src")
from data_preparation import load_and_merge
from data_source import load_data
from engine import ProductEngine
from geospatial import build_neighbor_dict, build_pharmacy_locations

source = load_data()
customers, sales = load_and_merge(source.customers, source.sales)
engine = ProductEngine(sales, build_neighbor_dict(build_pharmacy_locations(customers)))

reorders = engine.reminders(140300946) + engine.upcoming(140300946)
home = engine.homepage(140300946, top_n=10, without_cycle=True)
basket = engine.cross_sell(140300946, [31376, 32230], top_n=10)
```

`allowed` (a constructor argument) limits the recommendable products. Every method takes `available` (product ID → bool), `exclude` and `as_of` (default today). Rows are dicts with `product_id`, `score`, `recommendation_type` and `reasons` (`code`, `share`, `values`); reorder rows add the cycle (`last_purchase_date`, `due_date`, `interval_days`, `overdue_days`, `days_until_due`, `purchases`).

## Configuration

All settings are in `src/config.py`; the main ones:

| Setting | Default | Purpose |
| --- | --- | --- |
| `DATA_SOURCE` | `database` | Data source (`.env` overrides it) |
| `DATA_START_DATE`, `CUSTOMER_COMPANY_TYPE` | `2025-01-01`, `5` | First invoice date and customer type read |
| `SALES_CHUNK_ROWS`, `DB_RETRY_SECONDS` | `500000`, `300` | Sales rows per fetch; wait before retrying the database |
| `CATCH_ALL_*` | | Generic codes that are broad categories |
| `SERVING_WAREHOUSE_DAYS`, `RIAL_PER_TOMAN` | `90`, `10` | Serving warehouse window; currency |
| `NEIGHBOR_RADIUS_KM` | `1` | Radius of "nearby pharmacies" |
| `PROFILE_WINDOW_DAYS`, `PROFILE_PERSONAS`, `PROFILE_SIMILAR` | `365`, `16`, `30` | Pharmacy profiles |
| `RANK_HORIZON_DAYS`, `RANK_LOOKBACK_DAYS` | `30`, `365` | Prediction horizon; own products that are candidates |
| `RANK_*_CANDIDATES` | `100`, `50`, `30` | Popular, similar-pharmacy and persona candidates |
| `RANK_TRAINING_SNAPSHOTS`, `RANK_NEGATIVE_SAMPLE` | `3`, `0.2` | Training snapshots; share of non-purchases kept |
| `BASKET_*` | | Basket pairs, rules and candidates |
| `REMINDER_MIN_PURCHASES` | `4` | Purchase days in a year that make a product cyclic (reorder list only) |
| `REMINDER_MIN_DUE_RATIO`, `REMINDER_MIN_PROBABILITY`, `REMINDER_LIMIT` | `0.7`, `0.4`, `5` | Due reminders |
| `UPCOMING_DAYS`, `UPCOMING_MIN_PROBABILITY`, `UPCOMING_LIMIT` | `14`, `0.2`, `30` | Coming-up products of the reorder list |
| `REORDER_PAGE_REMINDERS`, `SUGGESTION_DIVERSITY_DECAY` | `18`, `0.9` | Reminders on the reorder page; category diversity |
| `REASON_MIN_CONTRIBUTION`, `REASON_LIMIT` | `0.1`, `3` | Which feature groups are named as reasons |
| `FEEDBACK_DISLIKE_DAYS` | `90` | How long a dislike hides a product |
| `FEEDBACK_IN_MODEL`, `FEEDBACK_WINDOW_DAYS` | `False`, `180` | Feedback as model features (once enough is collected) |
| `REC_HISTORY_DAYS` | `90` | Days of suggestions kept in the database schema |
| `TEMPORAL_SPLIT_RATIO` | `0.8` | Training share of the date range in the evaluation |
| `TREND_*` | | Nearby trends page |

## Web API

`api.py` serves the engine under `/rec-api` (the Base44 dev proxy uses `/api`). While the model is loading or has failed, data routes return `503` and the website retries; unknown pharmacies or products return `404`. `pharmacy_id`, where accepted, gives the stock of that pharmacy's serving warehouse.

| Route | Returns |
| --- | --- |
| `GET /health` | `status`: `loading`, `ready` or `error` |
| `GET /meta` | Data range, counts, model state and source |
| `GET /pharmacies?query=&limit=` | Pharmacies with sales, most active first, by name or code |
| `GET /pharmacies/{id}` | Profile, warehouse, location, neighbor and order counts |
| `GET /pharmacies/{id}/suggestions?top_n=12` | Due reminders, then suggestions without cyclic products, diversified by category |
| `POST /pharmacies/{id}/cross-sell` | Body `{"products": [...], "top_n": 12}`: due reminders not in the basket, then basket suggestions with a page `section` |
| `GET /pharmacies/{id}/reorders` | Due reminders and coming-up cyclic products, longest overdue first |
| `POST /pharmacies/{id}/events` | Body `{"events": [{"type", "productId", "page", "recommendationType", "rank", "score", "reasons"}]}`; `type` is `impression`, `click`, `add_to_cart`, `like`, `dislike` or `clear` |
| `GET /pharmacies/{id}/votes` | The pharmacy's current votes |
| `GET`, `PUT /pharmacies/{id}/cart` | The pharmacy's cart, kept across reloads and restarts (works while the model loads) |
| `GET /pharmacies/{id}/history?limit=&offset=` | Orders, newest first, with status, total and lines |
| `GET /pharmacies/{id}/nearby-trends?top_n=&scope=` | What active neighbors bought in the last `TREND_WINDOW_DAYS`, per generic and category, with growth, rising items and the pharmacy's own share; `scope` is `all`, `bought` or `not_bought`; hidden below `TREND_MIN_NEIGHBORS` active neighbors |
| `GET /products?query=&limit=&offset=&pharmacy_id=&category=` | Active products, most purchased first |
| `GET /categories` | Categories with product counts |
| `GET /products/{id}?pharmacy_id=` | A product and the others of its generic group |
| `GET /rules?limit=&min_lift=` | Strongest rules between generic groups |

A recommendation item has `type`, `productId`, `product` (name, generic, category, producer, prices in Toman, stock), `score`, `level`, `reasons`, `reasonTexts`, `reasonDetails` (code, text, percent), `vote` and, for the basket, `section`; reorder items add the cycle fields.

- **Only products in stock at the pharmacy's serving warehouse** (all warehouses if unknown) are recommended; inactive and deleted products never.
- **No authentication:** any caller can read any pharmacy by its ID. Keep the API on an internal network.
- History, stock and prices are those of the last rebuild.
- Run one worker (`--workers 1`); each worker would build its own model. Other origins need `API_CORS_ORIGINS`.

## Recommendation logic

1. **Cleaning:** duplicates, invalid IDs or dates and non-positive quantities are removed; returns are not netted.
2. **Candidates per pharmacy:** its products of the last year, the most widely bought products, and unbought products its similar pharmacies buy or that fit its personas.
3. **Features in reason groups:** buying cycle (days since last purchase, median gap, regularity, due ratio), frequency, similar pharmacies' share, persona fit, share of active neighbors within 1 km, popularity and trend, seasonal lift, and the pharmacy's activity (context, never a reason).
4. **Purchase model:** a gradient-boosted classifier learns from three past snapshots the probability of a purchase in the next 30 days, never seeing a snapshot's future; probabilities are corrected for the sampled non-purchases.
5. **Lists:** a product bought on at least `REMINDER_MIN_PURCHASES` days of the last year is cyclic and only on the reorder list (due reminder, or coming up within `UPCOMING_DAYS`). Homepage suggestions are the other candidates, most probable first; little history is filled with popular products.
6. **Basket:** candidates from pairs, matching multi-item rules and the pharmacy's own products, ranked by a second classifier trained on past invoices with half their products hidden, so the same basket gets different suggestions in different pharmacies.
7. **Reasons:** each group is set to "no signal" in turn; the groups adding at least `REASON_MIN_CONTRIBUTION` to the log-odds are the reasons (at most `REASON_LIMIT`), with their share.
8. **Feedback:** a dislike hides the product for `FEEDBACK_DISLIKE_DAYS`; with `FEEDBACK_IN_MODEL`, votes and clicks become features.

## Evaluation

```bash
./myenv/bin/python src/evaluation.py --max-cases 2000   # --top-n 10, --window 30
```

The engine is trained on the invoices before the cutoff (80% of the date range) and measured on the later ones, case by case against lists of popular products, with 95% intervals; `*_better` is true only when the whole interval of the paired difference is above 0. Tasks: homepage suggestions (a pharmacy's first later invoice), basket (half an invoice as the basket, the rest as targets) and reorders (share of the reorder list bought within `--window` days). The cutoff moves with the data, so compare only runs on the same data.

On the data up to 2026-10-31: basket hit rate 0.34 against 0.20 for popular products; homepage suggestions 0.34, as good as popular products without the pharmacy's cyclic ones (NDCG 0.061 against 0.054); 38% of due reminders and 26% of coming-up products bought within 30 days; the reorder list and suggestions together held a product of 39% of the invoices.

## Docker deployment

Two services in `docker-compose.yml`, built on one machine, pushed to the registry and pulled on the server (Docker Compose v2):

| Service | Image | Contents |
| --- | --- | --- |
| `api` | `cr.samiansoft.com/pharmacuticalrs-api:<IMAGE_TAG>` | Engine and API (`Dockerfile.api`; `.dockerignore` lets in only `api.py`, `src/` and `requirements.txt`). `./Data` is mounted, never copied; not published on the host |
| `web` | `cr.samiansoft.com/pharmacuticalrs-web:<IMAGE_TAG>` | Website built by Node and served by nginx on `WEB_PORT`; nginx forwards `/rec-api/` to `api` |

The server needs about **4 GB of free RAM** for a model build (8 GB in total) and access to the database. Back up `Data/feedback.sqlite`.

### Settings (`.env`)

Both machines read `.env` next to `docker-compose.yml` (`KEY=value` lines). It holds the database password and addresses and is kept out of Git: write it from this table, or ask the project owner for the server's copy.

| Variable | Example | Meaning |
| --- | --- | --- |
| `IMAGE_TAG` | `1.5.0` | Image version to build and run; required, new for every code change |
| `WEB_PORT` | `80` | Host port of the website |
| `TZ` | `Asia/Tehran` | Time zone of the API (sales dates are local) |
| `DB_*` | | Database settings |
| `DOCKER_DB_HOST` | `host.docker.internal` | Database host as seen from the `api` container |
| `DATA_SOURCE` | `database` | `database` or `csv` |
| `DB_STORE_SCHEMA` | empty | Schema for the model's outputs |
| `PIP_INDEX_URL` | official PyPI | Package index of the image build, for networks that block `files.pythonhosted.org` |
| `DB_SSH_TUNNEL`, `REFRESH_*` | | Nightly rebuild (see [Nightly rebuild](#nightly-rebuild)) |

### Build and run

Both machines need `docker login cr.samiansoft.com`.

```bash
# build machine: after changing the code, raise IMAGE_TAG in .env
docker compose build && docker compose push

# server: needs docker-compose.yml, .env and generic_overrides.csv (e.g. a clone)
mkdir -p Data
docker compose up -d          # pulls the images and starts both services
docker compose ps             # web healthy in ~30 s, api after the model build
sudo systemctl enable docker  # start again after a reboot
```

The build machine needs Docker Hub, npm and PyPI; the server only pulls images. If the server can't reach the registry, carry the images over with `docker save` / `docker load`. To update: `git pull`, set the new `IMAGE_TAG`, `docker compose up -d`. Logs: `docker compose logs -f api` (or `web`).

### Database access from Docker

The `api` container uses the `DB_*` settings, except the host, which is `DOCKER_DB_HOST`. The ready-made server files (`deploy/server.env`, `deploy/db-tunnel.service`) contain the database's addresses and are kept out of Git: ask the project owner for them.

- **Direct access:** set `DOCKER_DB_HOST` and `DB_PORT` to the database.
- **Through an SSH tunnel on the server:** bind it to the Docker bridge (e.g. `-L 172.17.0.1:6033:<db-host>:<db-port>`, see `ip addr show docker0`), keep it open (systemd or `autossh`) and set `DB_HOST=172.17.0.1` too.

For nightly rebuilds on the server, set `REFRESH_HEALTH_URL=http://127.0.0.1:<WEB_PORT>/rec-api/health` (the restart command defaults to `docker compose restart api`; with `DATA_SOURCE=csv` set `REFRESH_EXPORT_COMMAND=docker compose run --rm refresh`) and schedule `scripts/refresh_data.sh`.

## Testing

```bash
./myenv/bin/python -m unittest discover -s tests -v
```

The tests use small generated data, without the database or `Data/`: engine, feedback, evaluation, database reader and outputs (with a stand-in connection), CSV files, local store, name check, and the service and API.

## Website (web-base44)

React + Vite on [Base44](https://base44.com): dashboard, suggestions, new order with basket suggestions, reorder list, purchase history, nearby trends, products and profile, all on real data from the API (the knowledge-graph page still uses demonstration data in `web-base44/src/data/`). Logins are not linked to pharmacies yet: the user picks a pharmacy in the sidebar. Setup: [`web-base44/README.md`](web-base44/README.md). Locally, start the API, then:

```bash
cd web-base44 && npm install && npm run dev   # forwards /rec-api to localhost:8000
```

## Limitations

- Measured on past data only; the real effect shows in the feedback log after some weeks of use.
- Homepage suggestions are only as accurate as popular products; their value is personalization and reasons.
- Products first sold after a build are recommended from the next nightly rebuild.
- Returns are not netted; no substitute is offered for out-of-stock products; brand variants are not merged.
- No API authentication; logins are not linked to pharmacies.

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `Can't connect to the database` | The SSH tunnel is closed or `DB_*` is wrong; `./myenv/bin/python src/database.py` tests it. The API retries every 5 minutes. |
| `RuntimeError: Set DB_... in .env` | A database setting is missing in `.env`. |
| `Data/SalesResult.csv is missing` | `DATA_SOURCE=csv` without the files: write them (`src/database.py --save-csv`) or use `database`. |
| Old data after a refresh | The database was unreachable, so the saved model was kept (`/rec-api/meta`: `"model": "saved"`). Open the tunnel and run `scripts/refresh_data.sh`. |
| Rebuild the model now | `./myenv/bin/python src/local_store.py --rebuild`, then restart the API. |
| The site keeps showing the loading message | The build needs about 15 minutes and 3.4 GB of free memory; check `docker compose logs api` and free memory. |
| "سرویس پیشنهاد در دسترس نیست" | The API failed to build the model, usually without database access; see `docker compose logs api`. |
| `IMAGE_TAG is missing a value` | No `.env` next to `docker-compose.yml`, or no `IMAGE_TAG` in it. |
| The server builds instead of pulling (`npm ci`) | The pull failed (registry login, network or wrong `IMAGE_TAG`). |
| `port is already allocated` | Another program uses `WEB_PORT`; stop it or change the port. |
| Changes don't appear | The image wasn't rebuilt under a new `IMAGE_TAG`. |
| `Each invoice must have one CreateDate` | An invoice has lines with different timestamps in the source data. |
| `./myenv/bin/pip: cannot execute` | The environment was moved: use `./myenv/bin/python -m pip` or recreate it. |
