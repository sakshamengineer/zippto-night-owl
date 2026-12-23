from pathlib import Path
import pandas as pd
import json

DATA = Path("data/raw")
orders = pd.read_csv(DATA / "orders.csv")

print("\n========== ORDERS BASELINE ==========")
print("Raw order rows:", len(orders))
print("Columns:", orders.columns.tolist())
print("Unique order IDs:", orders["order_id"].nunique())
print("Duplicate order IDs:",
      orders["order_id"].duplicated(keep="first").sum())
print("Fully duplicated rows:", orders.duplicated().sum())

print("\n========== MISSING VALUES ==========")
print(orders.isna().sum().sort_values(ascending=False))

print("\n========== ORDER STATUS ==========")
print(orders["status"].value_counts(dropna=False))

print("\n========== CITY SPELLINGS ==========")
print(orders["city"].value_counts(dropna=False))

print("\n========== SOURCE SYSTEM ==========")
print(orders["source_system"].value_counts(dropna=False))

print("\n========== TEST ORDERS ==========")
print(orders["is_test"].value_counts(dropna=False))

print("\n========== TIMESTAMP FORMATS ==========")
ts = orders["created_at"].astype("string")
print("Timestamp values:", len(ts))
print("UTC Z suffix:", ts.str.endswith("Z", na=False).sum())
print("UTC offset suffix:",
      ts.str.contains(r"[+-]\d{2}:\d{2}$", regex=True, na=False).sum())
print("No explicit timezone:",
      (~ts.str.contains(r"(Z|[+-]\d{2}:\d{2})$",
                        regex=True, na=False)).sum())

print("\n========== STATUS AND TEST COMBINATIONS ==========")
print(pd.crosstab(
    orders["status"],
    orders["is_test"],
    dropna=False
))

print("\n========== RELATED TABLES ==========")
for name in ["customers.csv", "stores.csv", "riders.csv",
             "experiment_assignment.csv"]:
    df = pd.read_csv(DATA / name)
    print(f"\n{name}: {len(df):,} rows")
    print("Columns:", df.columns.tolist())
    print("Duplicate rows:", df.duplicated().sum())

    if "customer_id" in df.columns:
        print("Unique customers:", df["customer_id"].nunique())

print("\n========== COST SHEET ==========")
with open(DATA / "cost_sheet.json", encoding="utf-8") as f:
    print(json.dumps(json.load(f), indent=2))

print("\n========== HOURLY RIDER COSTS ==========")
print(pd.read_csv(DATA / "cost_rider_by_hour.csv").to_string(index=False))
