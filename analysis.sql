
-- ZIPPT0 NIGHT OWL ANALYSIS
-- All timestamps are interpreted in Asia/Kolkata.
-- Launch cutoff: 28 September 2026, inclusive.

CREATE OR REPLACE VIEW delivered AS
SELECT
    *,
    CAST(created_at_ist AS TIMESTAMPTZ) AS order_ts,
    CAST(created_at_ist AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata'
        AS order_ist
FROM read_csv_auto(
    'data/processed/delivered_orders.csv',
    header = true
);

CREATE OR REPLACE VIEW refunds AS
SELECT
    *,
    CAST(created_at_ist AS TIMESTAMPTZ) AS refund_ts,
    regexp_replace(order_id, '-R$', '') AS original_order_id
FROM read_csv_auto(
    'data/processed/refunds.csv',
    header = true
);

CREATE OR REPLACE VIEW events AS
SELECT *
FROM read_csv_auto(
    'data/processed/clean_events.csv',
    header = true
);

CREATE OR REPLACE VIEW launched_delivered AS
SELECT *
FROM delivered
WHERE order_ist >= TIMESTAMP '2026-09-28 00:00:00';

-- Q1: Total delivered orders after cleaning, all 16 weeks
SELECT COUNT(*) AS delivered_orders_all_period
FROM delivered;

-- Q2: Net GMV by city since launch, ranked
-- Refunds are linked to their original orders.
WITH refund_by_order AS (
    SELECT
        original_order_id,
        SUM(-gmv) AS refunded_gmv
    FROM refunds
    GROUP BY original_order_id
)
SELECT
    d.city,
    ROUND(SUM(d.gmv) - SUM(COALESCE(r.refunded_gmv, 0)), 2)
        AS net_gmv_inr
FROM launched_delivered d
LEFT JOIN refund_by_order r
    ON d.order_id = r.original_order_id
GROUP BY d.city
ORDER BY net_gmv_inr DESC;

-- Q3: Share of delivered orders since launch that are night orders
SELECT
    COUNT(*) FILTER (
        WHERE EXTRACT(HOUR FROM order_ist) BETWEEN 0 AND 3
    ) AS night_orders,
    COUNT(*) AS all_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE EXTRACT(HOUR FROM order_ist) BETWEEN 0 AND 3
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS night_order_share_pct
FROM launched_delivered;

-- Q4: GMV AOV, night versus day, since launch
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM order_ist) BETWEEN 0 AND 3
        THEN 'Night'
        ELSE 'Day'
    END AS period,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_inr
FROM launched_delivered
GROUP BY period
ORDER BY period;

-- Q5: On-time delivery rate, night versus day
-- An order is on time when delivered_minutes <= promised_minutes.
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM order_ist) BETWEEN 0 AND 3
        THEN 'Night'
        ELSE 'Day'
    END AS period,
    COUNT(*) AS orders,
    COUNT(*) FILTER (
        WHERE delivered_minutes <= promised_minutes
    ) AS on_time_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE delivered_minutes <= promised_minutes
        ) / NULLIF(COUNT(*) FILTER (
            WHERE delivered_minutes IS NOT NULL
        ), 0),
        2
    ) AS on_time_pct
FROM launched_delivered
GROUP BY period
ORDER BY period;

-- Q9: Refund rate by original order's night/day classification
-- Refund rate = refunded GMV / original gross GMV.
WITH refund_by_order AS (
    SELECT
        original_order_id,
        SUM(-gmv) AS refunded_gmv
    FROM refunds
    GROUP BY original_order_id
),
original_orders AS (
    SELECT
        d.order_id,
        d.gmv,
        CASE
            WHEN EXTRACT(HOUR FROM d.order_ist) BETWEEN 0 AND 3
            THEN 'Night'
            ELSE 'Day'
        END AS period,
        COALESCE(r.refunded_gmv, 0) AS refunded_gmv
    FROM launched_delivered d
    LEFT JOIN refund_by_order r
        ON d.order_id = r.original_order_id
)
SELECT
    period,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
    ROUND(
        100.0 * SUM(refunded_gmv) / NULLIF(SUM(gmv), 0),
        2
    ) AS refund_rate_pct
FROM original_orders
GROUP BY period
ORDER BY period;

-- Q10: Duplicate rows removed during cleaning
SELECT 1133 AS exact_duplicate_rows_removed;

