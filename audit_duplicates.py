
from pathlib import Path
import pandas as pd

DATA = Path("data/raw")
orders = pd.read_csv(DATA / "orders.csv")

print("========== INITIAL AUDIT ==========")
print("Raw rows:", len(orders))
print("Unique order IDs:", orders["order_id"].nunique())
print("Exact duplicate rows:", orders.duplicated().sum())

# 1. Standardize city names
city_map = {
    "blr": "Bengaluru",
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "bombay": "Mumbai",
    "mumbai": "Mumbai",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "hyd": "Hyderabad",
    "hyderabad": "Hyderabad",
}

orders["city_clean"] = (
    orders["city"]
    .astype("string")
    .str.strip()
    .str.lower()
    .map(city_map)
)

print("\n========== CITY AUDIT ==========")
print("Unmapped cities:",
      orders.loc[orders["city_clean"].isna(), "city"].unique())
print(orders["city_clean"].value_counts(dropna=False))

# 2. Normalize timestamps to IST
# UTC timestamps have a Z suffix; app timestamps are assumed to be IST.
timestamp_text = orders["created_at"].astype("string")
is_utc = timestamp_text.str.endswith("Z", na=False)

orders["created_at_ist"] = pd.Series(
    pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]"
)

orders.loc[is_utc, "created_at_ist"] = (
    pd.to_datetime(
        timestamp_text.loc[is_utc],
        utc=True,
        errors="coerce"
    ).dt.tz_convert("Asia/Kolkata")
)

orders.loc[~is_utc, "created_at_ist"] = (
    pd.to_datetime(
        timestamp_text.loc[~is_utc],
        errors="coerce",
        format="mixed"
    ).dt.tz_localize("Asia/Kolkata")
)

print("\n========== TIMESTAMP AUDIT ==========")
print("UTC rows:", int(is_utc.sum()))
print("Naive timestamp rows:", int((~is_utc).sum()))
print("Failed conversions:", int(orders["created_at_ist"].isna().sum()))

# 3. Remove exact duplicate rows for this audit only
before = len(orders)
audit = orders.drop_duplicates().copy()

print("\n========== EXACT DUPLICATES ==========")
print("Rows before:", before)
print("Exact duplicate rows removed:", before - len(audit))
print("Rows after:", len(audit))

# 4. Find IDs that still occur more than once
repeated = audit[
    audit.duplicated("order_id", keep=False)
].sort_values(["order_id", "source_system"])

print("\n========== REPEATED ORDER IDS ==========")
print("Rows involved:", len(repeated))
print("Repeated IDs:", repeated["order_id"].nunique())

# 5. Compare business fields after timezone normalization
fields = [
    "customer_id",
    "store_id",
    "rider_id",
    "city_clean",
    "created_at_ist",
    "status",
    "gmv",
    "discount",
    "delivery_fee",
    "promised_minutes",
    "delivered_minutes",
    "is_test",
]

conflicts = []

for order_id, group in repeated.groupby("order_id", sort=False):
    differences = [
        column
        for column in fields
        if group[column].nunique(dropna=False) > 1
    ]

    if differences:
        conflicts.append({
            "order_id": order_id,
            "rows": len(group),
            "different_fields": ", ".join(differences),
            "sources": ", ".join(
                sorted(group["source_system"].astype(str).unique())
            ),
            "statuses": ", ".join(
                sorted(group["status"].astype(str).unique())
            ),
        })

conflicts_df = pd.DataFrame(conflicts)

print("\n========== CONFLICT AUDIT ==========")
print("IDs with conflicting business fields:", len(conflicts_df))

if not conflicts_df.empty:
    print(conflicts_df.head(40).to_string(index=False))
    conflicts_df.to_csv("duplicate_conflicts.csv", index=False)
    print("Full conflict report saved to duplicate_conflicts.csv")
else:
    print("No conflicting business fields found.")

# 6. Summarize repeated IDs by source system
if not repeated.empty:
    print("\n========== SOURCE SYSTEM COMBINATIONS ==========")

    source_combinations = (
        repeated.groupby("order_id")["source_system"]
        .agg(lambda s: " + ".join(sorted(set(s))))
        .value_counts()
    )

    print(source_combinations.to_string())

# 7. Check refund rows
print("\n========== REFUND AUDIT ==========")
refunds = audit[audit["status"].eq("REFUNDED")]

print("Refund rows:", len(refunds))
print("Refund rows with negative GMV:", int((refunds["gmv"] < 0).sum()))
print("Refund IDs ending in -R:",
      int(refunds["order_id"].astype(str).str.endswith("-R").sum()))

print("\nRefund sample:")
print(
    refunds[
        ["order_id", "created_at_ist", "city_clean", "status", "gmv"]
    ].head(10).to_string(index=False)
)

# 8. Check test orders and statuses
print("\n========== STATUS AND TEST AUDIT ==========")
print(pd.crosstab(
    audit["status"],
    audit["is_test"],
    dropna=False
))

print("\n========== AUDIT COMPLETE ==========")
print("Original orders.csv was not modified.")
