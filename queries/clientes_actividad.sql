-- ============================================================
-- clientes_actividad.sql
-- Grano: un cliente real (customer_unique_id).
-- KPIs: pedidos por cliente, revenue, ticket medio, año de primera compra.
--
-- Columnas esperadas:
--   customer_unique_id, customer_state, first_purchase_date,
--   last_purchase_date, first_purchase_year, orders, revenue,
--   average_ticket
--
-- Notas de grano:
--   * customer_id es "un cliente por pedido"; la persona real es
--     customer_unique_id. Agrupar SIEMPRE por customer_unique_id.
--   * order_items se agrega primero por order_id antes de unir.
--   * revenue = price + freight_value (igual que productos y vendedores).
--   * customer_state = estado de su último pedido (un cliente puede cambiar).
--   * first_purchase_year sirve para el filtro de año del dashboard.
--   * Requiere MySQL 8+ (WITH y ROW_NUMBER).
-- ============================================================

WITH orders_by_customer AS (
    -- Paso 1: una fila por pedido, con su cliente real y su revenue.
    SELECT
        c.customer_unique_id,
        c.customer_state,
        o.order_id,
        o.order_purchase_timestamp,
        COALESCE(i.revenue, 0) AS revenue,
        ROW_NUMBER() OVER (
            PARTITION BY c.customer_unique_id
            ORDER BY o.order_purchase_timestamp DESC, o.order_id DESC
        ) AS order_rank_desc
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
)
-- Paso 2: una fila por cliente real.
SELECT
    customer_unique_id,
    MAX(CASE WHEN order_rank_desc = 1 THEN customer_state END) AS customer_state,
    MIN(order_purchase_timestamp) AS first_purchase_date,
    MAX(order_purchase_timestamp) AS last_purchase_date,
    YEAR(MIN(order_purchase_timestamp)) AS first_purchase_year,
    COUNT(*) AS orders,
    ROUND(SUM(revenue), 2) AS revenue,
    ROUND(SUM(revenue) / COUNT(*), 2) AS average_ticket
FROM orders_by_customer
GROUP BY customer_unique_id
ORDER BY revenue DESC, customer_unique_id;

-- ------------------------------------------------------------
-- Comprobaciones en MySQL (ejecutar aparte, no forman parte del ETL):
--
-- 1) Filas vs claves distintas (COUNT(*) vs COUNT(DISTINCT key)):
--    SELECT
--        COUNT(*) AS filas,
--        COUNT(DISTINCT customer_unique_id) AS claves_distintas,
--        COUNT(*) - COUNT(DISTINCT customer_unique_id) AS duplicados
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q;
--    Esperado: filas = 96096 (clientes reales) y duplicados = 0.
--
-- 2) Detalle de las claves duplicadas:
--    SELECT customer_unique_id, COUNT(*) AS n
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q
--    GROUP BY customer_unique_id
--    HAVING n > 1;
--
-- 3) Cuadre de pedidos y revenue (no se infla):
--    SELECT SUM(orders) AS pedidos, SUM(revenue) AS revenue_query
--    FROM ( <consulta sin ORDER BY> ) AS q;
--    Esperado: pedidos = 99441 y revenue_query = SUM(price + freight_value)
--    de order_items.
-- ------------------------------------------------------------