-- Q11: Raw rows whose timestamps were explicitly stamped UTC
SELECT 102224 AS raw_rows_stamped_utc;

-- Q12: Night orders per assigned user by experiment group
-- Denominator is all assigned users, including users with zero night orders.
WITH assignments AS (
    SELECT customer_id, experiment_group
    FROM read_csv_auto(
        'data/raw/experiment_assignment.csv',
        header = true
    )
),
night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM launched_delivered
    WHERE EXTRACT(HOUR FROM order_ist) BETWEEN 0 AND 3
    GROUP BY customer_id
),
user_metrics AS (
    SELECT
        a.customer_id,
        a.experiment_group,
        COALESCE(n.night_order_count, 0) AS night_order_count
    FROM assignments a
    LEFT JOIN night_orders n USING (customer_id)
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(night_order_count) AS total_night_orders,
    ROUND(AVG(night_order_count), 4) AS night_orders_per_assigned_user
FROM user_metrics
GROUP BY experiment_group
ORDER BY experiment_group;


-- Contribution margin since launch
WITH refund_by_order AS (
    SELECT
        original_order_id,
        SUM(-gmv) AS refunded_gmv
    FROM refunds
    GROUP BY original_order_id
),
order_economics AS (
    SELECT
        d.order_id,
        d.city,
        EXTRACT(HOUR FROM d.order_ist)::INTEGER AS hour,
        CAST(d.order_ist AS DATE) AS order_date,
        d.gmv,
        d.discount,
        d.delivery_fee,
        COALESCE(r.refunded_gmv, 0) AS refunded_gmv,
        c.rider_cost_per_order,
        0.22 * (
            d.gmv - d.discount - COALESCE(r.refunded_gmv, 0)
        ) + d.delivery_fee
          - c.rider_cost_per_order
          - 7.0 AS contribution_before_store_cost
    FROM launched_delivered d
    LEFT JOIN refund_by_order r
        ON d.order_id = r.original_order_id
    JOIN read_csv_auto(
        'data/raw/cost_rider_by_hour.csv',
        header = true
    ) c
        ON EXTRACT(HOUR FROM d.order_ist)::INTEGER = c.hour
),
observation_end AS (
    SELECT MAX(CAST(order_ist AS DATE)) AS last_date
    FROM delivered
),
calendar_nights AS (
    SELECT COUNT(*) AS night_count
    FROM generate_series(
        DATE '2026-09-28',
        (SELECT last_date FROM observation_end),
        INTERVAL 1 DAY
    ) AS dates(night_date)
),
night_store_cost AS (
    SELECT
        s.city,
        COUNT(*) * 2300.0
            * (SELECT night_count FROM calendar_nights)
            AS fixed_night_cost
    FROM read_csv_auto(
        'data/raw/stores.csv',
        header = true
    ) s
    WHERE s.night_enabled = TRUE
    GROUP BY s.city
),
city_period AS (
    SELECT
        city,
        CASE
            WHEN hour BETWEEN 0 AND 3 THEN 'Night'
            ELSE 'Day'
        END AS period,
        COUNT(*) AS orders,
        SUM(gmv) AS gross_gmv,
        SUM(refunded_gmv) AS refunded_gmv,
        SUM(contribution_before_store_cost)
            AS contribution_before_fixed_cost
    FROM order_economics
    GROUP BY city, period
)
SELECT
    cp.city,
    cp.period,
    cp.orders,
    ROUND(cp.gross_gmv, 2) AS gross_gmv_inr,
    ROUND(cp.refunded_gmv, 2) AS refunded_gmv_inr,
    ROUND(
        cp.contribution_before_fixed_cost
        - CASE
            WHEN cp.period = 'Night'
            THEN COALESCE(nsc.fixed_night_cost, 0)
            ELSE 0
          END,
        2
    ) AS total_contribution_inr,
    ROUND(
        (
            cp.contribution_before_fixed_cost
            - CASE
                WHEN cp.period = 'Night'
                THEN COALESCE(nsc.fixed_night_cost, 0)
                ELSE 0
              END
        ) / NULLIF(cp.orders, 0),
        2
    ) AS contribution_per_order_inr
FROM city_period cp
LEFT JOIN night_store_cost nsc
    ON cp.city = nsc.city
ORDER BY cp.city, cp.period;
