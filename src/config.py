"""Configuración del proyecto cargada desde el archivo ``.env``."""

import os
from pathlib import Path

from dotenv import load_dotenv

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

DATABASE_URL = (
    "mysql+mysqlconnector://"
    f"{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# --- Rutas del proyecto --------------------------------------------------
OUTPUT_DIR = BASE_DIR / "output"
QUERIES_DIR = BASE_DIR / "queries"
