
from pathlib import Path
import pandas as pd

D = Path("data/raw")
o = pd.read_csv(D / "orders.csv")

# 1. Check timestamp formats against source systems
o["has_utc_z"] = o["created_at"].astype(str).str.endswith("Z")
print("\nSOURCE SYSTEM vs TIMESTAMP")
print(pd.crosstab(o["source_system"], o["has_utc_z"]))

# 2. Inspect repeated order IDs
dup = o[o.duplicated("order_id", keep=False)].sort_values("order_id")
cols = [
    "order_id", "customer_id", "created_at", "source_system",
    "status", "gmv", "discount", "delivery_fee", "is_test"
]
print("\nREPEATED ORDER ID RECORDS")
print("Rows with repeated IDs:", len(dup))
print("Repeated IDs:", dup["order_id"].nunique())
print(dup[cols].head(40).to_string(index=False))

# 3. Inspect refund rows and negative amounts
print("\nSTATUS AND GMV SIGN")
print(pd.crosstab(o["status"], o["gmv"] < 0))

print("\nREFUND SAMPLE")
print(o[o["status"].eq("REFUNDED")][cols].head(20).to_string(index=False))

# 4. Check exact duplicates
print("\nEXACT DUPLICATE ROWS:", o.duplicated().sum())

# 5. Inspect city spelling variants
print("\nCITY SPELLINGS")
print(sorted(o["city"].dropna().unique()))
