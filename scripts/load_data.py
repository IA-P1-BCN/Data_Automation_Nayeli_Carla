"""Carga los 9 CSV de Kaggle (carpeta kaggle/) en la base de datos MySQL.

Las credenciales se leen de .env a través de src/config.py.

Uso (desde la raíz del proyecto):
    python -m scripts.load_data
"""

import logging
import sys

import pandas as pd

from src.config import BASE_DIR
from src.olist_ETL import get_engine

KAGGLE_DIR = BASE_DIR / "kaggle"

# Archivo CSV de Kaggle -> nombre de la tabla en MySQL.
TABLES = {
    "olist_customers_dataset.csv": "customers",
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "olist_geolocation_dataset.csv": "geolocation",
    "product_category_name_translation.csv": "categoria_traduccion",
}

logger = logging.getLogger("load_data")


def main() -> None:
    """Carga cada CSV como tabla (reemplaza la tabla si ya existe)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )

    missing = [name for name in TABLES if not (KAGGLE_DIR / name).exists()]
    if missing:
        logger.error(
            "❌ Faltan %d CSV en %s/: %s. Descarga el dataset de Kaggle "
            "y descomprímelo en esa carpeta.",
            len(missing), KAGGLE_DIR.name, ", ".join(missing),
        )
        sys.exit(1)

    try:
        engine = get_engine()
    except ConnectionError as exc:
        logger.error("❌ %s", exc)
        sys.exit(1)

    for csv_name, table in TABLES.items():
        df = pd.read_csv(KAGGLE_DIR / csv_name)
        for column in df.columns:
            if column.endswith(("_date", "_timestamp", "_at")):
                df[column] = pd.to_datetime(df[column])  # llegan como texto
        df.to_sql(table, engine, if_exists="replace", index=False, chunksize=10000)
        logger.info("%-22s %9d filas", table, len(df))

    logger.info("Carga terminada: %d tablas", len(TABLES))


if __name__ == "__main__":
    main()
