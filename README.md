
# Zippto Night Owl 🌙
### Night-Time Grocery Delivery: Data Analysis, Experiment Evaluation & Unit Economics

## Overview

Zippto Night Owl is a data analytics project investigating the performance of a midnight-to-4 AM grocery delivery service launched across four cities.

The analysis evaluates customer demand, delivery performance, refunds, contribution margin, and the impact of a free-delivery experiment. The objective is to determine whether the service should expand, which cities offer the strongest opportunities, and whether free delivery creates sustainable incremental value.

**Business decision:** Should Zippto expand night delivery and continue offering free delivery?

## Business Objectives

- Measure delivered-order volume and net GMV since launch.
- Compare night-time and daytime AOV, on-time delivery, and refund rates.
- Calculate contribution margin by city and hour band.
- Evaluate customer repeat behaviour.
- Measure the impact of free delivery against a control group.
- Identify data-quality problems before drawing business conclusions.
- Recommend operational changes using financial and experimental evidence.

## Tech Stack

- **Python:** Data cleaning, validation, statistical analysis
- **Pandas & NumPy:** Data manipulation
- **DuckDB & SQL:** Analytical queries and business metrics
- **SciPy / Statsmodels:** Statistical testing
- **Matplotlib, Seaborn & Plotly:** Visualisation
- **Streamlit:** Interactive dashboard
- **Jupyter Notebook:** Exploratory analysis

## Project Structure

```text
zippto-night-owl/
├── data/
│   ├── raw/                  # Original challenge datasets
│   └── processed/            # Cleaned analytical datasets
├── reports/
│   ├── data_quality_report.md
│   └── cfo_memo.md
├── clean_data.py             # Cleaning and deduplication
├── validate_data.py          # Data validation checks
├── data_quality_report.py    # Quality report generation
├── analysis.sql               # Business analysis queries
├── run_sql.py                 # Execute SQL analysis
├── experiment_analysis.py    # Experiment evaluation
├── hourly_economics.py       # Contribution-margin analysis
├── app.py                     # Streamlit dashboard
├── requirements.txt
└── README.md
```

*The structure above reflects the current workflow; update filenames if your local project differs.*

## Data Quality & Cleaning

The raw dataset contained **340,249 order rows** and required multiple cleaning steps before analysis.

| Data-quality check | Result |
|---|---:|
| Raw order rows | 340,249 |
| Unique raw order IDs | 336,547 |
| Exact duplicate rows removed | 1,133 |
| Additional repeated-ID rows resolved | 2,569 |
| Clean event rows | 335,647 |
| Delivered, non-test orders | 316,981 |
| Refund rows retained separately | 10,005 |
| Raw UTC-stamped rows | 102,224 |
| Raw timestamps without timezone | 238,025 |

### Cleaning methodology

1. Removed exact duplicate rows.
2. Standardised city names and spelling variations into four canonical cities.
3. Converted UTC timestamps to Indian Standard Time (IST).
4. Treated timestamps without timezone markers as IST, based on the source-system pattern.
5. Compared repeated order IDs across business fields and retained the preferred app record when records matched.
6. Separated refunds from delivered orders and excluded test orders from the primary business metrics.
7. Validated timestamps, statuses, city mappings, duplicate IDs, and test-order exclusion.

**Important:** The timezone treatment is an explicit assumption based on source-system patterns. See the data-quality report for the audit trail.

## Key Findings

The night-delivery launch date is **28 September 2026**. Unless otherwise stated, business metrics below cover the period from launch through the last available order date.

| Metric | Result |
|---|---:|
| Delivered orders across the full dataset | 316,981 |
| Delivered orders since launch | 173,726 |
| Night share of delivered orders since launch | 16.89% |
| Night AOV | ₹475.08 |
| Day AOV | ₹575.30 |
| Night on-time delivery rate | 80.31% |
| Day on-time delivery rate | 66.58% |
| Night refund rate | 2.72% |
| Day refund rate | 1.81% |

