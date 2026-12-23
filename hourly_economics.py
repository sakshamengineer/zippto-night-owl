
import json
import pandas as pd

orders = pd.read_csv("data/processed/delivered_orders.csv")
refunds = pd.read_csv("data/processed/refunds.csv")
stores = pd.read_csv("data/raw/stores.csv")
costs = pd.read_csv("data/raw/cost_rider_by_hour.csv")

with open("data/raw/cost_sheet.json") as f:
    config = json.load(f)

orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])
refunds["order_id"] = refunds["order_id"].astype(str)
orders["order_id"] = orders["order_id"].astype(str)

# Analyse the period since launch.
launch = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
orders = orders[orders["created_at_ist"] >= launch].copy()

# Match refund IDs ending in -R to their original orders.
refunds["original_id"] = refunds["order_id"].str.replace(
    r"-R$", "", regex=True
)
refunds["refunded_gmv"] = -refunds["gmv"]
refund_map = refunds.groupby("original_id")["refunded_gmv"].sum()

orders["refund"] = orders["order_id"].map(refund_map).fillna(0)
orders["hour"] = orders["created_at_ist"].dt.hour
orders = orders.merge(costs, on="hour", how="left")

orders["hour_band"] = pd.cut(
    orders["hour"],
    bins=[-1, 3, 5, 21, 23],
    labels=["Night (00-03)", "Early morning (04-05)",
            "Day (06-21)", "Late evening (22-23)"]
)

goods_margin = config["gross_margin_on_goods"]
packaging = config["packaging_cost_per_order"]

orders["contribution_before_fixed"] = (
    goods_margin * (
        orders["gmv"] - orders["discount"] - orders["refund"]
    )
    + orders["delivery_fee"]
    - orders["rider_cost_per_order"]
    - packaging
)

# Allocate the fixed night-store costs across night orders in each city.
night_stores = stores[stores["night_enabled"].astype(str).str.lower()
                      .isin(["true", "1"])].groupby("city")["store_id"].nunique()

last_date = orders["created_at_ist"].max().date()
nights = (last_date - launch.date()).days + 1

night_orders = orders["hour"].between(0, 3)
night_city_orders = orders[night_orders].groupby("city").size()

fixed_cost = (
    night_stores * config["night_store_cost_per_store_per_night_inr"] * nights
)
orders["fixed_night_cost"] = 0.0

for city, count in night_city_orders.items():
    if count:
        mask = (orders["city"] == city) & night_orders
        orders.loc[mask, "fixed_night_cost"] = (
            fixed_cost.get(city, 0) / count
        )

orders["contribution"] = (
    orders["contribution_before_fixed"] - orders["fixed_night_cost"]
)

result = orders.groupby(
    ["city", "hour_band"], observed=True
).agg(
    orders=("order_id", "nunique"),
    gmv=("gmv", "sum"),
    contribution=("contribution", "sum")
).reset_index()

result["margin_per_order"] = (
    result["contribution"] / result["orders"]
)

print(result.round(2).to_string(index=False))
result.to_csv("data/processed/hourly_economics.csv", index=False)
print("\nSaved: data/processed/hourly_economics.csv")
