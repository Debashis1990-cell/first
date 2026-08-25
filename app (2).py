import os
import streamlit as st
import pandas as pd
import plotly.express as px

# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Sales Dashboard",
    layout="wide"
)

# =========================================================
# DATA LOADING
# =========================================================
# NOTE: CSVs are expected inside a "data" folder next to this script.
# Place customers.csv, orders.csv, order_items.csv, products.csv in ./data/
# Paths are resolved relative to this script's own location (not the
# current working directory), since Streamlit Cloud does not always run
# the app from the repo root.

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

REQUIRED_FILES = ["customers.csv", "orders.csv", "order_items.csv", "products.csv"]
missing = [f for f in REQUIRED_FILES if not os.path.isfile(os.path.join(DATA_DIR, f))]

if missing:
    st.error(
        "Missing data file(s) in the 'data' folder: "
        + ", ".join(missing)
        + f"\n\nLooked in: {DATA_DIR}"
        + "\n\nMake sure the 'data' folder (with all 4 CSVs) is committed "
          "to your GitHub repo, in the same directory as app.py."
    )
    st.stop()

customers = pd.read_csv(os.path.join(DATA_DIR, "customers.csv"))
orders = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"))
order_items = pd.read_csv(os.path.join(DATA_DIR, "order_items.csv"))
products = pd.read_csv(os.path.join(DATA_DIR, "products.csv"))

# =========================================================
# MERGE DATASETS
# =========================================================

# Merge order_items with orders
df_master = pd.merge(
    order_items,
    orders,
    on="order_id"
)

# Merge with customers
df_master = pd.merge(
    df_master,
    customers,
    on="customer_id"
)

# Merge with products
df_master = pd.merge(
    df_master,
    products,
    on="product_id"
)

# =========================================================
# CREATE LINE REVENUE
# =========================================================

df_master["line_revenue"] = (
    df_master["quantity"]
    * df_master["unit_price"]
    * (1 - df_master["discount"])
)

# =========================================================
# CONVERT DATE COLUMNS
# =========================================================

df_master["order_date"] = pd.to_datetime(
    df_master["order_date"]
)

df_master["signup_date"] = pd.to_datetime(
    df_master["signup_date"]
)

# =========================================================
# CREATE ORDER MONTH
# =========================================================

df_master["order_month"] = (
    df_master["order_date"]
    .dt.to_period("M")
    .astype(str)
)

# =========================================================
# REMOVE CANCELLED ORDERS
# =========================================================

df_filtered = df_master[
    df_master["order_status"].str.lower() != "cancelled"
].copy()

# =========================================================
# SAVE DATASETS
# =========================================================

df_master.to_csv(
    "master_data.csv",
    index=False
)

df_filtered.to_csv(
    "filtered_master_data.csv",
    index=False
)

# =========================================================
# SIDEBAR FILTERS
# =========================================================

st.sidebar.header("Filters")

# Region filter
regions = sorted(
    df_filtered["region"].dropna().unique()
)

selected_regions = st.sidebar.multiselect(
    "Select Region",
    options=regions,
    default=regions
)

# Category filter
categories = sorted(
    df_filtered["category"].dropna().unique()
)

selected_categories = st.sidebar.multiselect(
    "Select Category",
    options=categories,
    default=categories
)

# Segment filter
segments = sorted(
    df_filtered["segment"].dropna().unique()
)

selected_segments = st.sidebar.multiselect(
    "Select Segment",
    options=segments,
    default=segments
)

# =========================================================
# DATE FILTER
# =========================================================

min_date = df_filtered["order_date"].min().date()
max_date = df_filtered["order_date"].max().date()

