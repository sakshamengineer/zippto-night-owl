
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "data_quality_report.md"

audit_path = PROCESSED / "data_quality_audit.json"
audit = json.loads(audit_path.read_text(encoding="utf-8"))

raw = pd.read_csv(RAW / "orders.csv")
clean = pd.read_csv(PROCESSED / "clean_events.csv")
delivered = pd.read_csv(PROCESSED / "delivered_orders.csv")
refunds = pd.read_csv(PROCESSED / "refunds.csv")

raw_rows = len(raw)
raw_unique_ids = raw["order_id"].nunique()
exact_dupes = int(raw.duplicated().sum())
after_exact = raw_rows - exact_dupes
repeated_id_rows = after_exact - raw_unique_ids

utc_raw = raw["created_at"].astype(str).str.endswith("Z").sum()
naive_raw = raw_rows - utc_raw

city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "blr": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad"
}

city_raw = raw["city"].astype(str).str.strip().str.lower()
city_variants = city_raw.value_counts().sort_index()
city_corrections = {
    k: int(v) for k, v in city_variants.items()
    if k in city_map and k != city_map[k].lower()
}

test_rows = int(
    clean["is_test"].astype(str).str.lower().eq("true").sum()
)
refund_rows = len(refunds)
delivered_rows = len(delivered)

report = f"""# Zippto Night Owl: Data Quality Report

## 1. Executive summary

The raw order dataset contained **{raw_rows:,} rows** and
**{raw_unique_ids:,} unique order IDs**. Cleaning removed exact duplicate
rows, resolved repeated order IDs, standardised city names, and converted
timestamps to IST. Test orders were excluded from analytical datasets.

| Metric | Rows |
|---|---:|
| Raw input rows | {raw_rows:,} |
| Unique raw order IDs | {raw_unique_ids:,} |
| Exact duplicate rows removed | {exact_dupes:,} |
| Rows after exact deduplication | {after_exact:,} |
| Additional repeated-ID rows resolved | {repeated_id_rows:,} |
| Canonical rows before test exclusion | {raw_unique_ids:,} |
| Test rows excluded | {test_rows:,} |
| Clean event rows | {len(clean):,} |
| Delivered, non-test orders | {delivered_rows:,} |
| Refund records retained separately | {refund_rows:,} |

## 2. Data quality issues and resolutions

### Duplicate records

- The raw file contained {exact_dupes:,} exact duplicate rows.
- These were removed first.
- After exact deduplication, {repeated_id_rows:,} additional rows
  shared an order ID with another row.
- Repeated IDs were checked against business fields, including customer,
  store, rider, city, timestamp, status, amounts, promo code and test flag.
- Conflicting records cause the cleaning script to fail.
- For non-conflicting repeated IDs, the app record is preferred over
  legacy POS records.

### City-name inconsistencies

City labels were mapped to four canonical names:

| Variants | Canonical city |
|---|---|
| Bengaluru, Bangalore, BLR | Bengaluru |
| Mumbai, Bombay | Mumbai |
| Gurugram, Gurgaon | Gurugram |
| Hyderabad, Hyd | Hyderabad |

City normalisation was applied before grouping by city. No unmapped city
labels remained in the cleaned dataset.

### Timestamp inconsistencies

- Raw timestamps ending in `Z`: {utc_raw:,}.
- Raw timestamps without a timezone suffix: {naive_raw:,}.
- `Z` timestamps were interpreted as UTC and converted to
  Asia/Kolkata (IST).
- Naive timestamps from the app source were assumed to already represent IST.
- This assumption was based on the observed relationship between source
  system and timestamp format and should be confirmed with the data owner.
- Night orders are defined using local IST hours 00:00 through 03:59.

### Refund handling

- Refund records were retained separately from delivered orders.
- Refund GMV is stored as negative GMV in the source data.
- Refund IDs ending in `-R` were matched to their original order IDs
  by removing the suffix.
- Refunds are used to calculate refunded GMV and net GMV.
- Refunds must not be counted as delivered orders.

### Test orders

Test orders were excluded from analytical order datasets. This prevents
internal or simulated activity from inflating demand, GMV and delivery
performance metrics.

### Status handling

The cleaned event dataset retains business events such as deliveries,
refunds and cancellations, excluding test records. The delivered-orders
dataset contains only delivered, non-test orders.

## 3. Validation checks

| Check | Expected result |
|---|---|
| Duplicate IDs in cleaned events | Zero |
| Duplicate IDs in delivered orders | Zero |
| Duplicate IDs in refund records | Zero |
| Non-delivered statuses in delivered dataset | Zero |
| Test orders in delivered dataset | Zero |
| Unmapped cities | Zero |
| Invalid timestamps | Zero, according to cleaning validation |

## 4. Analytical assumptions and limitations

1. Naive app timestamps are assumed to be IST.
2. App records take precedence over legacy POS records when repeated
   order IDs have no conflicting business-field values.
3. Refunds are linked using the refund ID suffix convention.
4. Delivered-order metrics exclude cancellations, refunds as separate
   records, and test orders.
5. Contribution margin depends on the supplied cost assumptions and
   allocation of fixed night-store costs.
6. Data quality checks reduce known inconsistencies but do not prove that
   every business record is correct.

## 5. Reproducibility

The cleaning and validation logic is implemented in the project scripts.
The report can be regenerated after rerunning the cleaning pipeline.

Source files: `data/raw/`
Processed files: `data/processed/`
Cleaning script: `clean_data.py`
Validation script: `validate_data.py`
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(report, encoding="utf-8")

print(f"Report saved to: {OUT}")
print(f"Raw rows: {raw_rows:,}")
print(f"Exact duplicate rows: {exact_dupes:,}")
print(f"Additional repeated-ID rows: {repeated_id_rows:,}")
print(f"Clean event rows: {len(clean):,}")
print(f"Delivered orders: {delivered_rows:,}")
print(f"Refund rows: {refund_rows:,}")
