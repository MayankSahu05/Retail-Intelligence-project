from __future__ import annotations

from pathlib import Path
import pandas as pd
import numpy as np

EXPECTED = [
    "InvoiceNo", "StockCode", "Description", "Quantity",
    "InvoiceDate", "UnitPrice", "CustomerID", "Country"
]

def load_data(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {path}. Put 'Online Retail.xlsx' inside data/raw/."
        )
    if path.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(path)
    elif path.suffix.lower() == ".csv":
        df = pd.read_csv(path, encoding_errors="replace")
    else:
        raise ValueError("Use an Excel (.xlsx/.xls) or CSV (.csv) file.")

    df.columns = [str(c).strip() for c in df.columns]
    missing = [c for c in EXPECTED if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing expected columns: {', '.join(missing)}")

    df = df[EXPECTED].copy()
    df["InvoiceNo"] = df["InvoiceNo"].astype("string").str.strip()
    df["StockCode"] = df["StockCode"].astype("string").str.strip()
    df["Description"] = df["Description"].astype("string").str.strip()
    df["Country"] = df["Country"].astype("string").str.strip()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
    df["CustomerID"] = pd.to_numeric(df["CustomerID"], errors="coerce")
    return df

def clean_data(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    start_rows = len(raw)
    df = raw.drop_duplicates().copy()
    duplicates_removed = start_rows - len(df)

    cancellation_mask = df["InvoiceNo"].fillna("").str.upper().str.startswith("C")
    cancellations_removed = int(cancellation_mask.sum())
    df = df.loc[~cancellation_mask].copy()

    valid_mask = (
        df["InvoiceNo"].notna()
        & df["StockCode"].notna()
        & df["InvoiceDate"].notna()
        & df["Quantity"].gt(0)
        & df["UnitPrice"].gt(0)
        & df["Country"].notna()
    )
    invalid_removed = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    df["Revenue"] = df["Quantity"] * df["UnitPrice"]
    df["InvoiceMonth"] = df["InvoiceDate"].dt.to_period("M").dt.to_timestamp()
    df["CustomerID"] = df["CustomerID"].astype("Int64")

    stats = {
        "input_rows": start_rows,
        "duplicates_removed": duplicates_removed,
        "cancellations_removed": cancellations_removed,
        "invalid_rows_removed": invalid_removed,
        "clean_rows": len(df),
        "missing_customer_rows": int(df["CustomerID"].isna().sum()),
    }
    return df, stats

def filter_data(df: pd.DataFrame, start_date, end_date, countries) -> pd.DataFrame:
    mask = df["InvoiceDate"].between(
        pd.Timestamp(start_date),
        pd.Timestamp(end_date) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    )
    if countries:
        mask &= df["Country"].isin(countries)
    return df.loc[mask].copy()

def build_rfm(df: pd.DataFrame) -> pd.DataFrame:
    customer_data = df.dropna(subset=["CustomerID"]).copy()
    if customer_data.empty:
        return pd.DataFrame(columns=[
            "CustomerID", "Recency", "Frequency", "Monetary",
            "R_Score", "F_Score", "M_Score", "RFM_Score", "Segment"
        ])

    snapshot = customer_data["InvoiceDate"].max() + pd.Timedelta(days=1)
    rfm = customer_data.groupby("CustomerID").agg(
        LastPurchase=("InvoiceDate", "max"),
        Frequency=("InvoiceNo", "nunique"),
        Monetary=("Revenue", "sum"),
    )
    rfm["Recency"] = (snapshot - rfm["LastPurchase"]).dt.days

    # Rank-based scoring; gracefully handle small filtered customer samples.
    bins = min(5, len(rfm))
    if bins == 1:
        rfm["R_Score"] = 3
        rfm["F_Score"] = 3
        rfm["M_Score"] = 3
    else:
        rfm["R_Score"] = pd.qcut(
            rfm["Recency"].rank(method="first"), bins,
            labels=list(range(bins, 0, -1))
        ).astype(int)
        rfm["F_Score"] = pd.qcut(
            rfm["Frequency"].rank(method="first"), bins,
            labels=list(range(1, bins + 1))
        ).astype(int)
        rfm["M_Score"] = pd.qcut(
            rfm["Monetary"].rank(method="first"), bins,
            labels=list(range(1, bins + 1))
        ).astype(int)
    rfm["RFM_Score"] = (
        rfm["R_Score"].astype(str)
        + rfm["F_Score"].astype(str)
        + rfm["M_Score"].astype(str)
    )

    def segment(row):
        r, f, m = row["R_Score"], row["F_Score"], row["M_Score"]
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if r >= 3 and f >= 3:
            return "Loyal Customers"
        if r >= 4 and f <= 2:
            return "Recent Customers"
        if r <= 2 and f >= 3:
            return "At Risk"
        if r <= 2 and f <= 2:
            return "Lost / Hibernating"
        return "Potential Loyalists"

    rfm["Segment"] = rfm.apply(segment, axis=1)
    rfm.index.name = "CustomerID"
    return rfm.reset_index()

def build_cohort(df: pd.DataFrame) -> pd.DataFrame:
    data = df.dropna(subset=["CustomerID"]).copy()
    if data.empty:
        return pd.DataFrame()
    data["InvoiceMonth"] = data["InvoiceDate"].dt.to_period("M")
    first_month = data.groupby("CustomerID")["InvoiceMonth"].transform("min")
    data["CohortMonth"] = first_month
    data["CohortIndex"] = (
        (data["InvoiceMonth"].dt.year - data["CohortMonth"].dt.year) * 12
        + (data["InvoiceMonth"].dt.month - data["CohortMonth"].dt.month) + 1
    )
    counts = data.groupby(["CohortMonth", "CohortIndex"])["CustomerID"].nunique()
    cohort_sizes = counts.groupby(level=0).first()
    retention = counts.div(cohort_sizes, level=0).unstack()
    retention.index = retention.index.astype(str)
    retention.columns = [f"Month {int(c)}" for c in retention.columns]
    return retention

def monthly_sales(df: pd.DataFrame) -> pd.DataFrame:
    result = df.groupby("InvoiceMonth", as_index=False).agg(
        Revenue=("Revenue", "sum"),
        Orders=("InvoiceNo", "nunique"),
        Units=("Quantity", "sum"),
    )
    return result.sort_values("InvoiceMonth")

def top_products(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return (df.groupby("Description", as_index=False)
            .agg(Revenue=("Revenue", "sum"), Units=("Quantity", "sum"))
            .sort_values("Revenue", ascending=False).head(n))

def country_sales(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return (df.groupby("Country", as_index=False)
            .agg(Revenue=("Revenue", "sum"), Orders=("InvoiceNo", "nunique"))
            .sort_values("Revenue", ascending=False).head(n))
