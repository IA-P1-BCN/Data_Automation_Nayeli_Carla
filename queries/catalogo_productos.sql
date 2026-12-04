-- ============================================================
-- catalogo_productos.sql
-- Grano: un producto (product_id).
-- KPIs: revenue, units sold, average price and average review score.
-- Categorías en inglés mediante categoria_traduccion.
--
-- Notas de grano:
--   * order_items se agrega primero por (order_id, product_id).
--   * order_reviews se agrega primero por order_id.
--   * La reseña es a nivel de pedido: se atribuye a cada producto del
--     pedido, no se repite por artículo (no infla el grano).
--   * No se une order_payments aquí: el revenue sale de order_items
--     (price + freight_value) y el ETL lo valida contra order_payments.
--   * No se filtra por order_status para que el revenue sea comparable
--     con el total de order_payments.
--   * El catálogo parte de productos con ventas. Si se quisieran incluir
--     productos sin ventas, habría que partir de products y hacer
--     LEFT JOIN con la subconsulta de métricas.
-- ============================================================

SELECT
    pm.product_id,
    COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
    pm.units_sold,
    ROUND(pm.revenue, 2) AS revenue,
    ROUND(pm.average_price, 2) AS average_price,
    ROUND(pm.average_review_score, 2) AS average_review_score
FROM (
    SELECT
        io.product_id,
        SUM(io.units) AS units_sold,
        SUM(io.price_total + io.freight_total) AS revenue,
        SUM(io.price_total) / NULLIF(SUM(io.units), 0) AS average_price,
        AVG(ro.review_score) AS average_review_score
    FROM (
        SELECT
            order_id,
            product_id,
            COUNT(*) AS units,
            SUM(price) AS price_total,
            SUM(freight_value) AS freight_total
        FROM order_items
        GROUP BY order_id, product_id
    ) AS io
    LEFT JOIN (
        SELECT
            order_id,
            AVG(review_score) AS review_score
        FROM order_reviews
        GROUP BY order_id
    ) AS ro ON ro.order_id = io.order_id
    GROUP BY io.product_id
) AS pm
LEFT JOIN products AS p
    ON p.product_id = pm.product_id
LEFT JOIN categoria_traduccion AS t
    ON t.product_category_name = p.product_category_name
ORDER BY revenue DESC, pm.product_id;

-- ------------------------------------------------------------
-- Comprobaciones en MySQL (ejecutar aparte, no forman parte del ETL):
--
-- 1) Filas vs claves distintas (COUNT(*) vs COUNT(DISTINCT key)):
--    SELECT
--        COUNT(*) AS filas,
--        COUNT(DISTINCT product_id) AS claves_distintas,
--        COUNT(*) - COUNT(DISTINCT product_id) AS duplicados
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q;
--    Esperado: duplicados = 0. Si no, la query no respeta el grano.
--
-- 2) Detalle de las claves duplicadas:
--    SELECT product_id, COUNT(*) AS n
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q
--    GROUP BY product_id
--    HAVING n > 1;
--
-- 3) Cuadre de revenue con pagos (referencia para la tolerancia):
--    SELECT
--        (SELECT SUM(price + freight_value) FROM order_items) AS revenue_items,
--        (SELECT SUM(payment_value) FROM order_payments) AS revenue_payments;
-- ------------------------------------------------------------
