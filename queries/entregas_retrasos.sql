-- ============================================================
-- entregas_retrasos.sql
-- Grano: un pedido (order_id).
-- KPIs: revenue, nº de pedidos, ticket medio, % con retraso, nota media.
-- Es la fuente de los 5 KPIs del dashboard (ver README, Grain & KPIs).
--
-- Columnas esperadas:
--   order_id, customer_unique_id, customer_state, year, month,
--   order_status, revenue, delivery_days, is_late, review_score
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
-- ============================================================

-- TODO: escribir la consulta respetando el grano definido.

SELECT 1 AS placeholder;
