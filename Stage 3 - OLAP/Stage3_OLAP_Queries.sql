USE olistDW;
GO

SELECT
    COUNT(*)                                AS fact_rows,
    COUNT(DISTINCT order_id)                AS orders,
    CAST(SUM(price)         AS DECIMAL(14,2)) AS sum_price,
    CAST(SUM(freight_value) AS DECIMAL(14,2)) AS sum_freight
FROM dbo.Fact_Sales;
GO

SELECT
    COALESCE(CAST(d.year AS VARCHAR(4)), 'TOTAL') AS year_label,
    CAST(SUM(f.price) AS DECIMAL(14,2))           AS revenue,
    COUNT(DISTINCT f.order_id)                    AS orders,
    COUNT(*)                                      AS items
FROM dbo.Fact_Sales AS f
JOIN dbo.Dim_Date   AS d ON d.date_key = f.date_key
GROUP BY ROLLUP(d.year)
ORDER BY GROUPING(d.year), d.year;
GO

SELECT
    CASE WHEN GROUPING(d.month) = 0         THEN '3-Month'
         WHEN GROUPING(d.quarter_label) = 0 THEN '2-Quarter'
         WHEN GROUPING(d.year) = 0          THEN '1-Year'
         ELSE '0-Total' END                                     AS level_name,
    COALESCE(CAST(d.year AS VARCHAR(4)), 'ALL')                 AS year,
    COALESCE(CAST(d.quarter_label AS VARCHAR(10)), 'ALL')       AS quarter,
    COALESCE(CASE WHEN GROUPING(d.month) = 0 THEN MAX(d.month_name) END, 'ALL') AS month_name,
    CAST(SUM(f.price) AS DECIMAL(14,2))                         AS revenue,
    COUNT(DISTINCT f.order_id)                                  AS orders
FROM dbo.Fact_Sales AS f
JOIN dbo.Dim_Date   AS d ON d.date_key = f.date_key
GROUP BY ROLLUP(d.year, d.quarter_label, d.month)
ORDER BY GROUPING(d.year), d.year,
         GROUPING(d.quarter_label), d.quarter_label,
         GROUPING(d.month), d.month;
GO

SELECT
    COALESCE(p.category_name, 'TOTAL')   AS category_name,
    CAST(SUM(f.price) AS DECIMAL(14,2))  AS revenue,
    COUNT(DISTINCT f.order_id)           AS orders,
    COUNT(*)                             AS items
FROM dbo.Fact_Sales  AS f
JOIN dbo.Dim_Product AS p ON p.product_key = f.product_key
GROUP BY ROLLUP(p.category_name)
ORDER BY GROUPING(p.category_name), revenue DESC;
GO

DECLARE @cat VARCHAR(120) = 'health_beauty';

SELECT TOP (10)
    p.product_id,
    CAST(SUM(f.price) AS DECIMAL(14,2)) AS revenue,
    COUNT(*)                            AS items,
    CAST(100.0 * SUM(f.price) / SUM(SUM(f.price)) OVER () AS DECIMAL(5,2)) AS pct_of_category
FROM dbo.Fact_Sales  AS f
JOIN dbo.Dim_Product AS p ON p.product_key = f.product_key
WHERE p.category_name = @cat
GROUP BY p.product_id
ORDER BY revenue DESC;
GO

WITH ord AS (
    SELECT order_id,
           MAX(location_key) AS location_key,
           MAX(is_late)      AS is_late
    FROM dbo.Fact_Sales
    GROUP BY order_id
),
geo AS (
    SELECT o.order_id,
           o.is_late,
           l.state,
           CASE l.state
                WHEN 'AC' THEN 'North'        WHEN 'AP' THEN 'North'
                WHEN 'AM' THEN 'North'        WHEN 'PA' THEN 'North'
                WHEN 'RO' THEN 'North'        WHEN 'RR' THEN 'North'
                WHEN 'TO' THEN 'North'
                WHEN 'AL' THEN 'Northeast'    WHEN 'BA' THEN 'Northeast'
                WHEN 'CE' THEN 'Northeast'    WHEN 'MA' THEN 'Northeast'
                WHEN 'PB' THEN 'Northeast'    WHEN 'PE' THEN 'Northeast'
                WHEN 'PI' THEN 'Northeast'    WHEN 'RN' THEN 'Northeast'
                WHEN 'SE' THEN 'Northeast'
                WHEN 'DF' THEN 'Central-West' WHEN 'GO' THEN 'Central-West'
                WHEN 'MT' THEN 'Central-West' WHEN 'MS' THEN 'Central-West'
                WHEN 'ES' THEN 'Southeast'    WHEN 'MG' THEN 'Southeast'
                WHEN 'RJ' THEN 'Southeast'    WHEN 'SP' THEN 'Southeast'
                WHEN 'PR' THEN 'South'        WHEN 'RS' THEN 'South'
                WHEN 'SC' THEN 'South'
                ELSE 'Unknown'
           END AS region
    FROM ord AS o
    JOIN dbo.Dim_Location AS l ON l.location_key = o.location_key
    WHERE o.is_late IS NOT NULL
)
SELECT
    CASE WHEN GROUPING(region) = 1 THEN 'ALL' ELSE region END AS region_name,
    CASE WHEN GROUPING(region) = 1 THEN 'grand total'
         WHEN GROUPING(state)  = 1 THEN 'region total'
         ELSE state END                                        AS state_name,
    COUNT(*)                                               AS orders,
    CAST(SUM(is_late) AS INT)                              AS late_orders,
    CAST(100.0 * SUM(is_late) / COUNT(*) AS DECIMAL(5,2))  AS late_rate_pct
