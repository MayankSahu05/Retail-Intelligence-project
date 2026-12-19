from pathlib import Path
import sys
from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from src.analytics import (
    load_data, clean_data, filter_data, build_rfm, build_cohort,
    monthly_sales, top_products, country_sales
)

st.set_page_config(page_title="Retail Intelligence", page_icon="📊", layout="wide")

# Premium dark SaaS dashboard styling
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
:root { --bg: #080d1b; --panel: rgba(18, 27, 48, .82); --line: rgba(148, 163, 184, .16); --muted: #9aa9c2; --cyan: #55d6ff; --violet: #9b8cff; }
html, body, [class*="stApp"] { font-family: 'DM Sans', sans-serif; }
.stApp { background: radial-gradient(ellipse at 12% 4%, rgba(41, 87, 164, .24), transparent 34%), radial-gradient(ellipse at 88% 12%, rgba(117, 67, 180, .20), transparent 30%), linear-gradient(135deg, #080d1b 0%, #0b1224 48%, #10152b 100%); color: #edf4ff; }
[data-testid="stHeader"] { background: rgba(8, 13, 27, .55); }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #101a30 0%, #0b1222 100%); border-right: 1px solid var(--line); }
[data-testid="stSidebar"] * { color: #e6efff; }
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1500px; }
h1 { font-weight: 800 !important; letter-spacing: -1.3px; color: #f4f8ff; }
h2, h3 { color: #eaf2ff !important; letter-spacing: -.35px; }
p, label, .stCaption { color: #aab8cf; }
[data-testid="stMetric"] { background: linear-gradient(145deg, rgba(24, 38, 65, .94), rgba(15, 24, 44, .88)); border: 1px solid rgba(119, 151, 204, .22); padding: 19px 20px; border-radius: 18px; box-shadow: 0 12px 32px rgba(0,0,0,.18); }
[data-testid="stMetricLabel"] { color: #a8bad5 !important; font-size: .86rem; }
[data-testid="stMetricValue"] { color: #f4f8ff !important; font-weight: 750; }
[data-testid="stMetricDelta"] { color: #64e6c2 !important; }
[data-testid="stVerticalBlockBorderWrapper"] > div { border-color: var(--line) !important; }
.stTabs [data-baseweb="tab-list"] { gap: 8px; background: rgba(17, 27, 48, .72); border: 1px solid var(--line); border-radius: 14px; padding: 7px; }
.stTabs [data-baseweb="tab"] { border-radius: 10px; color: #aebbd1; padding: 10px 16px; }
.stTabs [aria-selected="true"] { background: linear-gradient(100deg, rgba(42, 125, 194, .28), rgba(126, 91, 205, .24)); color: #fff !important; }
.stButton > button, .stDownloadButton > button { border: 1px solid rgba(85, 214, 255, .45); border-radius: 11px; background: linear-gradient(105deg, #1676ad, #6552b8); color: white; font-weight: 650; transition: all .18s ease; box-shadow: 0 7px 22px rgba(38, 119, 190, .18); }
.stButton > button:hover, .stDownloadButton > button:hover { border-color: #8ce7ff; transform: translateY(-1px); box-shadow: 0 10px 26px rgba(38, 119, 190, .3); color: white; }
[data-baseweb="input"] > div, [data-baseweb="select"] > div, [data-testid="stDateInput"] input { background: #111d33 !important; border-color: rgba(148,163,184,.25) !important; color: #edf4ff !important; border-radius: 10px !important; }
[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 14px; overflow: hidden; }
hr { border-color: rgba(148, 163, 184, .15); }
[data-testid="stAlert"] { border-radius: 13px; }
</style>
""", unsafe_allow_html=True)
px.defaults.template = "plotly_dark"
st.title("📊 Retail Intelligence & Sales Analytics")
st.caption("Interactive retail analytics | Sales, customers, products and markets")

default_path = ROOT / "data" / "raw" / "Online Retail.xlsx"

@st.cache_data(show_spinner="Loading and cleaning the retail dataset...")
def get_data(path, modified):
    raw = load_data(path)
    return clean_data(raw)

with st.sidebar:
    st.header("⚙️ Project controls")
    data_path = st.text_input("Dataset file path", value=str(default_path))
    if st.button("Load / refresh dataset", type="primary", use_container_width=True):
        st.session_state["dataset_path"] = data_path
        st.cache_data.clear()
        st.rerun()

if "dataset_path" not in st.session_state:
    st.session_state["dataset_path"] = str(default_path)

try:
    p = Path(st.session_state["dataset_path"])
    if not p.exists():
        st.info(
            "👋 Add the extracted **Online Retail.xlsx** file to "
            "`data/raw/Online Retail.xlsx`, then click **Load / refresh dataset**."
        )
        st.stop()
    df, cleaning = get_data(str(p), p.stat().st_mtime)
except Exception as exc:
    st.error(f"Could not load the dataset: {exc}")
    st.stop()

# Currency: source dataset is GBP. INR is a converted display value using an editable rate.
with st.sidebar:
    st.divider()
    st.subheader("💱 Currency")
    currency = st.radio("Display currency", ["GBP (£)", "INR (₹)"], horizontal=False)
    if currency == "INR (₹)":
        fx_rate = st.number_input(
            "GBP to INR conversion rate",
            min_value=1.0, max_value=300.0, value=110.0, step=0.5,
            help="Editable reference rate. This app does not fetch live exchange rates."
        )
        symbol = "₹"
        multiplier = fx_rate
    else:
        fx_rate = 1.0
        symbol = "£"
        multiplier = 1.0

with st.sidebar:
    st.divider()
    st.subheader("🔎 Advanced filters")
    min_date = df["InvoiceDate"].min().date()
    max_date = df["InvoiceDate"].max().date()
    date_range = st.date_input(
        "Invoice date range", value=(min_date, max_date),
        min_value=min_date, max_value=max_date
    )
    all_countries = sorted(df["Country"].dropna().unique().tolist())
    selected_countries = st.multiselect(
        "Countries", all_countries, default=all_countries
    )
    product_query = st.text_input("Product name contains", placeholder="e.g. mug, candle")
    customer_query = st.text_input("Customer ID (optional)", placeholder="e.g. 17850")
    max_revenue = float((df["Revenue"].max() * multiplier))
    revenue_range = st.slider(
        f"Transaction revenue range ({symbol})",
        min_value=0.0, max_value=max(1.0, max_revenue),
        value=(0.0, max(1.0, max_revenue))
    )
    top_n = st.select_slider("Top products / countries", options=[5, 10, 15, 20], value=15)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

view = filter_data(df, start_date, end_date, selected_countries)
if product_query.strip():
    view = view[view["Description"].str.contains(product_query.strip(), case=False, na=False)]
if customer_query.strip():
    if customer_query.strip().isdigit():
        view = view[view["CustomerID"].astype("string") == customer_query.strip()]
    else:
        st.sidebar.warning("Customer ID must contain digits only.")
view = view[
    (view["Revenue"] * multiplier >= revenue_range[0])
    & (view["Revenue"] * multiplier <= revenue_range[1])
].copy()

if view.empty:
    st.warning("No transactions match these filters. Adjust the filters in the sidebar.")
    st.stop()

view["DisplayRevenue"] = view["Revenue"] * multiplier
revenue = view["DisplayRevenue"].sum()
orders = view["InvoiceNo"].nunique()
customers = view["CustomerID"].nunique()
aov = revenue / orders if orders else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Revenue", f"{symbol}{revenue:,.2f}")
c2.metric("Orders", f"{orders:,}")
c3.metric("Customers", f"{customers:,}")
c4.metric("Average order value", f"{symbol}{aov:,.2f}")
if currency == "INR (₹)":
    st.caption(f"INR figures are converted from the source GBP values at £1 = ₹{fx_rate:,.2f}. Change the rate in the sidebar if needed; this is not a live FX quote.")

st.divider()
tab1, tab2, tab3, tab4 = st.tabs(
    ["📈 Sales overview", "👥 Customer intelligence", "🌍 Products & markets", "🧹 Data quality"]
)

with tab1:
    st.subheader("Monthly performance")
    monthly = monthly_sales(view)
    monthly["DisplayRevenue"] = monthly["Revenue"] * multiplier
    fig = px.line(monthly, x="InvoiceMonth", y="DisplayRevenue", markers=True,
                  title=f"Monthly revenue ({currency})", labels={"DisplayRevenue": f"Revenue ({symbol})"})
    st.plotly_chart(fig, use_container_width=True)
    left, right = st.columns(2)
    with left:
        fig = px.bar(monthly, x="InvoiceMonth", y="Orders", title="Monthly orders")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        daily = view.assign(Date=view["InvoiceDate"].dt.date).groupby(
            "Date", as_index=False
        )["DisplayRevenue"].sum()
        fig = px.area(daily, x="Date", y="DisplayRevenue",
                      title=f"Daily revenue ({currency})")
        st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.subheader("RFM customer segmentation")
    rfm = build_rfm(view)
    if rfm.empty:
        st.warning("No customer IDs are available in the selected data.")
    else:
        rfm["MonetaryDisplay"] = rfm["Monetary"] * multiplier
        seg = rfm.groupby("Segment", as_index=False).agg(
            Customers=("CustomerID", "count"), MonetaryDisplay=("MonetaryDisplay", "sum")
        ).sort_values("Customers", ascending=False)
        left, right = st.columns(2)
        with left:
            fig = px.bar(seg, x="Segment", y="Customers", title="Customers by segment")
            fig.update_layout(xaxis_tickangle=-25)
            st.plotly_chart(fig, use_container_width=True)
        with right:
            fig = px.pie(seg, names="Segment", values="MonetaryDisplay",
                         title=f"Revenue contribution by segment ({currency})", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)
        st.dataframe(rfm.sort_values("Monetary", ascending=False), use_container_width=True)
        st.download_button(
            "⬇️ Download RFM customer segments",
            rfm.to_csv(index=False).encode("utf-8-sig"),
            "customer_rfm_segments.csv", "text/csv"
        )
    st.subheader("Cohort retention")
    cohort = build_cohort(view)
    if not cohort.empty:
        fig = px.imshow(cohort, text_auto=".0%", aspect="auto",
                        color_continuous_scale="Blues", zmin=0, zmax=1,
                        title="Customer retention by acquisition cohort")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Not enough customer-level data for cohort analysis.")

with tab3:
    st.subheader("Best-performing products")
    products = top_products(view, top_n)
    products["DisplayRevenue"] = products["Revenue"] * multiplier
    fig = px.bar(products.sort_values("DisplayRevenue"), x="DisplayRevenue", y="Description",
                 orientation="h", title=f"Top {top_n} products by revenue ({currency})")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(products, use_container_width=True)
    st.subheader("Country performance")
    markets = country_sales(view, top_n)
    markets["DisplayRevenue"] = markets["Revenue"] * multiplier
    fig = px.bar(markets.sort_values("DisplayRevenue"), x="DisplayRevenue", y="Country",
                 orientation="h", title=f"Top {top_n} countries by revenue ({currency})")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(markets, use_container_width=True)

with tab4:
    st.subheader("Data cleaning report")
    st.write("The app removes duplicate rows, cancellation invoices, invalid dates, "
             "non-positive quantities/prices, and rows missing essential transaction fields.")
    a, b, c, d = st.columns(4)
    a.metric("Rows in source", f"{cleaning['input_rows']:,}")
    b.metric("Clean rows", f"{cleaning['clean_rows']:,}")
    c.metric("Duplicates removed", f"{cleaning['duplicates_removed']:,}")
    d.metric("Cancellations removed", f"{cleaning['cancellations_removed']:,}")
    st.json(cleaning)
    st.caption("Rows with missing CustomerID remain in overall sales analysis, but are excluded from RFM and cohort analysis.")
    st.download_button(
        "⬇️ Download filtered clean transactions",
        view.to_csv(index=False).encode("utf-8-sig"),
        "clean_retail_transactions.csv", "text/csv"
    )

st.divider()
st.caption("Revenue = Quantity × UnitPrice. Source prices are GBP. No product cost field is supplied, so profit is not calculated.")
