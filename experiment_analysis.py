
import pandas as pd
import numpy as np
from scipy import stats

orders = pd.read_csv("data/processed/delivered_orders.csv")
assign = pd.read_csv("data/raw/experiment_assignment.csv")

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"], errors="coerce"
)
orders = orders[
    (orders["created_at_ist"] >= "2026-09-28")
    & (orders["is_test"].astype(str).str.lower() != "true")
].copy()

orders["hour"] = orders["created_at_ist"].dt.hour
orders["is_night"] = orders["hour"].between(0, 3)

# One row per assigned user, including users with zero orders.
night = orders[orders["is_night"]].groupby("customer_id").agg(
    night_orders=("order_id", "count"),
    night_gmv=("gmv", "sum")
)
all_orders = orders.groupby("customer_id").agg(
    total_orders=("order_id", "count")
)

users = (
    assign.merge(night, on="customer_id", how="left")
          .merge(all_orders, on="customer_id", how="left")
          .fillna({"night_orders": 0, "night_gmv": 0, "total_orders": 0})
)

for col in ["night_orders", "night_gmv", "total_orders"]:
    users[col] = users[col].astype(float)

control = users[users["experiment_group"] == "control"]
treatment = users[users["experiment_group"] == "free_delivery"]

def ci_difference(a, b):
    # Treatment minus control, Welch confidence interval.
    diff = b.mean() - a.mean()
    se = np.sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))
    df_num = (a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))**2
    df_den = (
        (a.var(ddof=1)/len(a))**2/(len(a)-1)
        + (b.var(ddof=1)/len(b))**2/(len(b)-1)
    )
    df = df_num / df_den
    crit = stats.t.ppf(0.975, df)
    p = stats.ttest_ind(b, a, equal_var=False).pvalue
    return diff, diff - crit*se, diff + crit*se, p

print("ASSIGNMENT BALANCE")
print(users.groupby("experiment_group").agg(
    assigned_users=("customer_id", "nunique")
))

print("\nUSER-LEVEL EXPERIMENT METRICS")
for metric in ["night_orders", "total_orders"]:
    a, b = control[metric], treatment[metric]
    diff, low, high, p = ci_difference(a, b)
    lift = (b.mean()/a.mean()-1)*100 if a.mean() else np.nan
    print(f"\n{metric}")
    print(f"Control mean:   {a.mean():.4f}")
    print(f"Treatment mean: {b.mean():.4f}")
    print(f"Relative lift:  {lift:.2f}%")
    print(f"Difference:     {diff:.4f}")
    print(f"95% CI:         [{low:.4f}, {high:.4f}]")
    print(f"Welch p-value:  {p:.6f}")

print("\nNIGHT CONVERSION")
for name, group in [("Control", control), ("Free delivery", treatment)]:
    converted = (group["night_orders"] > 0).sum()
    print(f"{name}: {converted}/{len(group)} = {100*converted/len(group):.2f}%")

print("\nNIGHT ORDER AOV")
for name, group in [("Control", control), ("Free delivery", treatment)]:
    n = group["night_orders"].sum()
    gmv = group["night_gmv"].sum()
    print(f"{name}: ₹{gmv/n:.2f}" if n else f"{name}: no night orders")
