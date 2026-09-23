"""Load and clean sales, split invoices by time, build baskets and summarize data."""

import matplotlib.pyplot as plt
import pandas as pd

from config import CUSTOMERS_CSV, SALES_COLUMNS, SALES_CSV, TEMPORAL_SPLIT_RATIO


# ======================================================================
# Section 1 - Data Loading
# ======================================================================

# Read pharmacy records and remove unused customer columns.
def load_customers(path=CUSTOMERS_CSV):
    customers = pd.read_csv(path)
    customers = customers.drop("CompanyType_ID", axis=1)
    customers = customers.drop("DepID", axis=1)
    return customers


# Read the headerless sales CSV and discard rows with invalid dates.
def load_sales(path=SALES_CSV):
    sales = pd.read_csv(
        path,
        header=None,
        names=SALES_COLUMNS,
    )
    sales["CreateDate"] = pd.to_datetime(sales["CreateDate"], errors="coerce")
    invalid_dates = sales["CreateDate"].isna().sum()
    if invalid_dates > 0:
        print(f"[data_preparation] Dropped {invalid_dates:,} rows with invalid CreateDate.")
        sales = sales.dropna(subset=["CreateDate"]).reset_index(drop=True)
    return sales


# Clean sales and attach customer details with a many-to-one join.
def load_and_merge(path_customers=CUSTOMERS_CSV, path_sales=SALES_CSV):
    customers = load_customers(path_customers)
    sales = load_sales(path_sales)

    sales_clean = clean_sales(sales)

    merged_data = sales_clean.merge(
        customers,
        on="MainAccount_ID",
        how="left",
        validate="many_to_one",
    )

    # Keep only pharmacies that actually have sales history
    merged_data = merged_data[
        merged_data["MainAccount_ID"].isin(sales_clean["MainAccount_ID"].unique())
    ]

    return customers, sales, sales_clean, merged_data


# Keep valid positive purchases and remove duplicate sales rows.
def clean_sales(sales):
    cleaned = sales.copy()
    cleaned["Qty"] = pd.to_numeric(cleaned["Qty"], errors="coerce")
    cleaned["CreateDate"] = pd.to_datetime(cleaned["CreateDate"], errors="coerce")
    cleaned = cleaned.dropna(subset=[
        "MainAccount_ID", "SalesOrders_ID", "ProductMain_ID", "Qty", "CreateDate"
    ])
    cleaned = cleaned[cleaned["Qty"].gt(0) & cleaned["Qty"].lt(float("inf"))]
    return cleaned.drop_duplicates().reset_index(drop=True)


# ======================================================================
# Section 2 - Temporal Splitting and Basket Construction
# ======================================================================

# Split whole invoices at a temporal cutoff; reject invalid or single-date input.
def temporal_split(merged_data, split_ratio=TEMPORAL_SPLIT_RATIO):
    if "CreateDate" not in merged_data.columns:
        raise ValueError("merged_data must contain a 'CreateDate' column.")

    if not 0 < split_ratio < 1:
        raise ValueError("split_ratio must be strictly between 0 and 1.")
    if merged_data.empty or merged_data["CreateDate"].isna().any():
        raise ValueError("Temporal split needs nonempty data with valid dates.")
    # Require a single timestamp per invoice to keep the time boundary strict.
    if merged_data.groupby("SalesOrders_ID")["CreateDate"].nunique().gt(1).any():
        raise ValueError("Each invoice must have one CreateDate before temporal splitting.")
    # Assign entire invoices, never individual lines.
    invoice_dates = (
        merged_data.groupby("SalesOrders_ID")["CreateDate"].min()
    )

    min_date = invoice_dates.min()
    max_date = invoice_dates.max()
    if min_date == max_date:
        raise ValueError("Temporal evaluation needs at least two distinct invoice dates.")
    date_range = max_date - min_date
    cutoff_date = min_date + split_ratio * date_range

    train_orders = invoice_dates[invoice_dates < cutoff_date].index
    test_orders  = invoice_dates[invoice_dates >= cutoff_date].index

    train_data = merged_data[merged_data["SalesOrders_ID"].isin(train_orders)].copy()
    test_data  = merged_data[merged_data["SalesOrders_ID"].isin(test_orders)].copy()

    print(f"Temporal split — cutoff date : {cutoff_date.date()}")
    print(f"  Date range   : {min_date.date()} → {max_date.date()}")
    print(f"  Train invoices : {train_data['SalesOrders_ID'].nunique():,}  rows: {train_data.shape[0]:,}")
    print(f"  Test  invoices : {test_data['SalesOrders_ID'].nunique():,}  rows: {test_data.shape[0]:,}")

    return train_data, test_data, cutoff_date


