
from pathlib import Path
import pandas as pd
import json

D = Path("data/processed")

events = pd.read_csv(D / "clean_events.csv")
delivered = pd.read_csv(D / "delivered_orders.csv")
refunds = pd.read_csv(D / "refunds.csv")

with open(D / "data_quality_audit.json", encoding="utf-8") as f:
    audit = json.load(f)

print("========== VALIDATION ==========")
print("Clean events:", len(events))
print("Delivered orders:", len(delivered))
print("Refund rows:", len(refunds))

print("\nDuplicate IDs:")
print("Events:", events["order_id"].duplicated().sum())
print("Delivered:", delivered["order_id"].duplicated().sum())
print("Refunds:", refunds["order_id"].duplicated().sum())

print("\nDelivered statuses:")
print(delivered["status"].value_counts(dropna=False))

print("\nTest orders in analysis files:")
print("Events:", delivered["is_test"].astype(bool).sum())
print("Delivered GMV:", round(delivered["gmv"].sum(), 2))

print("\nRefund validation:")
print("All refund statuses correct:",
      refunds["status"].eq("REFUNDED").all())
print("All refund GMV negative:", refunds["gmv"].lt(0).all())

print("\nNight/day classification:")
print(delivered["hour"].between(0, 3).value_counts())

print("\nLaunch-period rows:")
launch = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
dates = pd.to_datetime(delivered["created_at_ist"], utc=True)
dates_ist = dates.dt.tz_convert("Asia/Kolkata")
print("Since launch:", int((dates_ist >= launch).sum()))
print("Before launch:", int((dates_ist < launch).sum()))

print("\nAudit counts:")
for key, value in audit.items():
    print(f"{key}: {value}")