### Net GMV by city since launch

| Rank | City | Net GMV |
|---:|---|---:|
| 1 | Bengaluru | ₹32,123,771.74 |
| 2 | Mumbai | ₹29,164,027.49 |
| 3 | Gurugram | ₹17,017,372.66 |
| 4 | Hyderabad | ₹16,815,852.52 |

Net GMV is gross merchandise value less matched refunded GMV.

### Estimated contribution margin per night order

| City | Contribution per night order |
|---|---:|
| Bengaluru | -₹4.69 |
| Mumbai | -₹12.34 |
| Gurugram | -₹53.49 |
| Hyderabad | -₹54.67 |

The estimates incorporate goods-margin assumptions, discounts, delivery fees, rider costs, packaging costs, refunds, and allocated fixed night-store costs. All four cities have negative estimated night contribution after fixed-cost allocation, despite positive daytime contribution of approximately ₹95–₹96 per order.

## Free-Delivery Experiment

The experiment compares assigned users in the free-delivery treatment and control groups.

| Metric | Control | Free delivery |
|---|---:|---:|
| Assigned users | 20,902 | 21,098 |
| Night orders per assigned user | 0.6501 | 0.7467 |
| Night AOV | ₹474.54 | ₹475.54 |

### Results

- **Night-order frequency:** +14.85% relative lift; 95% confidence interval for the absolute difference is 0.0670–0.1262 orders per assigned user; p < 0.001.
- **Total-order frequency:** +3.17% relative lift; p = 0.000115.
- **Night conversion:** +0.353 percentage points; not statistically significant (p = 0.377).
- **Weekly response:** The observed night-order lift declined over the experiment, reaching approximately zero in the final observed week.

The findings support increased order frequency among assigned users, but do not establish a significant conversion improvement or prove that free delivery is profitable. The declining weekly lift warrants further testing.

## Interactive Dashboard

The Streamlit dashboard supports exploration of:

- City and date-range filters
- Night versus daytime performance
- Delivered orders, GMV, AOV, and refund rates
- Contribution margin and hourly demand
- Delivery reliability
- Repeat behaviour
- Experiment-group performance
- Filtered data export

### Run locally

```bash
python -m venv .venv
```

Activate the environment on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the dashboard from the project root:

```bash
streamlit run app.py
```

Run the cleaning and validation pipeline before analysis when working from fresh raw data:

```bash
python clean_data.py
python validate_data.py
python run_sql.py
python experiment_analysis.py
```

Some analysis scripts depend on the processed datasets being generated first. Follow the script dependencies in the repository.

## Recommendations

1. Avoid a blanket expansion of night delivery while estimated contribution margins remain negative.
2. Prioritise Bengaluru and Mumbai for targeted operating experiments.
3. Investigate store utilisation, rider costs, basket size, and night demand in Gurugram and Hyderabad.
4. Test minimum-basket thresholds and targeted promotions against free delivery.
5. Evaluate incremental contribution, customer experience, and repeat behaviour before scaling.

## Deliverables

- **Data-quality report:** `reports/data_quality_report.md`
- **CFO decision memo:** `reports/cfo_memo.md`
- **SQL analysis:** `analysis.sql`
- **Interactive dashboard:** `app.py`
- **Experiment analysis:** `experiment_analysis.py`

## Limitations

- Timezone interpretation relies on the source-system timestamp convention.
- Contribution margin depends on the supplied cost assumptions and fixed-cost allocation methodology.
- Experiment conclusions depend on valid random assignment, exposure, and analysis windows.
- The observed decline in treatment lift is consistent with a novelty effect but does not establish its cause.
- Results describe the supplied dataset and should not be treated as audited financial statements.

## Author

**Saksham Gupta**  
B.Tech, Artificial Intelligence & Machine Learning

GitHub: [sakshamengineer](https://github.com/sakshamengineer)  
LinkedIn: [Saksham Gupta](https://www.linkedin.com/in/sakshamgupta06/)