# Build one list of unique numeric product IDs per valid invoice.
def build_baskets(train_data):
    basket_tx = train_data[
        ["SalesOrders_ID", "MainAccount_ID", "ProductMain_ID", "Qty"]
    ].copy()

    rows_before = len(basket_tx)
    zero_qty_mask = basket_tx["Qty"] <= 0
    zero_qty_rows = int(zero_qty_mask.sum())

    basket_tx = basket_tx[~zero_qty_mask]
    basket_tx = basket_tx.dropna(subset=["SalesOrders_ID", "ProductMain_ID"])

    print(f"Rows before filtering: {rows_before:,}")
    print(f"Removed (Qty <= 0): {zero_qty_rows:,}")
    print(f"Rows for basket building: {len(basket_tx):,}")
    print(f"Unique invoices in filtered data: {basket_tx['SalesOrders_ID'].nunique():,}")
    print(f"Unique products in filtered data: {basket_tx['ProductMain_ID'].nunique():,}")

    # One row per invoice, unique products per basket
    baskets_df = (
        basket_tx.groupby("SalesOrders_ID", as_index=False)
        .agg(
            MainAccount_ID=("MainAccount_ID", "first"),
            products=("ProductMain_ID", lambda s: [int(p) for p in pd.unique(s)]),
        )
    )
    baskets_df["basket_size"] = baskets_df["products"].apply(len)

    # Drop empty baskets if any invoice had no valid line items
    empty_baskets = int((baskets_df["basket_size"] == 0).sum())
    if empty_baskets > 0:
        baskets_df = baskets_df[baskets_df["basket_size"] > 0].reset_index(drop=True)

    print(f"Total baskets: {len(baskets_df):,}")
    print(f"Empty baskets removed: {empty_baskets:,}")
    print(f"Average basket size: {baskets_df['basket_size'].mean():.2f}")
    print(f"Median basket size: {baskets_df['basket_size'].median():.0f}")
    print(f"Multi-item baskets: {(baskets_df['basket_size'] > 1).mean():.2%}")

    # Quick preview
    print(
        "\nSample baskets:\n",
        baskets_df[["SalesOrders_ID", "MainAccount_ID", "basket_size", "products"]].head(),
    )
    print("\nBasket size distribution:\n", baskets_df["basket_size"].describe())

    # Unique invoice count before basket dedupe
    expected_invoices = train_data["SalesOrders_ID"].nunique()
    actual_baskets = len(baskets_df)
    print(f"\nEDA unique invoices: {expected_invoices:,}")
    print(f"Baskets built: {actual_baskets:,}")
    print(f"Difference: {expected_invoices - actual_baskets:,}")

    return baskets_df


# ======================================================================
# Section 3 - Exploratory Data Analysis
# ======================================================================

# ----------------------------------------------------------------------
# Raw data overview
# ----------------------------------------------------------------------

