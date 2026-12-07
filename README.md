# 📊 Olist Data Automation: MySQL → Python → Dashboard

One command extracts data from MySQL, validates it and writes clean CSV files.
A Streamlit dashboard reads those CSVs. When the data changes, you run the command again
and everything is refreshed: no manual steps.

**Flow:** MySQL → ETL in Python (`python main.py`) → CSV in `output/` → Streamlit dashboard

**Audience:** the Olist team that supports sellers. The dashboard shows what makes sellers sell more.

> The original project brief is in [`docs/BRIEF.md`](docs/BRIEF.md).

## 🗄️ Dataset: Olist

Public dataset of [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), a Brazilian
marketplace: **99,441 orders from 2016 to 2018**, split into 9 tables.

| Table (MySQL) | Rows | One row is… |
| :--- | ---: | :--- |
| `customers` | 99,441 | a customer **per order** (`customer_id`); the real person is `customer_unique_id` |
| `orders` | 99,441 | an order, with its status and dates |
| `order_items` | 112,650 | an item inside an order, with price and freight |
| `order_payments` | 103,886 | a payment (an order can have several) |
| `order_reviews` | 99,224 | a review |
| `products` | 32,951 | a product |
| `sellers` | 3,095 | a seller |
| `geolocation` | 1,000,163 | a geographic point (many per zip code) |
| `categoria_traduccion` | 71 | a category, in Portuguese and English |

License: CC BY-NC-SA 4.0 (non-commercial use, with attribution to Olist).

## ⚡ Quick start

If everything is already installed and the database is loaded:

```bash
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python main.py                     # generates the CSVs in output/
streamlit run dashboard/app.py     # opens the dashboard
```

## 🛠️ Installation (from scratch)

### Requirements

