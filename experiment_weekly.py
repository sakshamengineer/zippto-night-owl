
import pandas as pd
import numpy as np
from scipy import stats

orders = pd.read_csv("data/processed/delivered_orders.csv")
users = pd.read_csv("data/raw/experiment_assignment.csv")

orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])
orders = orders[
    (orders["created_at_ist"] >= "2026-09-28")
    & (orders["is_test"].astype(str).str.lower() != "true")
].copy()

orders["hour"] = orders["created_at_ist"].dt.hour
orders = orders[orders["hour"].between(0, 3)].copy()
orders["week"] = (
    orders["created_at_ist"].dt.normalize()
    - pd.to_timedelta(orders["created_at_ist"].dt.day_of_week, unit="D")
)

# Keep zero-order users in the analysis.
users["customer_id"] = users["customer_id"].astype(str)
orders["customer_id"] = orders["customer_id"].astype(str)

weeks = sorted(orders["week"].dropna().unique())
panel = pd.MultiIndex.from_product(
    [users["customer_id"], weeks],
    names=["customer_id", "week"]
).to_frame(index=False)

weekly = orders.groupby(["customer_id", "week"]).size().rename(
    "night_orders"
).reset_index()

panel = panel.merge(weekly, on=["customer_id", "week"], how="left")
panel["night_orders"] = panel["night_orders"].fillna(0)
panel = panel.merge(
    users[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left"
)

print("WEEKLY NIGHT ORDERS PER ASSIGNED USER")
summary = panel.groupby(["week", "experiment_group"])["night_orders"].agg(
    ["mean", "sum", "count"]
).reset_index()

wide = summary.pivot(index="week", columns="experiment_group", values="mean")
wide["lift_pct"] = (
    (wide["free_delivery"] / wide["control"]) - 1
) * 100
print(wide.round(4).to_string())

# Test night conversion using a two-proportion z-test.
orders_per_user = orders.groupby("customer_id").size()
users["customer_id"] = users["customer_id"].astype(str)
users["converted"] = users["customer_id"].isin(orders_per_user.index)

control = users[users["experiment_group"] == "control"]
treatment = users[users["experiment_group"] == "free_delivery"]

c = int(control["converted"].sum())
t = int(treatment["converted"].sum())
nc, nt = len(control), len(treatment)

p_pool = (c + t) / (nc + nt)
se = np.sqrt(p_pool * (1 - p_pool) * (1/nc + 1/nt))
z = (t/nt - c/nc) / se
p_value = 2 * stats.norm.sf(abs(z))

print("\nNIGHT CONVERSION SIGNIFICANCE")
print(f"Control:   {c}/{nc} = {c/nc:.2%}")
print(f"Treatment: {t}/{nt} = {t/nt:.2%}")
print(f"Difference: {(t/nt-c/nc)*100:.3f} percentage points")
print(f"Two-sided p-value: {p_value:.6f}")