FROM geo
GROUP BY GROUPING SETS ((region, state), (region), ())
ORDER BY GROUPING(region), region, GROUPING(state), state;
GO

SELECT TOP (12)
    p.category_name,
    COUNT(DISTINCT f.order_id)                                  AS orders,
    COUNT(DISTINCT CASE WHEN f.is_late = 1 THEN f.order_id END) AS late_orders,
    CAST(100.0 * COUNT(DISTINCT CASE WHEN f.is_late = 1 THEN f.order_id END)
               / COUNT(DISTINCT f.order_id) AS DECIMAL(5,2))    AS late_rate_pct
FROM dbo.Fact_Sales  AS f
JOIN dbo.Dim_Product AS p ON p.product_key = f.product_key
WHERE f.is_late IS NOT NULL
GROUP BY p.category_name
HAVING COUNT(DISTINCT f.order_id) >= 200
ORDER BY late_rate_pct DESC;
GO

WITH ord AS (
    SELECT f.order_id,
           MAX(f.order_status) AS order_status,
           MAX(v.review_score) AS review_score,
           SUM(f.price)        AS revenue,
           COUNT(*)            AS items
    FROM dbo.Fact_Sales     AS f
    JOIN dbo.vw_Order_Grain AS v ON v.order_id = f.order_id
    GROUP BY f.order_id
)
SELECT
    order_status,
    COUNT(*)                                                            AS orders,
    SUM(items)                                                          AS items,
    CAST(SUM(revenue) AS DECIMAL(14,2))                                 AS revenue,
    CAST(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER () AS DECIMAL(5,2)) AS pct_of_revenue,
    CAST(AVG(review_score) AS DECIMAL(4,2))                             AS avg_review
FROM ord
GROUP BY order_status
ORDER BY revenue DESC;
GO

SELECT
    d.year,
    d.quarter_label     AS quarter,
    l.state,
    p.category_name,
    COUNT(DISTINCT f.order_id)          AS orders,
    CAST(SUM(f.price) AS DECIMAL(14,2)) AS revenue,
    CAST(100.0 * COUNT(DISTINCT CASE WHEN f.is_late = 1 THEN f.order_id END)
               / NULLIF(COUNT(DISTINCT CASE WHEN f.is_late IS NOT NULL THEN f.order_id END), 0)
         AS DECIMAL(5,2))               AS late_rate_pct
FROM dbo.Fact_Sales   AS f
JOIN dbo.Dim_Date     AS d ON d.date_key     = f.date_key
JOIN dbo.Dim_Product  AS p ON p.product_key  = f.product_key
JOIN dbo.Dim_Location AS l ON l.location_key = f.location_key
WHERE d.year = 2018
  AND d.month BETWEEN 1 AND 6
  AND p.category_name IN ('health_beauty', 'watches_gifts', 'bed_bath_table', 'sports_leisure')
  AND l.state IN ('SP', 'RJ', 'MG')
GROUP BY d.year, d.quarter_label, l.state, p.category_name
ORDER BY revenue DESC;
GO

