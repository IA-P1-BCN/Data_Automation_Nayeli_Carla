"""Configuración del proyecto cargada desde el archivo ``.env``."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

# Raíz del proyecto (la carpeta que contiene main.py).
BASE_DIR = Path(__file__).resolve().parent.parent

# Carga las variables definidas en .env.
load_dotenv(BASE_DIR / ".env")

# --- Base de datos -------------------------------------------------------
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "olist")

# ``URL.create`` escapa usuario, contraseña y base correctamente, así que la
# contraseña puede contener símbolos (@, :, /, #, %...) sin romper la URL.
DATABASE_URL = URL.create(
    "mysql+mysqlconnector",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
)

# --- Rutas del proyecto --------------------------------------------------
OUTPUT_DIR = BASE_DIR / "output"
QUERIES_DIR = BASE_DIR / "queries"

# --- Validación de grano (US-03) ----------------------------------------
# Única fuente de verdad: nombre del dataset -> columna que define su grano.
# La clave debe coincidir con el GROUP BY de la consulta de queries/.
GRAIN_KEYS = {
    "clientes_actividad": "customer_unique_id",
    "catalogo_productos": "product_id",
    "vendedores": "seller_id",
    "entregas_retrasos": "order_id",
}

# --- Validación de revenue (US-03) --------------------------------------
# Tolerancia relativa entre el revenue del dataset y SUM(payment_value).
# En Olist la diferencia natural entre price+freight y payment_value es ~1%;
# 2% la permite pero sigue detectando el JOIN inflado (~26%).
REVENUE_TOLERANCE = 0.02

# Columna de ingresos de cada dataset. Si un dataset no tiene revenue,
# quítalo de este diccionario y se omitirá esa comprobación.
REVENUE_COLUMNS = {
    "clientes_actividad": "revenue",
    "catalogo_productos": "revenue",
    "vendedores": "revenue",
    "entregas_retrasos": "revenue",
}

# Consulta de referencia para el total de pagos.
PAYMENTS_TOTAL_SQL = "SELECT SUM(payment_value) AS total FROM order_payments"