selected_dates = st.sidebar.date_input(
    "Select Order Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

# =========================================================
# APPLY FILTERS
# =========================================================

filtered_df = df_filtered[
    (df_filtered["region"].isin(selected_regions))
    &
    (df_filtered["category"].isin(selected_categories))
    &
    (df_filtered["segment"].isin(selected_segments))
].copy()

# Date filtering
if len(selected_dates) == 2:

    start_date = pd.to_datetime(
        selected_dates[0]
    )

    end_date = pd.to_datetime(
        selected_dates[1]
    ) + pd.Timedelta(days=1)

    filtered_df = filtered_df[
        (filtered_df["order_date"] >= start_date)
        &
        (filtered_df["order_date"] < end_date)
    ]

# =========================================================
# DASHBOARD TITLE
# =========================================================

st.title("Sales Dashboard")

st.divider()

# =========================================================
# KPI CALCULATIONS
# =========================================================

total_revenue = filtered_df["line_revenue"].sum()

total_orders = filtered_df["order_id"].nunique()

unique_customers = filtered_df["customer_id"].nunique()

if total_orders > 0:
    average_order_value = (
        total_revenue / total_orders
    )
else:
    average_order_value = 0

# =========================================================
# KPI DISPLAY
# =========================================================

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "Total Revenue",
        f"${total_revenue:,.2f}"
    )

with col2:
    st.metric(
        "Total Orders",
        f"{total_orders:,}"
    )

with col3:
    st.metric(
        "Average Order Value",
        f"${average_order_value:,.2f}"
    )

with col4:
    st.metric(
        "Unique Customers",
        f"{unique_customers:,}"
    )

st.divider()

# =========================================================
# CHECK IF DATA EXISTS
# =========================================================

if filtered_df.empty:

    st.warning(
        "No data available for the selected filters."
    )

else:

    # =====================================================
    # MONTHLY REVENUE
    # =====================================================

    monthly_revenue = (
        filtered_df
        .set_index("order_date")
        .resample("ME")["line_revenue"]
        .sum()
        .reset_index()
    )

    monthly_revenue["Month"] = (
        monthly_revenue["order_date"]
        .dt.strftime("%Y-%m")
    )

    fig_monthly = px.line(
        monthly_revenue,
        x="Month",
        y="line_revenue",
        markers=True,
        title="Monthly Revenue Trend"
    )

    fig_monthly.update_layout(
        xaxis_title="Month",
        yaxis_title="Revenue"
    )

    # =====================================================
    # REVENUE BY CATEGORY
    # =====================================================

    category_revenue = (
        filtered_df
        .groupby(
            "category",
            as_index=False
        )["line_revenue"]
        .sum()
        .sort_values(
            "line_revenue",
            ascending=False
        )
    )

    fig_category = px.bar(
        category_revenue,
        x="category",
        y="line_revenue",
        title="Revenue by Category",
        text_auto=".2s"
    )

    fig_category.update_layout(
        xaxis_title="Category",
        yaxis_title="Revenue"
    )

    # =====================================================
    # TOP 10 CUSTOMERS
    # =====================================================

    customer_revenue = (
        filtered_df
        .groupby(
            "customer_id",
            as_index=False
        )["line_revenue"]
        .sum()
        .sort_values(
            "line_revenue",
            ascending=False
        )
        .head(10)
    )

    fig_customer = px.bar(
        customer_revenue,
        x="customer_id",
        y="line_revenue",
        title="Top 10 Customers by Revenue",
        text_auto=".2s"
    )

    fig_customer.update_layout(
        xaxis_title="Customer ID",
        yaxis_title="Revenue"
    )

    # =====================================================
    # ORDER DISTRIBUTION BY REGION
    # =====================================================

    region_orders = (
        filtered_df
        .groupby(
            "region",
            as_index=False
        )["order_id"]
        .nunique()
    )

    fig_region = px.pie(
        region_orders,
        names="region",
        values="order_id",
        title="Order Distribution by Region",
        hole=0.4
    )

    # =====================================================
    # DISPLAY CHARTS
    # =====================================================

    col1, col2 = st.columns(2)

    with col1:
        st.plotly_chart(
            fig_monthly,
            use_container_width=True
        )

    with col2:
        st.plotly_chart(
            fig_category,
            use_container_width=True
        )

    col3, col4 = st.columns(2)

    with col3:
        st.plotly_chart(
            fig_customer,
            use_container_width=True
        )

    with col4:
        st.plotly_chart(
            fig_region,
            use_container_width=True
        )

    # =====================================================
    # FILTERED DATA TABLE
    # =====================================================

    st.subheader("Filtered Sales Data")

    st.dataframe(
        filtered_df,
        use_container_width=True
    )

    # =====================================================
    # DOWNLOAD BUTTON
    # =====================================================

    csv_data = filtered_df.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="Download Filtered Data",
        data=csv_data,
        file_name="filtered_sales_data.csv",
        mime="text/csv"
    )
