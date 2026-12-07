# Dashboard Olist

Dashboard interactivo en [Streamlit](https://streamlit.io/) que lee los CSV generados por el ETL en `output/`.

## Ejecución

Desde la **raíz del proyecto** (con el entorno virtual activado y las dependencias instaladas):

```bash
python main.py                  # 1) genera/actualiza output/*.csv
streamlit run dashboard/app.py  # 2) abre el dashboard
```

Abre en el navegador: `http://localhost:8501`.

> Si `output/` está vacío o falta un CSV, el dashboard muestra un mensaje indicando que ejecutes `python main.py` primero.

> Tras regenerar los CSV, basta con recargar la página: la caché del dashboard se invalida automáticamente cuando cambia la fecha de modificación de un archivo.

## Datos que consume

El dashboard lee estos archivos (generados por `python main.py`):

| Archivo | Grano (1 fila = …) | Se usa para |
|---|---|---|
| `output/entregas_retrasos.csv` | un pedido (`order_id`) | KPIs, filtro año/estado, tendencia temporal, mapa de Brasil e ingresos por estado |
| `output/clientes_actividad.csv` | un cliente real (`customer_unique_id`) | comportamiento de clientes, filtro año/estado |
| `output/catalogo_productos.csv` | un producto (`product_id`) | top categorías por ingresos |
| `output/vendedores.csv` | un vendedor (`seller_id`) | top vendedores por ingresos, filtro estado |

## Filtros (barra lateral)

Los filtros se aplican a los datasets que tienen la columna correspondiente y recalculan KPIs y gráficos.

| Filtro | Cómo actúa | Datasets afectados |
|---|---|---|
| **Año** | Selección múltiple (años presentes en los datos). Filtra por el año de compra. | `entregas_retrasos` (`year`), `clientes_actividad` (`first_purchase_year`) |
| **Estado** | Selección múltiple (UF). Filtra por estado del cliente/vendedor. | `entregas_retrasos` (`customer_state`), `clientes_actividad` (`customer_state`), `vendedores` (`state`) |
| **Limpiar filtros** | Restaura la selección por defecto (todos). | Todos |

Notas:
- `catalogo_productos` no tiene columna de año/estado (grano producto), por lo que el gráfico de top categorías se muestra en agregado global.
- `vendedores.state` es el estado del vendedor (no el del cliente).

## KPIs (US-01)

Se muestran arriba con `st.metric` y se calculan sobre `entregas_retrasos` **ya filtrado** (año/estado), para que sean coherentes.

| KPI | Qué muestra | Fórmula |
|---|---|---|
| **Ingresos totales** | Facturación (producto + flete) de los pedidos filtrados | `SUM(revenue)` |
| **Nº de pedidos** | Cantidad de pedidos en la selección | `COUNT(order_id)` |
| **Ticket medio** | Ingreso promedio por pedido | `ingresos totales / nº pedidos` |
| **% entregas con retraso** | Proporción de pedidos entregados tarde | `mean(is_late) * 100` (solo pedidos entregados; `is_late` nulo se excluye) |
| **Nota media de reseña** | Satisfacción media (1–5) | `AVG(review_score)` (ignorando nulos) |

> Los KPIs salen de `entregas_retrasos` para evitar mezclar granos (p. ej. no contar pedidos desde `vendedores`, donde un pedido con varios vendedores se contaría más de una vez).

## Gráficos

| Gráfico | Qué muestra | Dataset / columnas | Reacciona a filtros |
|---|---|---|---|
| **Mapa de Brasil** (US-12) | Coroplético con ingresos por estado; color logarítmico (los ingresos están concentrados en SP) y bordes blancos para distinguir las UF; el tooltip muestra estado, ingresos y pedidos | `entregas_retrasos`: `customer_state`, `revenue`; límites en `dashboard/brazil_states.geojson` | Sí (año, estado) |
| **Ingresos por estado** (US-08) | Barras con la suma de ingresos por estado, ordenado de mayor a menor | `entregas_retrasos`: `customer_state`, `revenue` | Sí (año, estado) |
| **Top 10 categorías por ingresos** (US-08) | Barras horizontales con las 10 categorías con más ingresos (nombre en inglés) | `catalogo_productos`: `category`, `revenue` | No (dataset sin año/estado) |
| **Top 10 vendedores por ingresos** (US-08) | Barras horizontales con los 10 vendedores con más ingresos | `vendedores`: `seller_id`, `revenue` | Sí (estado del vendedor) |
| **Tendencia temporal** (US-07) | Barras de ingresos y línea de pedidos por mes, con el mes pico anotado; los meses incompletos de los bordes del dataset se excluyen y se listan en una nota | `entregas_retrasos`: `year`, `month`, `order_id`, `revenue` | Sí (año, estado) |
| **Comportamiento de clientes** (US-07) | Barras agrupadas con el % de clientes y el % de ingresos según compras por cliente (1, 2 y 3+); debajo se resume cuánto pesan los clientes que repiten | `clientes_actividad`: `customer_unique_id`, `orders`, `revenue` | Sí (año de la primera compra, estado) |

## Captura

![Dashboard Olist](../docs/dashboard.png)

_Vista del dashboard con los filtros por defecto (todos los años y estados)._
_La imagen se guarda en `docs/dashboard.png`._

## Comprobación en una máquina nueva (end-to-end)

```bash
# 1) Dependencias
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 2) Base de datos MySQL (Docker) y datos de Kaggle en kaggle/
cp .env.example .env          # y escribe tu DB_PASSWORD
docker compose up -d          # espera a que el contenedor esté "healthy"
python -m scripts.load_data   # carga los CSV de kaggle/ en MySQL

# 3) ETL + dashboard
python main.py
streamlit run dashboard/app.py
```

Resultado esperado:
- `python main.py` termina con `=== 8 comprobaciones OK ===` y escribe los 4 CSV en `output/`.
- `streamlit run dashboard/app.py` abre `http://localhost:8501`, muestra los 5 KPIs y los
  5 gráficos (mapa de Brasil, tendencia temporal, comportamiento de clientes, ingresos por
  estado y top vendedores/categorías), y los filtros de año/estado recalculan KPIs y gráficos.

> Los límites de los estados del mapa proceden de las malhas territoriales del IBGE
> (calidad mínima) y se guardan en `dashboard/brazil_states.geojson`.
