"""Load and clean the sales and customers, and split invoices by time."""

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
# Section 2 - Temporal Splitting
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