# Summarize raw and cleaned data, missing values, duplicates and customer coverage.
def print_raw_overview(customers, sales, sales_clean, merged_data):
    print(customers.shape)
    print(sales.shape)

    print("\n\n<=======================>", end="\n\n")
    print("First five rows:")
    print(customers.head())
    print("\n\n<=======================>", end="\n\n")
    print(sales.head())

    print("\n\n<=======================>", end="\n\n")
    print("Data type:")
    print(customers.info())
    print("\n\n<=======================>", end="\n\n")
    print(sales.info())

    print("\n\n<=======================>", end="\n\n")
    print("Whole info:")
    print(customers.describe(include="all"))
    print("\n\n<=======================>", end="\n\n")
    print(sales.describe(include="all"))

    print("\n\n<=======================>", end="\n\n")
    print("Missing values:")
    print(customers.isnull().sum())
    print("\n\n<=======================>", end="\n\n")
    print(sales.isnull().sum())

    print("\n\n<=======================>", end="\n\n")
    print("Unique values for each column:")
    print("unique customer IDs (active) =", sales["MainAccount_ID"].nunique())
    print("<===============>", end="\n")
    print("unique sales orders =", sales["SalesOrders_ID"].nunique())
    print("<===============>", end="\n")
    print("unique products =", sales["ProductMain_ID"].nunique())
    print("<===============>", end="\n")
    print("unique customer IDs in sales =", customers["MainAccount_ID"].nunique())
    print("<===============>", end="\n")
    print(
        "Customers with no sales (inactive):",
        customers["MainAccount_ID"].nunique() - sales["MainAccount_ID"].nunique(),
    )

    print("\n\n<=======================>", end="\n\n")
    print("Duplicate data:")
    print("Duplicate customers:", customers.duplicated().sum())
    print("<===============>", end="\n")
    print("Duplicate sales rows:", sales.duplicated().sum())
    print("Sales rows after removing exact duplicates:", sales_clean.shape[0])

    print("\n\n<=======================>", end="\n\n")
    print("Merge with customer data (active pharmacies only):")
    print(f"Original sales rows: {len(sales_clean)}")
    print(f"Merged sales rows: {len(merged_data)}")
    print(
        "\nRows with missing location data:",
        merged_data[["LatitudePoint", "LongitudePoint"]].isnull().any(axis=1).sum(),
    )


# ----------------------------------------------------------------------
# Per-invoice / per-pharmacy distributions
# ----------------------------------------------------------------------

# Summarize the number of sales rows per invoice.
def print_invoice_item_distribution(merged_data):
    grouped_sales = merged_data.groupby("SalesOrders_ID")
    invoice_item_counts = grouped_sales.size()

    print("invoice_item_counts: \n\n", invoice_item_counts.describe())
    print("\nAverage items per invoice:", round(invoice_item_counts.mean(), 2))


# Summarize distinct invoice counts per pharmacy.
def print_invoice_counts_per_customer(merged_data):
    grouped_sales_by_customer = merged_data.groupby("MainAccount_ID")
    invoice_counts_per_customer = grouped_sales_by_customer["SalesOrders_ID"].nunique()

    print("invoice_counts_per_customers: \n\n", invoice_counts_per_customer.describe())
    print("\nAverage invoices per pharmacy:", round(invoice_counts_per_customer.mean(), 2))


# Summarize distinct product counts per pharmacy.
def print_products_per_customer(merged_data):
    grouped_sales_by_customer = merged_data.groupby("MainAccount_ID")
    products_per_customer = grouped_sales_by_customer["ProductMain_ID"].nunique()

    # Full per-pharmacy product counts
    print(products_per_customer)
    print("\n\n<===================>\n\n")
    print(products_per_customer.describe())


# Display the most frequently purchased products.
def print_top_selling_products(product_counts):
    print(product_counts.head(10))


# ----------------------------------------------------------------------
# Sparsity / basket-size stats
# ----------------------------------------------------------------------

