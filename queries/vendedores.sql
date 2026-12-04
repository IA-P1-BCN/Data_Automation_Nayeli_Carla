-- ============================================================
-- vendedores.sql
-- Grano: un vendedor (seller_id).
-- KPIs: revenue, pedidos, ticket medio, reseña media y estado.
--
-- Notas de grano:
--   * order_items se agrega primero por (seller_id, order_id).
--   * order_reviews se agrega primero por order_id.
--   * La reseña es a nivel de pedido: se atribuye a cada vendedor del
--     pedido, sin repetirse por artículo (no infla el grano).
--   * No se une order_payments: el revenue sale de order_items
--     (price + freight_value) y el ETL lo valida contra order_payments.
--   * Un pedido con varios vendedores cuenta en "orders" para cada uno;
--     por eso SUM(orders) puede superar el número total de pedidos.
--   * Solo aparecen vendedores con ventas. Para incluir todos habría que
--     partir de sellers y hacer LEFT JOIN con la subconsulta de métricas.
--   * No se filtra por order_status para que el revenue sea comparable
--     con el total de order_payments.
-- ============================================================

SELECT
    so.seller_id,
    s.seller_state AS state,
    ROUND(SUM(so.price_total + so.freight_total), 2) AS revenue,
    COUNT(*) AS orders,
    ROUND(
        SUM(so.price_total + so.freight_total) / NULLIF(COUNT(*), 0),
        2
    ) AS average_ticket,
    ROUND(AVG(ro.review_score), 2) AS average_review_score
FROM (
    SELECT
        seller_id,
        order_id,
        SUM(price) AS price_total,
        SUM(freight_value) AS freight_total
    FROM order_items
    GROUP BY seller_id, order_id
) AS so
LEFT JOIN (
    SELECT
        order_id,
        AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
) AS ro ON ro.order_id = so.order_id
LEFT JOIN sellers AS s
    ON s.seller_id = so.seller_id
GROUP BY so.seller_id, s.seller_state
ORDER BY revenue DESC, so.seller_id;

-- ------------------------------------------------------------
-- Comprobaciones en MySQL (ejecutar aparte, no forman parte del ETL):
--
-- 1) Filas vs claves distintas (COUNT(*) vs COUNT(DISTINCT key)):
--    SELECT
--        COUNT(*) AS filas,
--        COUNT(DISTINCT seller_id) AS claves_distintas,
--        COUNT(*) - COUNT(DISTINCT seller_id) AS duplicados
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q;
--    Esperado: duplicados = 0. Si no, la query no respeta el grano.
--
-- 2) Detalle de las claves duplicadas:
--    SELECT seller_id, COUNT(*) AS n
--    FROM ( <pegar aquí la consulta de arriba sin ORDER BY> ) AS q
--    GROUP BY seller_id
--    HAVING n > 1;
--
-- 3) Cuadre de revenue con artículos y pagos:
--    SELECT
--        (SELECT SUM(price + freight_value) FROM order_items) AS revenue_items,
--        (SELECT SUM(payment_value) FROM order_payments) AS revenue_payments;
-- ------------------------------------------------------------
