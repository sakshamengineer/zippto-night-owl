
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
LAUNCH = pd.Timestamp("2026-09-28").date()

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🌙",
    layout="wide"
)

st.title("Zippto Night Owl Analytics")
st.caption("Night delivery performance, profitability and experiment analysis")

# ---------- Load data ----------
@st.cache_data
def load_data():
    orders = pd.read_csv(PROCESSED / "delivered_orders.csv")
    refunds = pd.read_csv(PROCESSED / "refunds.csv")
    stores = pd.read_csv(RAW / "stores.csv")
    costs = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    assignment = pd.read_csv(RAW / "experiment_assignment.csv")

    with open(RAW / "cost_sheet.json", encoding="utf-8") as f:
        config = json.load(f)

    orders["created_at_ist"] = (
        pd.to_datetime(orders["created_at_ist"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
    )
    orders["order_date"] = orders["created_at_ist"].dt.date
    orders["hour"] = orders["created_at_ist"].dt.hour
    orders["is_night"] = orders["hour"].between(0, 3)
    orders["period"] = orders["is_night"].map(
        {True: "Night", False: "Day"}
    )
    orders["customer_id"] = orders["customer_id"].astype(str)
    orders["order_id"] = orders["order_id"].astype(str)

    refunds["order_id"] = refunds["order_id"].astype(str)
    refunds["original_id"] = refunds["order_id"].str.replace(
        r"-R$", "", regex=True
    )
    refunds["refund_amount"] = pd.to_numeric(
        refunds["gmv"], errors="coerce"
    ).fillna(0).abs()

    refund_map = refunds.groupby("original_id")["refund_amount"].sum()

    orders["refunded_gmv"] = (
        orders["order_id"].map(refund_map).fillna(0)
    )
    orders["net_gmv"] = orders["gmv"] - orders["refunded_gmv"]

    orders = orders.merge(costs, on="hour", how="left")
    orders["rider_cost_per_order"] = (
        orders["rider_cost_per_order"].fillna(0)
    )

    assignment["customer_id"] = assignment["customer_id"].astype(str)

    stores["night_enabled"] = (
        stores["night_enabled"].astype(str).str.lower()
        .isin(["true", "1", "yes"])
    )

    return orders, refunds, stores, assignment, config


try:
    orders, refunds, stores, assignment, config = load_data()
except Exception as exc:
    st.error(f"Could not load project data: {exc}")
    st.stop()

# ---------- Filters ----------
st.sidebar.header("Dashboard filters")

cities = ["All cities"] + sorted(orders["city"].dropna().unique())
selected_city = st.sidebar.selectbox("City", cities)

min_date = max(LAUNCH, min(orders["order_date"]))
max_date = max(orders["order_date"])

date_range = st.sidebar.date_input(
    "Order date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = end_date = date_range

period_choice = st.sidebar.selectbox(
    "Order period", ["All", "Night", "Day"]
)

filtered = orders[
    orders["order_date"].between(start_date, end_date)
].copy()

if selected_city != "All cities":
    filtered = filtered[filtered["city"] == selected_city]

if period_choice != "All":
    filtered = filtered[filtered["period"] == period_choice]

if filtered.empty:
    st.warning("No delivered orders match these filters.")
    st.stop()

# ---------- Contribution margin ----------
goods_margin = float(config["gross_margin_on_goods"])
packaging_cost = float(config["packaging_cost_per_order"])
night_store_cost = float(
    config["night_store_cost_per_store_per_night_inr"]
)

filtered["contribution_before_fixed"] = (
    goods_margin * (
        filtered["gmv"]
        - filtered["discount"]
        - filtered["refunded_gmv"]
    )
    + filtered["delivery_fee"]
    - filtered["rider_cost_per_order"]
    - packaging_cost
)

# Fixed costs are incurred on every calendar night in the selected interval,
# even if a store receives zero orders that night.
number_of_nights = (end_date - start_date).days + 1
night_stores = stores[stores["night_enabled"]]

if selected_city != "All cities":
    night_stores = night_stores[
        night_stores["city"] == selected_city
    ]

fixed_cost_by_city = (
    night_stores.groupby("city")["store_id"].nunique()
    * night_store_cost * number_of_nights
)

filtered["fixed_night_cost"] = 0.0

# Allocate the fixed cost across all night orders for each city in the
# selected date range, before applying the day/night display filter.
allocation_base = orders[
    orders["order_date"].between(start_date, end_date)
    & orders["is_night"]
].copy()

if selected_city != "All cities":
    allocation_base = allocation_base[
        allocation_base["city"] == selected_city
    ]

night_counts = allocation_base.groupby("city")["order_id"].nunique()

for city_name, count in night_counts.items():
    if count:
        allocated = fixed_cost_by_city.get(city_name, 0) / count
        mask = (filtered["city"] == city_name) & filtered["is_night"]
        filtered.loc[mask, "fixed_night_cost"] = allocated

filtered["contribution"] = (
    filtered["contribution_before_fixed"]
    - filtered["fixed_night_cost"]
)

# ---------- KPI cards ----------
total_orders = filtered["order_id"].nunique()
gross_gmv = filtered["gmv"].sum()
net_gmv = filtered["net_gmv"].sum()
aov = gross_gmv / total_orders if total_orders else 0
total_margin = filtered["contribution"].sum()
margin_per_order = total_margin / total_orders if total_orders else 0

on_time_mask = (
    filtered["delivered_minutes"] <= filtered["promised_minutes"]
)
on_time_rate = on_time_mask.mean() * 100

refund_rate = (
    filtered["refunded_gmv"].sum() / gross_gmv * 100
    if gross_gmv else 0
)

k1, k2, k3 = st.columns(3)
k1.metric("Delivered orders", f"{total_orders:,}")
k2.metric("Gross GMV", f"₹{gross_gmv:,.0f}")
k3.metric("Net GMV", f"₹{net_gmv:,.0f}")

k4, k5, k6 = st.columns(3)
k4.metric("Gross AOV", f"₹{aov:,.2f}")
k5.metric("Contribution / order", f"₹{margin_per_order:,.2f}")
k6.metric("On-time delivery", f"{on_time_rate:.2f}%")

st.caption(
    f"Refund rate: {refund_rate:.2f}% of gross GMV | "
    f"Estimated total contribution: ₹{total_margin:,.0f}"
)

st.divider()

# ---------- Time and city analysis ----------
left, right = st.columns(2)

with left:
    st.subheader("Demand by hour")
    hourly = (
        filtered.groupby("hour")["order_id"].nunique()
        .reindex(range(24), fill_value=0)
        .rename("orders").reset_index()
    )
    fig = px.bar(
        hourly, x="hour", y="orders",
        labels={"hour": "Hour (IST)", "orders": "Delivered orders"}
    )
    fig.add_vrect(
        x0=-0.5, x1=3.5, fillcolor="blue",
        opacity=0.10, line_width=0
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Contribution by city and period")
    city_period = filtered.groupby(
        ["city", "period"], as_index=False
    ).agg(
        orders=("order_id", "nunique"),
        contribution=("contribution", "sum"),
        net_gmv=("net_gmv", "sum")
    )
    city_period["margin_per_order"] = (
        city_period["contribution"] / city_period["orders"]
    )
    fig = px.bar(
        city_period, x="city", y="margin_per_order",
        color="period", barmode="group",
        labels={
            "city": "City",
            "margin_per_order": "Contribution / order (₹)",
            "period": "Period"
        }
    )
    fig.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Daily performance")
daily = filtered.groupby(
    ["order_date", "period"], as_index=False
).agg(
    orders=("order_id", "nunique"),
    gmv=("gmv", "sum"),
    contribution=("contribution", "sum")
)

fig = px.line(
    daily, x="order_date", y="orders", color="period",
    labels={"order_date": "Date", "orders": "Delivered orders"}
)
st.plotly_chart(fig, use_container_width=True)

# ---------- Repeat customers ----------
st.subheader("Night customer repeat rate")

night_orders = filtered[filtered["is_night"]]
night_counts = night_orders.groupby("customer_id")["order_id"].nunique()
night_customers = len(night_counts)
repeat_customers = int((night_counts >= 2).sum())
repeat_rate = (
    repeat_customers / night_customers * 100 if night_customers else 0
)

r1, r2, r3 = st.columns(3)
r1.metric("Night customers", f"{night_customers:,}")
r2.metric("Customers with 2+ night orders", f"{repeat_customers:,}")
r3.metric("Night repeat rate", f"{repeat_rate:.2f}%")

st.caption(
    "Repeat rate here uses customers with at least one night order "
    "in the selected date range as the denominator."
)

# ---------- Experiment ----------
st.divider()
st.subheader("Free-delivery experiment")

exp_orders = orders[
    orders["order_date"].between(start_date, end_date)
    & orders["is_night"]
].copy()

if selected_city != "All cities":
    exp_orders = exp_orders[exp_orders["city"] == selected_city]

night_by_user = exp_orders.groupby("customer_id").agg(
    night_orders=("order_id", "nunique"),
    night_gmv=("gmv", "sum")
).reset_index()

users = assignment.merge(
    night_by_user, on="customer_id", how="left"
)
users[["night_orders", "night_gmv"]] = users[
    ["night_orders", "night_gmv"]
].fillna(0)

experiment = users.groupby("experiment_group", as_index=False).agg(
    assigned_users=("customer_id", "nunique"),
    night_orders=("night_orders", "sum"),
    night_gmv=("night_gmv", "sum")
)
experiment["orders_per_user"] = (
    experiment["night_orders"] / experiment["assigned_users"]
)
experiment["night_conversion_pct"] = (
    users.assign(converted=users["night_orders"] > 0)
    .groupby("experiment_group")["converted"].mean()
    .reindex(experiment["experiment_group"]).to_numpy() * 100
)
experiment["night_aov"] = (
    experiment["night_gmv"] / experiment["night_orders"].replace(0, float("nan"))
)

st.dataframe(experiment.round(3), use_container_width=True)

lookup = experiment.set_index("experiment_group")
if {"control", "free_delivery"}.issubset(lookup.index):
    control_mean = lookup.loc["control", "orders_per_user"]
    treatment_mean = lookup.loc["free_delivery", "orders_per_user"]
    lift = (
        (treatment_mean / control_mean - 1) * 100
        if control_mean else 0
    )
    st.metric("Night orders per user: treatment lift", f"{lift:.2f}%")

    fig = px.bar(
        experiment, x="experiment_group", y="orders_per_user",
        color="experiment_group",
        labels={
            "experiment_group": "Assigned group",
            "orders_per_user": "Night orders per assigned user"
        }
    )
    st.plotly_chart(fig, use_container_width=True)

# ---------- Data table and downloads ----------
st.divider()
st.subheader("Filtered order details")
display_cols = [
    "order_id", "customer_id", "city", "created_at_ist",
    "hour", "period", "gmv", "refunded_gmv", "net_gmv",
    "contribution", "promised_minutes", "delivered_minutes"
]
st.dataframe(
    filtered[display_cols].head(1000),
    use_container_width=True
)

st.download_button(
    "Download filtered data (CSV)",
    data=filtered[display_cols].to_csv(index=False).encode("utf-8"),
    file_name="zippto_filtered_orders.csv",
    mime="text/csv"
)

st.caption(
    "Contribution is an estimate using supplied costs and allocated fixed "
    "night-store expenses. Gross AOV is shown before refunds and discounts. "
    "The experiment table is descriptive and does not calculate significance."
)