- Python 3.11 or newer (tested with 3.12)
- Git
- MySQL 8.0 or newer. The easiest way is [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- Optional: MySQL Workbench, to explore the tables
- A free Kaggle account, to download the dataset

### 1. Clone the repository

```bash
git clone https://github.com/IA-P1-BCN/Data_Automation_Nayeli_Carla.git
cd Data_Automation_Nayeli_Carla
```

### 2. Create the virtual environment and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt` pins the exact versions that were tested, so everyone installs the same environment.

### 3. Create your `.env`

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```
DB_HOST=localhost
DB_PORT=3306          # use another port (e.g. 3307) if 3306 is already in use
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=olist
```

> [!IMPORTANT]
> `.env` holds your password and is never uploaded to Git (it is in `.gitignore`).
> Symbols such as `@`, `:`, `/`, `#` or `%` are allowed in the password: the connection URL escapes them automatically.

### 4. Start MySQL

**Option A: Docker (recommended).** `docker-compose.yml` reads the password, database and port from your `.env`:

```bash
docker compose up -d
docker compose ps                  # wait until the status says "healthy"
```

It creates the `olist` database for you. The data is kept in the `olist_mysql_data` volume,
so it survives restarts. Stop it with `docker compose stop` and start it again with `docker compose start`.

**Option B: your own MySQL.** Create the database and make sure the user, password and port in `.env` match:

```sql
CREATE DATABASE olist CHARACTER SET utf8mb4;
```

### 5. Download the dataset

Download the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
and unzip the 9 CSV files into a `kaggle/` folder at the project root.
`kaggle/` is in `.gitignore`, so the raw data is never uploaded.

### 6. Load the CSVs into MySQL

```bash
python -m scripts.load_data
```

It reads your credentials from `.env` and creates the 9 tables. It takes about 15 seconds.
Running it again replaces the tables.

### 7. Check the database

In MySQL Workbench (host `127.0.0.1`, your port, user `root`) or any SQL client:

```sql
SELECT COUNT(*) FROM olist.orders;   -- must return 99441
```

## ▶️ Usage

### Run the ETL

```bash
python main.py
```

It runs every query in `queries/`, validates each result and writes one CSV per query to `output/`.
Expected end of the log:

```
INFO | [4/4] vendedores: guardado en output/vendedores.csv
INFO | ETL terminado: 4 CSV en output/ (9.3 s)
INFO | === Resumen de validación (US-03) ===
...
INFO | === 8 comprobaciones OK ===
```

It exits with code `0` if everything is OK and `1` if anything fails. If a validation fails,
that CSV is not written.

### Open the dashboard

```bash
streamlit run dashboard/app.py
```

It opens in the browser at `http://localhost:8501`. See [`dashboard/README.md`](dashboard/README.md).

### Refresh the data

Two options, both run the same ETL:

- **From the terminal:** run `python main.py` again. The dashboard reads the new CSVs when you reload the page.
- **From the dashboard:** click **Actualizar datos (ETL)** in the sidebar. It regenerates `output/*.csv`,
  clears the cache and reloads the page. If MySQL is not running, it shows the error and keeps the previous data.

The dashboard also has a **state summary table** (one row per customer state, with the KPIs) that you can
sort and download as CSV. See [`dashboard/README.md`](dashboard/README.md).

## 🩺 Troubleshooting

| Message | What to check |
| :--- | :--- |
| `No se puede conectar a MySQL ... Can't connect to MySQL server` | MySQL is not running (`docker compose ps`), or `DB_HOST`/`DB_PORT` in `.env` are wrong |
| `No se puede conectar a MySQL ... Access denied` | `DB_USER` or `DB_PASSWORD` in `.env` do not match MySQL |
| `Bind for 0.0.0.0:3306 failed: port is already allocated` | Another MySQL uses port 3306. Set `DB_PORT=3307` in `.env` and run `docker compose up -d` again |
| `Faltan ... CSV en kaggle/` | The dataset is not unzipped in `kaggle/` (step 5) |
| `Table 'olist.orders' doesn't exist` | The data is not loaded yet (step 6) |
| `... filas duplicadas para la clave ...` | A query breaks its grain: see [Grain & KPIs](#-grain--kpis) |

## ⚙️ How the automation works

### The flow

```mermaid
flowchart LR
    A[(MySQL<br/>9 Olist tables)] -->|queries/*.sql| B[Extract<br/>pandas.read_sql]
    B --> C{Validate<br/>grain + revenue}
    C -->|OK| D[Export<br/>output/*.csv]
    C -->|fails| E[Stop<br/>CSV not written<br/>exit code 1]
    D --> F[Streamlit<br/>dashboard]
```

`python main.py` runs these steps **for every `.sql` file** in `queries/`, with no manual work:

1. **Connect.** `get_engine()` reads the credentials from `.env` and tests the connection.
   If MySQL is down or `.env` is wrong, it stops with a clear message.
2. **Find the queries.** Every `queries/*.sql` file is one dataset, and the CSV takes the file name.
   To add a dataset, add a `.sql` file and its key in `GRAIN_KEYS`: no other code changes.
3. **Extract.** `read_query()` removes the comments and the final `;`, then `extract()` runs the
   query and returns a pandas DataFrame.
4. **Transform.** `transform()` is the place for cleaning before export. Today the SQL already
   returns clean columns, so it passes the data through unchanged.
5. **Validate.** Grain check and revenue check (see below). **If any check fails, the ETL stops
   before touching the final CSVs**, so a failed run never leaves a mix of new and old data.
6. **Export.** Each validated dataset is written to a temporary file first; only when all of them
   pass are the final `output/<query_name>.csv` files replaced, one by one and atomically.
7. **Report.** The log shows every step and a validation summary. The program exits with code `0`
   (OK) or `1` (error), so another script or a scheduled task can tell whether it worked.

### What each file does

| File | Role |
| :--- | :--- |
| `main.py` | Entry point: sets up logging, runs the ETL, turns errors into clear messages and exit codes |
| `src/config.py` | Reads `.env`; defines paths, `GRAIN_KEYS`, `REVENUE_COLUMNS` and `REVENUE_TOLERANCE` |
| `src/olist_ETL.py` | The pipeline: `get_engine`, `read_query`, `extract`, `transform`, `validate_grain`, `validate_revenue`, `run_etl` |
| `queries/*.sql` | One query per dataset. The header documents its grain, key and columns |
| `scripts/load_data.py` | One-time setup: loads the Kaggle CSVs into MySQL |
| `dashboard/app.py` | Reads `output/*.csv` and shows KPIs, charts, filters and the state summary table; its "Actualizar datos (ETL)" button calls `run_etl()` |

### How the grain is validated on every run

A wrong `JOIN` does not raise an error: it silently repeats rows and inflates the numbers.
In Olist, joining orders with items, payments and reviews without aggregating first inflates
revenue by about **26%**. In an automated ETL that mistake would repeat on every run, so the ETL
checks it by itself:

| Check | How | Fails when |
| :--- | :--- | :--- |
| **Grain** (`validate_grain`) | The key column of each dataset (from `GRAIN_KEYS`) must have no duplicates | Any key appears twice, e.g. the same `order_id` in two rows |
| **Revenue** (`validate_revenue`) | `SUM(revenue)` of each dataset is compared with `SUM(payment_value)` from `order_payments` | The difference is over 2% (`REVENUE_TOLERANCE`) |

Why 2%: revenue is `price + freight_value` from `order_items`, which is naturally about 1% lower
than the payments total (15.84M vs 16.01M). 2% accepts that gap but still catches a 26% inflation.

Example of a failed run:

```
ERROR | === ETL detenido: no se han generado todos los CSV ===
ERROR | ❌ vendedores: 3072 filas duplicadas para la clave 'state'
```

Each `.sql` file also ends with a **"Comprobaciones en MySQL"** block: the same checks
(`COUNT(*)` vs `COUNT(DISTINCT key)`, revenue reconciliation) to run by hand in MySQL Workbench
while writing a query.

## 📐 Grain & KPIs

### Grain of each dataset

| Dataset | Each row is… | Key | Filter columns |
| :--- | :--- | :--- | :--- |
| `clientes_actividad` | one real customer | `customer_unique_id` | `customer_state`, `first_purchase_year` |
| `catalogo_productos` | one product with sales | `product_id` | none |
| `vendedores` | one seller with sales | `seller_id` | `state` (seller's state, **not** the customer's) |
| `entregas_retrasos` | one order | `order_id` | `customer_state`, `year`, `month` (also `customer_city` for the top cities chart) |

The keys match `GRAIN_KEYS` in `src/config.py`. The ETL fails if any key is duplicated.

**Revenue** means `price + freight_value` from `order_items` in all four datasets.
The ETL checks it against `SUM(payment_value)` from `order_payments` (tolerance `REVENUE_TOLERANCE` = 2%).

### KPIs

All KPIs come from `entregas_retrasos`, so the year and state filters apply to all of them.

| KPI | Formula | Source dataset |
| :--- | :--- | :--- |
| Total revenue | `SUM(revenue)` | `entregas_retrasos` |
| Number of orders | `COUNT(order_id)` | `entregas_retrasos` |
| Average ticket | total revenue / number of orders | `entregas_retrasos` |
| % late deliveries | `SUM(is_late) / COUNT(is_late) × 100` (delivered orders only) | `entregas_retrasos` |
| Average review score | `AVG(review_score)` (1–5) | `entregas_retrasos` |

> [!WARNING]
> Do not count orders from `vendedores`: an order with two sellers is counted once per seller.

### Suggested charts

| Axis | Chart | Source dataset |
| :--- | :--- | :--- |
| Time | Revenue by month | `entregas_retrasos` |
| Geography | Revenue by customer state (bar chart and Brazil choropleth map) and top 10 cities | `entregas_retrasos` |
| Categories | Top 10 categories by revenue | `catalogo_productos` |
| Sellers | Top sellers: revenue vs average review score | `vendedores` |

### Optional extra: seller card

A sidebar selector "Choose a seller" (`seller_id`) shows that seller's figures **next to the
marketplace average**, so the Olist team can see where a seller stands and what to improve.

| Metric | Seller value | Compared with | Source dataset |
| :--- | :--- | :--- | :--- |
| Revenue | `revenue` | rank among all sellers (e.g. top 10%) | `vendedores` |
| Orders | `orders` | median orders per seller | `vendedores` |
| Average ticket | `average_ticket` | marketplace average ticket | `vendedores` |
| Average review score | `average_review_score` | marketplace average score | `vendedores` |

Limits: `vendedores` has one row per seller with all-time totals, so the card has no year
filter and no % late deliveries. A full seller view (sales by month, late deliveries) would
need a new dataset with grain "one seller × order", out of scope for this delivery.

## 🏗️ Project structure

```
Data_Automation_Nayeli_Carla/
├── main.py                  ⭐ Runs the ETL (generates the CSVs)
├── src/
│   ├── config.py            Settings from .env, grain keys, revenue tolerance
│   └── olist_ETL.py         Extract, validate, transform, export
├── queries/                 One SQL query per dataset
│   ├── catalogo_productos.sql
│   ├── clientes_actividad.sql
│   ├── entregas_retrasos.sql
│   └── vendedores.sql
├── scripts/
│   └── load_data.py         Loads the Kaggle CSVs into MySQL (setup, run once)
├── output/                  CSVs generated by the ETL (not in Git)
├── dashboard/
│   ├── app.py               Streamlit dashboard (reads output/*.csv)
│   └── README.md            Dashboard guide
├── docs/
│   └── BRIEF.md             Original project brief
├── docker-compose.yml       MySQL 8.0 for local development
├── requirements.txt
├── .env.example             Template for your .env (the real .env is not in Git)
└── README.md
```

## 🧰 Tech stack

- **Python**: `pandas`, `SQLAlchemy` + `mysql-connector-python`, `python-dotenv`
- **Database**: MySQL 8.0 (Docker)
- **Dashboard**: `streamlit` + `plotly`
- **Version control**: Git and GitHub

## 👥 Team

- Nayeli ([@nagicome03](https://github.com/nagicome03))
- Carla ([@cdecaprio](https://github.com/cdecaprio))
