from pathlib import Path
import pandas as pd
import json

DATA = Path("data/raw")
OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

# ---------- 1. LOAD DATA ----------
o = pd.read_csv(DATA / "orders.csv")
raw_rows = len(o)
raw_exact_duplicates = int(o.duplicated().sum())
raw_unique_ids = int(o["order_id"].nunique())

# ---------- 2. REMOVE EXACT DUPLICATES ----------
o = o.drop_duplicates().copy()
after_exact_dedup = len(o)

# ---------- 3. STANDARDIZE CITIES ----------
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

o["city"] = (
    o["city"].astype("string").str.strip().str.lower().map(city_map)
)

if o["city"].isna().any():
    raise ValueError("Unmapped city names found. Fix before continuing.")

# ---------- 4. NORMALIZE TIMESTAMPS ----------
ts = o["created_at"].astype("string")
is_utc = ts.str.endswith("Z", na=False)

o["created_at_ist"] = pd.Series(
    pd.NaT, index=o.index, dtype="datetime64[ns, Asia/Kolkata]"
)

o.loc[is_utc, "created_at_ist"] = (
    pd.to_datetime(ts.loc[is_utc], utc=True)
    .dt.tz_convert("Asia/Kolkata")
)

o.loc[~is_utc, "created_at_ist"] = (
    pd.to_datetime(ts.loc[~is_utc], format="mixed")
    .dt.tz_localize("Asia/Kolkata")
)

if o["created_at_ist"].isna().any():
    raise ValueError("Timestamp conversion failed. Inspect raw timestamps.")

utc_rows = int(is_utc.sum())
naive_rows = int((~is_utc).sum())

# ---------- 5. AUDIT REPEATED IDS ----------
# Refund IDs ending in -R are separate refund events.
# Compare the other records on every business field.
compare_fields = [
    "customer_id", "store_id", "rider_id", "city",
    "created_at_ist", "status", "gmv", "discount",
    "delivery_fee", "promo_code", "promised_minutes",
    "delivered_minutes", "is_test"
]

conflicts = []

for oid, g in o.groupby("order_id", sort=False):
    if len(g) <= 1:
        continue

    different = [
        col for col in compare_fields
        if g[col].nunique(dropna=False) > 1
    ]

    if different:
        conflicts.append({
            "order_id": oid,
            "rows": len(g),
            "different_fields": ", ".join(different)
        })

if conflicts:
    pd.DataFrame(conflicts).to_csv(
        OUT / "duplicate_conflicts.csv", index=False
    )
    raise ValueError(
        f"{len(conflicts)} IDs have conflicting business fields. "
        "See data/processed/duplicate_conflicts.csv. "
        "No cleaned datasets were written."
    )

# ---------- 6. KEEP ONE CANONICAL ROW PER ID ----------
# Prefer app over legacy_pos when the business fields agree.
o["_source_priority"] = o["source_system"].map({
    "app": 0,
    "legacy_pos": 1
}).fillna(2)

o = o.sort_values(
    ["_source_priority"], kind="stable"
)

duplicate_ids_removed = int(o.duplicated("order_id").sum())
o = o.drop_duplicates("order_id", keep="first").copy()
o = o.drop(columns="_source_priority")

if o["order_id"].duplicated().any():
    raise ValueError("Duplicate IDs remain after canonicalization.")

# ---------- 7. SPLIT REFUNDS AND ORDERS ----------
refunds = o[o["status"].eq("REFUNDED")].copy()
non_refunds = o[~o["status"].eq("REFUNDED")].copy()

# Delivered orders, excluding tests
delivered = non_refunds[
    non_refunds["status"].eq("DELIVERED")
    & ~non_refunds["is_test"].astype(bool)
].copy()

# Full cleaned event table, excluding tests but retaining refunds
clean_events = o[~o["is_test"].astype(bool)].copy()

# ---------- 8. ADD ANALYSIS FEATURES ----------
for df in [clean_events, delivered, refunds]:
    df["order_date"] = df["created_at_ist"].dt.strftime("%Y-%m-%d")
    df["hour"] = df["created_at_ist"].dt.hour
    df["is_night"] = df["hour"].between(0, 3)
    df["week_start"] = (
        df["created_at_ist"].dt.normalize()
        - pd.to_timedelta(df["created_at_ist"].dt.day_of_week, unit="D")
    ).dt.strftime("%Y-%m-%d")

# ---------- 9. SAVE OUTPUTS ----------
clean_events.to_csv(OUT / "clean_events.csv", index=False)
delivered.to_csv(OUT / "delivered_orders.csv", index=False)
refunds.to_csv(OUT / "refunds.csv", index=False)

# ---------- 10. SAVE DATA QUALITY AUDIT ----------
audit = {
    "raw_rows": raw_rows,
    "raw_unique_order_ids": raw_unique_ids,
    "raw_exact_duplicate_rows": raw_exact_duplicates,
    "rows_after_exact_deduplication": after_exact_dedup,
    "duplicate_id_rows_removed_after_exact_dedup": duplicate_ids_removed,
    "canonical_rows_before_test_exclusion": len(o),
    "utc_timestamp_rows": utc_rows,
    "naive_timestamp_rows_assumed_ist": naive_rows,
    "refund_rows_after_deduplication": len(refunds),
    "test_rows_excluded": int(o["is_test"].astype(bool).sum()),
    "clean_events_rows": len(clean_events),
    "delivered_non_test_orders": len(delivered),
    "distinct_cities": sorted(clean_events["city"].unique().tolist()),
    "timestamp_assumption": (
        "Z timestamps converted from UTC to Asia/Kolkata; "
        "timezone-naive app timestamps assumed to be IST."
    ),
    "deduplication_rule": (
        "Exact duplicate rows removed first. Remaining IDs were "
        "checked across business fields; app preferred over legacy_pos."
    )
}

with open(OUT / "data_quality_audit.json", "w", encoding="utf-8") as f:
    json.dump(audit, f, indent=2)

print("\n========== CLEANING COMPLETE ==========")
for key, value in audit.items():
    print(f"{key}: {value}")

print(f"\nOutput folder: {OUT.resolve()}")
print("Created: clean_events.csv")
print("Created: delivered_orders.csv")
print("Created: refunds.csv")
print("Created: data_quality_audit.json")
