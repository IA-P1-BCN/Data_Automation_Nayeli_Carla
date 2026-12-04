-- ============================================================
-- clientes_actividad.sql
-- Grano: un cliente real (customer_unique_id).
-- KPIs: pedidos por cliente, revenue, ticket medio, año de primera compra.
--
-- Columnas esperadas:
--   customer_unique_id, customer_state, first_purchase_year,
--   orders, revenue, average_ticket
--
-- Notas de grano:
--   * customer_id es "un cliente por pedido"; la persona real es
--     customer_unique_id. Agrupar SIEMPRE por customer_unique_id.
--   * order_items se agrega primero por order_id antes de unir.
--   * revenue = price + freight_value (igual que productos y vendedores).
--   * customer_state = estado de su último pedido (un cliente puede cambiar).
--   * first_purchase_year sirve para el filtro de año del dashboard.
-- ============================================================

-- TODO: escribir la consulta respetando el grano definido.

SELECT 1 AS placeholder;