WITH top_cat AS (
    SELECT TOP (10) p.category_name
    FROM dbo.Fact_Sales  AS f
    JOIN dbo.Dim_Date    AS d ON d.date_key    = f.date_key
    JOIN dbo.Dim_Product AS p ON p.product_key = f.product_key
    WHERE d.year = 2017
    GROUP BY p.category_name
    ORDER BY SUM(f.price) DESC
),
src AS (
    SELECT p.category_name, d.month, f.price
    FROM dbo.Fact_Sales  AS f
    JOIN dbo.Dim_Date    AS d ON d.date_key    = f.date_key
    JOIN dbo.Dim_Product AS p ON p.product_key = f.product_key
    JOIN top_cat         AS c ON c.category_name = p.category_name
    WHERE d.year = 2017
)
SELECT
    category_name,
    CAST([1]  AS DECIMAL(12,0)) AS Jan,
    CAST([2]  AS DECIMAL(12,0)) AS Feb,
    CAST([3]  AS DECIMAL(12,0)) AS Mar,
    CAST([4]  AS DECIMAL(12,0)) AS Apr,
    CAST([5]  AS DECIMAL(12,0)) AS May,
    CAST([6]  AS DECIMAL(12,0)) AS Jun,
    CAST([7]  AS DECIMAL(12,0)) AS Jul,
    CAST([8]  AS DECIMAL(12,0)) AS Aug,
    CAST([9]  AS DECIMAL(12,0)) AS Sep,
    CAST([10] AS DECIMAL(12,0)) AS Oct,
    CAST([11] AS DECIMAL(12,0)) AS Nov,
    CAST([12] AS DECIMAL(12,0)) AS Dec
FROM src
PIVOT (
    SUM(price) FOR month IN ([1],[2],[3],[4],[5],[6],[7],[8],[9],[10],[11],[12])
) AS pvt
ORDER BY ISNULL([1],0)+ISNULL([2],0)+ISNULL([3],0)+ISNULL([4],0)+ISNULL([5],0)+ISNULL([6],0)+ISNULL([7],0)+ISNULL([8],0)+ISNULL([9],0)+ISNULL([10],0)+ISNULL([11],0)+ISNULL([12],0) DESC;
GO

SELECT
    CASE WHEN GROUPING(f.payment_type) = 1 THEN 'ALL'
         ELSE f.payment_type END                            AS payment_type_label,
    CASE WHEN GROUPING(f.is_delivered) = 1 THEN 'ALL'
         WHEN f.is_delivered = 1           THEN 'Delivered'
         ELSE 'Not delivered' END                           AS delivery_label,
    COUNT(DISTINCT f.order_id)                              AS orders,
    CAST(SUM(f.price) AS DECIMAL(14,2))                     AS revenue
FROM dbo.Fact_Sales AS f
GROUP BY CUBE(f.payment_type, f.is_delivered)
ORDER BY GROUPING(f.payment_type), f.payment_type,
         GROUPING(f.is_delivered), f.is_delivered;
GO

