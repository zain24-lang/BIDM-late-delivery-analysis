USE olistDW;
GO
SET NOCOUNT ON;
GO

IF OBJECT_ID('dbo.Fact_Sales_backup','U') IS NULL
    SELECT * INTO dbo.Fact_Sales_backup FROM dbo.Fact_Sales;
GO

IF COL_LENGTH('dbo.Fact_Sales','review_score') IS NOT NULL
BEGIN
    IF OBJECT_ID('dbo.Order_Review','U') IS NOT NULL
        DROP TABLE dbo.Order_Review;

    EXEC('SELECT order_id, MAX(review_score) AS review_score INTO dbo.Order_Review FROM dbo.Fact_Sales GROUP BY order_id');
END
ELSE
BEGIN
    IF OBJECT_ID('dbo.Order_Review','U') IS NULL
        SELECT TOP 0 order_id, CAST(NULL AS INT) AS review_score
        INTO dbo.Order_Review
        FROM dbo.Fact_Sales;
END
GO

IF OBJECT_ID('dbo.vw_Order_Grain','V') IS NOT NULL
    DROP VIEW dbo.vw_Order_Grain;
GO

CREATE VIEW dbo.vw_Order_Grain AS
SELECT
    f.order_id,
    SUM(f.price)          AS order_price,
    SUM(f.freight_value)  AS order_freight,
    COUNT(*)              AS item_count,
    MAX(f.is_late)        AS is_late,
    MAX(f.is_delivered)   AS is_delivered,
    MAX(f.order_status)   AS order_status,
    MAX(r.review_score)   AS review_score,
    MAX(f.payment_type)   AS payment_type,
    MAX(f.delivery_days)  AS delivery_days,
    MAX(f.delay_days)     AS delay_days,
    MAX(f.customer_key)   AS customer_key,
    MAX(f.seller_key)     AS seller_key,
    MAX(f.location_key)   AS location_key,
    MAX(f.date_key)       AS date_key
FROM dbo.Fact_Sales AS f
LEFT JOIN dbo.Order_Review AS r ON r.order_id = f.order_id
GROUP BY f.order_id;
GO

SELECT
    COUNT(*)                                                     AS orders,
    CAST(SUM(CASE WHEN is_late IS NOT NULL THEN 1 ELSE 0 END) AS INT) AS delivered_orders,
    CAST(SUM(is_late) AS INT)                                    AS late_orders,
    CAST(100.0 * SUM(is_late)
         / NULLIF(SUM(CASE WHEN is_late IS NOT NULL THEN 1 ELSE 0 END), 0)
         AS DECIMAL(5,2))                                        AS late_rate_pct
FROM dbo.vw_Order_Grain;
GO

IF COL_LENGTH('dbo.Fact_Sales','review_score') IS NOT NULL
    ALTER TABLE dbo.Fact_Sales DROP COLUMN review_score;
GO

SELECT
    (SELECT COUNT(*) FROM dbo.Fact_Sales)                                 AS fact_rows,
    (SELECT COUNT(*) FROM dbo.vw_Order_Grain)                             AS view_orders,
    (SELECT COUNT(*) FROM dbo.Order_Review)                               AS review_rows,
    (SELECT CAST(SUM(price) AS DECIMAL(14,2)) FROM dbo.Fact_Sales)        AS fact_total_price,
    (SELECT CAST(SUM(order_price) AS DECIMAL(14,2)) FROM dbo.vw_Order_Grain) AS view_total_price,
    CASE WHEN COL_LENGTH('dbo.Fact_Sales','review_score') IS NULL
         THEN 'dropped' ELSE 'still there' END                            AS review_score_status;
GO
