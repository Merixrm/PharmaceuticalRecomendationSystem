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
- [Recommendation Logic](#recommendation-logic)
- [Evaluation Method](#evaluation-method)
- [Docker Deployment](#docker-deployment)
- [Testing](#testing)
- [Web Demo (web-base44)](#web-demo-web-base44)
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
├── requirements.txt               # Pinned Python dependencies
├── docker-compose.yml             # Docker: builds, pushes and runs the website (web-base44)
├── .env.example                   # Template for the Docker Compose settings (.env)
├── src/
│   ├── config.py                  # Data paths, thresholds, scoring weights, demo inputs
│   ├── pipeline.py                # Model-building pipeline and shared RecommenderContext
│   ├── data_preparation.py        # Loading, cleaning, temporal split, baskets, EDA
│   ├── geospatial.py              # Pharmacy locations and nearby-pharmacy lookup
│   ├── association_rules.py       # FP-Growth mining and rule indexing
│   ├── temporal.py                # Reorder statistics, live reorder cache, reminders
│   ├── products.py                # Synthetic generic mapping and product selection
│   ├── cross_selling.py           # Basket (cross-selling) recommender
│   ├── homepage.py                # Homepage recommender
│   ├── evaluation.py              # Source explanations and hold-out evaluation CLI
│   └── tuning.py                  # Scoring-weight tuning CLI (validation/test pharmacies)
├── tests/
│   ├── test_recommendation.py     # Regression tests (use small in-memory fixtures)
│   └── test_tuning.py             # Tests of the weight tuning
├── Data/
│   ├── fake_generic_mapping.json  # Persistent synthetic generic assignments (tracked)
│   ├── Customers.csv              # Private: not in Git, supply locally
│   └── SalesResult.csv            # Private: not in Git, supply locally
└── web-base44/                    # Separate web front-end (Node.js / React), with its Dockerfile
```

## Requirements

- **Python 3.12**
- The packages in [`requirements.txt`](requirements.txt): `pandas`, `numpy`, `matplotlib`, `scikit-learn` and `mlxtend`
- The two private input CSV files described in [Input Data](#input-data). Only needed to run the model or the evaluation; the tests don't use them.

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

Place these files in `Data/` before running the application or the evaluation. They contain confidential customer and sales records, so `.gitignore` keeps them out of Git and you must supply them locally.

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

### `Data/fake_generic_mapping.json`

A tracked file that maps each product ID to a **synthetic** generic group (for example `"31376": "GEN-00115"`). It is created on the first run and extended when new products appear. Keep it between runs so group assignments stay stable. See [Recommendation Logic](#recommendation-logic), point 4.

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

Rerun the tuning whenever the data changes substantially, in particular once real generic groups replace the synthetic ones: weights tuned on the synthetic groups do not carry over.

### Use individual modules

Files such as `src/homepage.py`, `src/cross_selling.py` and `src/pipeline.py` provide reusable functions and classes. They have no command-line entry points of their own; use them through `main.py` or import them as shown in [Using the Code as a Library](#using-the-code-as-a-library).

## Configuration

All settings live in [`src/config.py`](src/config.py).

| Setting | Default | Purpose |
| --- | --- | --- |
| `CUSTOMERS_CSV`, `SALES_CSV`, `GENERIC_MAPPING_PATH` | files in `Data/` | Input file locations |
| `NEIGHBOR_RADIUS_KM` | `1` | Radius for "nearby pharmacies" |
| `FP_MIN_SUPPORT` | `0.0003` | Minimum FP-Growth itemset support |
| `RULE_MIN_CONFIDENCE` / `RULE_MIN_LIFT` | `0.4` / `1.2` | Association-rule filters |
| `GENERIC_ID_SEED` / `GENERIC_PRODUCTS_PER_GROUP` | `42` / `3` | Synthetic generic grouping of new products |
| `RECENT_PREFERENCE_DAYS` | `90` | Window for the recent-preference product signal |
| `PHARMACY_PREFERENCE_WEIGHT`, `RECENT_PREFERENCE_WEIGHT`, `LOCAL_POPULARITY_WEIGHT`, `GLOBAL_POPULARITY_WEIGHT` | `0.20`, `0.20`, `0.30`, `0.30` | Product selection within a generic |
| `TEMPORAL_SPLIT_RATIO` | `0.8` | Fraction of the **date range** used for training in evaluation (`holdout=True`) only |
| `MIN_REORDER_PATTERN_SAMPLES` | `3` | Minimum purchase gaps of the pharmacy's own (purchases − 1) before its cycle for a generic is trusted |
| `MIN_REORDER_REGULARITY` | `0.0` | Minimum regularity of the pharmacy's cycle; `0` disables the filter |
| `MAX_REORDER_OVERDUE_CYCLES` | `1` | Further intervals after the due date during which a reminder is still shown |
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
| `generic_id` | Recommended synthetic generic group, e.g. `GEN-00115` |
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

## Recommendation Logic

1. **Cleaning.** Duplicate rows, invalid identifiers or dates, and invalid or nonpositive quantities are removed before use. The model represents positive purchases; it does not offset returns against earlier purchases.
2. **Chronological split (evaluation only).** With `holdout=True`, invoices are split by time; the default serving model is trained on all of them. The cutoff is the start of the date range plus 80% of its duration, rather than 80% of rows or invoices. Each invoice must have a single timestamp. Data with only one timestamp is rejected with an explicit error.
3. **Training-only statistics.** Regular recommendation statistics, association rules, product preferences and historical reorder patterns are built only from training data (all invoices by default, the earlier ones with `holdout=True`). Live reorder reminders use the latest available sales separately. Single-product invoices and infrequent products remain in the history; the FP-Growth support threshold controls the frequency required for pattern extraction.
4. **Synthetic generic groups.** Generic groups are **deliberately synthetic** until real metadata is available. Products are shuffled with a fixed seed and grouped three at a time. The mapping is stored in `Data/fake_generic_mapping.json`. New products receive new groups without changing existing assignments, and changing the seed doesn't change groups that are already registered. Keep this file between runs for stability. Only training products can be recommended, even if the registry contains additional products.
5. **Cross-selling score.** Regular cross-selling combines three normalized sources:
   - association rules (weight 0.70): the strongest applicable rule's `confidence × log(1 + lift)`, divided by the maximum over all rules
   - pharmacy history (weight 0.10): the generic's invoice count relative to the pharmacy's most frequent generic
   - neighbor history (weight 0.20): the fraction of nearby pharmacies that bought the generic

   The weights were chosen with `src/tuning.py` (see [Tune the scoring weights](#tune-the-scoring-weights)) on the synthetic generic groups. Generic groups already in the basket are excluded.
6. **Homepage score.** Homepage recommendations combine pharmacy history (0.60), neighbor history (0.00) and overall popularity (0.40), as chosen with `src/tuning.py`. Neighbor history is kept as a source, so a retuning can bring it back. Purchase frequency is measured by distinct invoices.
7. **Generic first, then product.** Both outputs rank generic groups first, then select one product from each group. Product selection uses historical preference, purchases in the last 90 days of training, local popularity and overall popularity. The product selection score does not change the generic ranking.
8. **Reorder reminders.** Reorder is an independent reminder component shared by both engines:
   - Each pharmacy's reorder cycle is learned separately for every generic, from its own consecutive purchase days. The **median gap** becomes its expected reorder interval. Pharmacies of different sizes reorder the same generic at very different rates, so pooling their gaps (the previous approach) produced reminders that were rarely followed by a purchase.
   - The **regularity score** is `1 − std(gaps) / mean(gaps)` of the pharmacy's own gaps, clipped to [0, 1].
   - A pharmacy–generic pair qualifies only with at least `MIN_REORDER_PATTERN_SAMPLES` gaps (four purchases with the default), a positive median and a regularity score of at least `MIN_REORDER_REGULARITY`.
   - The due date is the last purchase day plus the interval. The reminder is shown from the due date until `MAX_REORDER_OVERDUE_CYCLES` more intervals have passed; after that the pharmacy has most likely stopped buying the generic and the reminder is dropped.
   - Every reminder inside that window is shown in the reorder section, regardless of score or the regular `top_n` limit.
   - The `reorder_score` rises toward the due date, then halves for each additional interval, multiplied by regularity. It is explanatory only.

The synthetic mapping is for development and does not represent real product similarity. When real metadata becomes available, replace the mapping input, rebuild the model and rerun the evaluation.

## Evaluation Method

`Precision@K`, `Recall@K`, `HitRate@K` and `NDCG@K` are measured at the **actual product level**. Precision uses K as the denominator even when fewer than K recommendations are returned. Fixed-K metrics score only the first K displayed entries (reminders first); extra mandatory reminders remain in the output and are counted in `displayed_reorders`.

- **Cross-selling:** part of each multi-product test invoice is revealed as the basket, and the remaining products are the prediction targets, using a roughly half-and-half split. Single-product invoices are skipped and counted in `skipped_singletons`. Hiding uses a fixed random seed and does not model the actual order in which products were added.
- **Homepage:** the model fixed at the end of training predicts each pharmacy's first future invoice. This explicitly uses the training reference date for homepage reminders, which measures future prediction rather than simulating daily model updates. Cross-selling explicitly uses the test invoice date. Neither evaluation calls the live clock.
- Unknown products remain in the targets, and failing to predict them counts as an error. The output reports `evaluated_cases`, `eligible_cases` and `unknown_targets`.
- Metrics are averaged across invoices. A hidden product whose generic group is already in the visible basket may be unrecoverable under the policy that excludes duplicate generic groups.

## Docker Deployment

Docker is used **only for the website** (`web-base44/`). The Python engine is not dockerized; run it locally as described in [Usage](#usage).

[`web-base44/Dockerfile`](web-base44/Dockerfile) builds the static site with Vite in standalone mode and serves it with nginx on port 80. The site uses its own demo data (`web-base44/src/data/`), so the container doesn't need the Python engine, the files in `Data/` or a backend.

The image, `cr.samiansoft.com/pharmacuticalrs-web:<IMAGE_TAG>`, is built on one machine, pushed to the registry and pulled on the server. [`docker-compose.yml`](docker-compose.yml) covers both steps. You need Docker with Docker Compose v2 (`docker compose`).

| File | Purpose |
| --- | --- |
| [`docker-compose.yml`](docker-compose.yml) | The `web` service: image name and tag, host port, restart policy |
| [`.env.example`](.env.example) | Template for the `.env` settings file |
| [`web-base44/Dockerfile`](web-base44/Dockerfile) | Two-stage build: Node builds `dist/`, nginx serves it |
| [`web-base44/nginx.conf`](web-base44/nginx.conf) | nginx site: client-side routes, caching, gzip |
| [`web-base44/.dockerignore`](web-base44/.dockerignore) | Keeps `node_modules/`, `dist/` and `.env*` files out of the image |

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

### 1. Build and push the image (build machine)

After changing the website, raise `IMAGE_TAG` in `.env`, then run:

```bash
docker compose build
docker compose push
```

The build downloads the `node:22-slim` and `nginx:stable-alpine` base images from Docker Hub and the npm packages from the npm registry, so the build machine needs access to both. The server only pulls the finished image, so it doesn't need them.

To check the image locally before pushing, run `docker compose up -d` and open `http://localhost:<WEB_PORT>`.

### 2. Start the website (server)

The server needs only `docker-compose.yml` and `.env`. Cloning the repository is the simplest way to get them:

```bash
git clone https://github.com/Merixrm/PharmaceuticalRecomendationSystem.git
cd PharmaceuticalRecomendationSystem
cp .env.example .env         # set IMAGE_TAG to the pushed version, and WEB_PORT
docker compose up -d         # pulls the image and starts the website
docker compose ps            # web should become "healthy" within about 30 seconds
sudo systemctl enable docker # start Docker, and so the website, after a reboot
```

Open `http://<server-ip>` (or `http://<server-ip>:<WEB_PORT>`). If the server has a firewall, allow that port, for example `sudo ufw allow 80/tcp`. With `restart: unless-stopped`, the website restarts after a crash or a reboot, unless it was stopped with `docker compose stop` or `docker compose down`.

If the image can't be pulled (for example because the server isn't logged in to the registry), Compose builds it from `web-base44/` instead. That build needs Docker Hub and npm access.

### Updating and stopping

```bash
git pull                   # latest docker-compose.yml and .env.example
# set IMAGE_TAG in .env to the new version
docker compose up -d       # pulls the new image and replaces the container
docker compose logs -f web # view website logs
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

## Testing

```bash
./myenv/bin/python -m unittest discover -s tests -v
```

The tests use small, independent datasets and don't require the customer or sales CSV files. They cover data cleaning, rule mining, the temporal split, reorder statistics and reminders, live CSV refresh, both recommenders, product selection, the evaluation metrics and the `main.py` demos.

## Web Demo (web-base44)

`web-base44/` is a separate React + Vite front-end built on [Base44](https://base44.com). It demonstrates the recommendation experience for a pharmacy: dashboard, suggestions, new order and cart, reorder reminders, purchase history, nearby trends and a product knowledge graph.

- It runs on its own **static demo data** (`web-base44/src/data/`) and does not call or import the Python code.
- It has its own dependencies (`package.json`), its own `.gitignore` and its own setup instructions. See [`web-base44/README.md`](web-base44/README.md).
- Python's `requirements.txt` does not apply to it.
- It is the only part of the project that runs in Docker. See [Docker Deployment](#docker-deployment).

## Limitations

- Generic groups are synthetic (see point 4 above) and do not reflect real pharmacological equivalence.
- The live reorder cache reads a local CSV file; there is no connection to a live sales database.
- Products first sold after the model was built are recommended only after the model is rebuilt.
- The model uses positive purchases only; returns are not netted against earlier purchases.

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `FileNotFoundError` for `Customers.csv` or `SalesResult.csv` | Place both files in `Data/` (see [Input Data](#input-data)). |
| `KeyError: 'CompanyType_ID'` or `'DepID'` | `Customers.csv` must include these columns, even though they are dropped. |
| `ValueError: Each invoice must have one CreateDate ...` | An invoice has lines with different timestamps; fix the source data. |
| `ValueError: Temporal evaluation needs at least two distinct invoice dates.` | The sales file covers only one timestamp. |
| `ValueError: as_of_date cannot precede the training reference date.` | Pass a date on or after the last training date, or omit `as_of_date`. |
| `RuntimeError: Sales file changed during refresh` | The CSV was written during a live request; retry the call. |
| Execution stops while plots are shown | Close the chart windows, or run with `MPLBACKEND=Agg`. |
| `./myenv/bin/pip: cannot execute` | The virtual environment was moved or copied. Use `./myenv/bin/python -m pip`, or recreate `myenv`. |
