-- ============================================================
-- entregas_retrasos.sql
-- Grano: un pedido (order_id).
-- KPIs: revenue, nº de pedidos, ticket medio, % con retraso, nota media.
-- Es la fuente de los 5 KPIs del dashboard (ver README, Grain & KPIs).
--
-- Columnas esperadas:
--   order_id, customer_unique_id, customer_city, customer_state,
--   purchase_date, year, month, order_status, revenue, estimated_delivery_date,
--   delivered_date, delivery_days, is_late, review_score
--
-- Notas de grano:
--   * Parte de orders (1 fila = 1 pedido).
--   * order_items y order_reviews se agregan primero por order_id.
--   * revenue = price + freight_value; pedidos sin artículos -> 0.
--   * is_late = 1 si DATE(order_delivered_customer_date)
--     > DATE(order_estimated_delivery_date); 0 si llegó a tiempo;
--     NULL si no se entregó.
--   * review_score = media de las reseñas del pedido (1-5).
--   * year, month y customer_state sirven para los filtros del dashboard.
--   * customer_city (1 por cliente, sin duplicar) sirve para el top de ciudades.
-- ============================================================

SELECT
    o.order_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    o.order_purchase_timestamp AS purchase_date,
    YEAR(o.order_purchase_timestamp) AS year,
    MONTH(o.order_purchase_timestamp) AS month,
    o.order_status,
    ROUND(COALESCE(i.revenue, 0), 2) AS revenue,
    DATE(o.order_estimated_delivery_date) AS estimated_delivery_date,
    DATE(o.order_delivered_customer_date) AS delivered_date,
    DATEDIFF(o.order_delivered_customer_date, o.order_purchase_timestamp) AS delivery_days,
    CASE
        WHEN o.order_delivered_customer_date IS NULL THEN NULL
        WHEN DATE(o.order_delivered_customer_date)
             > DATE(o.order_estimated_delivery_date) THEN 1
        ELSE 0
    END AS is_late,
    ROUND(r.review_score, 2) AS review_score
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN (
    SELECT
        order_id,
        SUM(price + freight_value) AS revenue
    FROM order_items
    GROUP BY order_id
) AS i ON i.order_id = o.order_id
LEFT JOIN (
    SELECT
        order_id,
        AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
) AS r ON r.order_id = o.order_id
ORDER BY o.order_purchase_timestamp, o.order_id;

-- ------------------------------------------------------------
-- Comprobaciones en MySQL (ejecutar aparte, no forman parte del ETL):
--
-- 1) Filas vs claves distintas (COUNT(*) vs COUNT(DISTINCT key)):
--    SELECT
--        COUNT(*) AS filas,
--        COUNT(DISTINCT order_id) AS claves_distintas,
--        COUNT(*) - COUNT(DISTINCT order_id) AS duplicados
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q;
--    Esperado: filas = 99441 (= orders) y duplicados = 0.
--
-- 2) Detalle de las claves duplicadas:
--    SELECT order_id, COUNT(*) AS n
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q
--    GROUP BY order_id
--    HAVING n > 1;
--
-- 3) Cuadre de revenue (no se infla):
--    SELECT
--        (SELECT SUM(revenue) FROM ( <consulta sin ORDER BY> ) AS q) AS revenue_query,
--        (SELECT SUM(price + freight_value) FROM order_items) AS revenue_items,
--        (SELECT SUM(payment_value) FROM order_payments) AS revenue_payments;
--    Esperado: revenue_query = revenue_items.
-- ------------------------------------------------------------
