# Zippto Night Owl: Data Quality Report

## 1. Executive summary

The raw order dataset contained **340,249 rows** and
**336,547 unique order IDs**. Cleaning removed exact duplicate
rows, resolved repeated order IDs, standardised city names, and converted
timestamps to IST. Test orders were excluded from analytical datasets.

| Metric | Rows |
|---|---:|
| Raw input rows | 340,249 |
| Unique raw order IDs | 336,547 |
| Exact duplicate rows removed | 1,133 |
| Rows after exact deduplication | 339,116 |
| Additional repeated-ID rows resolved | 2,569 |
| Canonical rows before test exclusion | 336,547 |
| Test rows excluded | 0 |
| Clean event rows | 335,647 |
| Delivered, non-test orders | 316,981 |
| Refund records retained separately | 10,005 |

## 2. Data quality issues and resolutions

### Duplicate records

- The raw file contained 1,133 exact duplicate rows.
- These were removed first.
- After exact deduplication, 2,569 additional rows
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

- Raw timestamps ending in `Z`: 102,224.
- Raw timestamps without a timezone suffix: 238,025.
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