# Summarize purchase concentration, repeat purchases and customer-product sparsity.
def print_customer_product_sparsity(merged_data, product_counts):
    n_products = product_counts.size
    cutoff = max(1, int(round(n_products * 0.2)))
    head_share = product_counts.head(cutoff).sum() / len(merged_data)
    tail_share = 1 - head_share

    customer_product_pairs = (
        merged_data.groupby(["MainAccount_ID", "ProductMain_ID"])
        .size()
        .reset_index(name="purchase_count_by_customer_pairs")
    )
    possible_pairs = (
        merged_data["MainAccount_ID"].nunique()
        * merged_data["ProductMain_ID"].nunique()
    )
    observed_pairs = customer_product_pairs.shape[0]
    pharmacy_sparsity_ratio = 1 - (observed_pairs / possible_pairs)

    repeat_pairs = customer_product_pairs[
        customer_product_pairs["purchase_count_by_customer_pairs"] > 1
    ]
    repeat_purchase_rate = len(repeat_pairs) / len(customer_product_pairs)

    print("Products number:", n_products)
    print("Top 20% products account for:", f"{head_share:.2%}")
    print("Remaining 80% products account for:", f"{tail_share:.2%}")
    print("Repeat purchase rate:", f"{repeat_purchase_rate:.2%}")
    print("Observed customer-product pairs:", observed_pairs)
    print("Possible pairs (customer x product):", possible_pairs)
    print("Sparsity ratio:", round(pharmacy_sparsity_ratio, 4))


# Report the fraction of unobserved invoice-product combinations.
def print_invoice_product_sparsity(merged_data):
    invoice_product_pairs = (
        merged_data.groupby(["SalesOrders_ID", "ProductMain_ID"])
        .size()
        .reset_index(name="purchase_count_by_invoice_pairs")
    )
    possible_pairs = (
        merged_data["SalesOrders_ID"].nunique()
        * merged_data["ProductMain_ID"].nunique()
    )
    observed_pairs = invoice_product_pairs.shape[0]
    invoice_product_sparsity = 1 - (observed_pairs / possible_pairs)

    print("Observed invoice-product pairs:", observed_pairs)
    print("Possible pairs (invoice x product):", possible_pairs)
    print("Invoice-product sparsity:", round(invoice_product_sparsity, 4))


# Summarize sales-row counts per invoice and the multi-row invoice share.
def print_basket_size_stats(merged_data):
    basket_size = merged_data.groupby("SalesOrders_ID").size()
    multi_item_ratio = (basket_size > 1).mean()

    print("Average basket size:", round(basket_size.mean(), 2))
    print("Median basket size:", basket_size.median())
    print("Invoices with >1 product:", f"{multi_item_ratio:.2%}")


# ----------------------------------------------------------------------
# Sales distribution and long tail
# ----------------------------------------------------------------------

# Plot the distribution of product purchase frequencies.
def plot_product_sales_distribution(product_counts):
    print(product_counts.describe())
    print("Skewness:", product_counts.skew())

    plt.figure(figsize=(8, 5))
    plt.hist(product_counts, bins=50, log=True)
    plt.xlabel("Number of Sales")
    plt.ylabel("Number of Products")
    plt.title("Distribution of Product Sales")
    plt.show()


# Summarize cumulative product purchase frequencies and return cumulative shares.
def print_long_tail_analysis(product_counts):
    cumulative_sales = product_counts.cumsum()
    cumulative_percent = cumulative_sales / product_counts.sum()

    products_for_80 = (cumulative_percent <= 0.80).sum()
    percentage_products = products_for_80 / len(product_counts)

    print("Products Frequency:\n\n", product_counts)
    print("\n\nThe Percent Cumulative:\n\n", cumulative_percent)
    print(f"{percentage_products:.2%} of products account for 80% of sales.")
    return cumulative_percent


# Plot cumulative purchase share across products ranked by frequency.
def plot_long_tail(cumulative_percent):
    plt.figure(figsize=(10, 5))
    plt.plot(cumulative_percent.values)
    plt.xlabel("Products ranked by sales")
    plt.ylabel("Cumulative Sales Ratio")
    plt.title("Long Tail Distribution")
    plt.grid(True)
    plt.show()