WITH months AS (
    SELECT year, month
    FROM dbo.Dim_Date
    WHERE year = 2017 OR (year = 2018 AND month <= 8)
    GROUP BY year, month
),
rev AS (
    SELECT d.year, d.month,
           SUM(f.price)               AS revenue,
           COUNT(DISTINCT f.order_id) AS orders
    FROM dbo.Fact_Sales AS f
    JOIN dbo.Dim_Date   AS d ON d.date_key = f.date_key
    GROUP BY d.year, d.month
)
SELECT
    m.year,
    m.month,
    CAST(COALESCE(r.revenue, 0) AS DECIMAL(14,2))                       AS revenue,
    COALESCE(r.orders, 0)                                              AS orders,
    CAST(SUM(COALESCE(r.revenue, 0))
         OVER (PARTITION BY m.year ORDER BY m.month) AS DECIMAL(14,2)) AS running_total_ytd,
    CAST(LAG(COALESCE(r.revenue, 0))
         OVER (ORDER BY m.year, m.month) AS DECIMAL(14,2))             AS prev_month,
    CAST(100.0 * (COALESCE(r.revenue, 0)
                  - LAG(COALESCE(r.revenue, 0)) OVER (ORDER BY m.year, m.month))
         / NULLIF(LAG(COALESCE(r.revenue, 0)) OVER (ORDER BY m.year, m.month), 0)
         AS DECIMAL(6,2))                                              AS mom_growth_pct,
    CAST(AVG(COALESCE(r.revenue, 0))
         OVER (ORDER BY m.year, m.month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
         AS DECIMAL(14,2))                                             AS moving_avg_3m
FROM months AS m
LEFT JOIN rev AS r ON r.year = m.year AND r.month = m.month
ORDER BY m.year, m.month;
GO

SELECT TOP (15)
    p.category_name,
    CAST(SUM(f.price) AS DECIMAL(14,2))                                    AS revenue,
    CAST(100.0 * SUM(f.price) / SUM(SUM(f.price)) OVER () AS DECIMAL(5,2)) AS pct_of_total,
    RANK() OVER (ORDER BY SUM(f.price) DESC)                               AS revenue_rank
FROM dbo.Fact_Sales  AS f
JOIN dbo.Dim_Product AS p ON p.product_key = f.product_key
GROUP BY p.category_name
ORDER BY revenue DESC;
GO

WITH base AS (
    SELECT
        p.category_name,
        f.price,
        CASE l.state
             WHEN 'AC' THEN 'North'        WHEN 'AP' THEN 'North'
             WHEN 'AM' THEN 'North'        WHEN 'PA' THEN 'North'
             WHEN 'RO' THEN 'North'        WHEN 'RR' THEN 'North'
             WHEN 'TO' THEN 'North'
             WHEN 'AL' THEN 'Northeast'    WHEN 'BA' THEN 'Northeast'
             WHEN 'CE' THEN 'Northeast'    WHEN 'MA' THEN 'Northeast'
             WHEN 'PB' THEN 'Northeast'    WHEN 'PE' THEN 'Northeast'
             WHEN 'PI' THEN 'Northeast'    WHEN 'RN' THEN 'Northeast'
             WHEN 'SE' THEN 'Northeast'
             WHEN 'DF' THEN 'Central-West' WHEN 'GO' THEN 'Central-West'
             WHEN 'MT' THEN 'Central-West' WHEN 'MS' THEN 'Central-West'
             WHEN 'ES' THEN 'Southeast'    WHEN 'MG' THEN 'Southeast'
             WHEN 'RJ' THEN 'Southeast'    WHEN 'SP' THEN 'Southeast'
             WHEN 'PR' THEN 'South'        WHEN 'RS' THEN 'South'
             WHEN 'SC' THEN 'South'
             ELSE 'Unknown'
        END AS region
    FROM dbo.Fact_Sales   AS f
    JOIN dbo.Dim_Product  AS p ON p.product_key  = f.product_key
    JOIN dbo.Dim_Location AS l ON l.location_key = f.location_key
),
reg_cat AS (
    SELECT region, category_name, SUM(price) AS revenue
    FROM base
    GROUP BY region, category_name
),
ranked AS (
    SELECT region, category_name, revenue,
           ROW_NUMBER() OVER (PARTITION BY region ORDER BY revenue DESC) AS rn
    FROM reg_cat
)
SELECT region, rn, category_name, CAST(revenue AS DECIMAL(14,2)) AS revenue
FROM ranked
WHERE rn <= 3
ORDER BY region, rn;
GO

-- =====================================================================
-- Q15 - Seller performance: late rate and average review score by seller
-- NEW in this revision. NOT EXECUTED against olistDW: the query is written
-- and reviewed, but its result has not been produced, so no seller-level
-- number is quoted in the report or the dashboards until it is run.
-- Expected result: at most 10 rows, one per seller with 50+ orders, with
-- orders, late_orders, late_rate_pct, avg_review_score and worst_rank.
-- Change the final ORDER BY to ASC to get the ten best sellers instead.
-- =====================================================================
WITH ord AS (
    SELECT order_id,
           MAX(seller_key)                 AS seller_key,
           MAX(is_late)                    AS is_late,
           MAX(CASE WHEN is_delivered = 1 THEN 1 ELSE 0 END) AS is_delivered
    FROM dbo.Fact_Sales
    GROUP BY order_id
),
seller_orders AS (
    SELECT o.order_id, s.seller_id, s.seller_state, o.is_late
    FROM ord AS o
    JOIN dbo.Dim_Seller AS s ON s.seller_key = o.seller_key
    WHERE o.is_late IS NOT NULL
),
seller_agg AS (
    SELECT seller_id,
           seller_state,
           COUNT(*)                                              AS orders,
           SUM(is_late)                                          AS late_orders,
           CAST(100.0 * SUM(is_late) / COUNT(*) AS DECIMAL(5,2)) AS late_rate_pct
    FROM seller_orders
    GROUP BY seller_id, seller_state
    HAVING COUNT(*) >= 50
),
seller_reviews AS (
    SELECT s.seller_id,
           CAST(AVG(1.0 * r.review_score) AS DECIMAL(3,2))        AS avg_review_score
    FROM seller_orders AS s
    JOIN dbo.Order_Review AS r ON r.order_id = s.order_id
    GROUP BY s.seller_id
)
SELECT TOP (10)
       a.seller_id, a.seller_state, a.orders, a.late_orders, a.late_rate_pct,
       v.avg_review_score,
       RANK() OVER (ORDER BY a.late_rate_pct DESC)                AS worst_rank
FROM seller_agg AS a
LEFT JOIN seller_reviews AS v ON v.seller_id = a.seller_id
ORDER BY a.late_rate_pct DESC, a.orders DESC;
GO
