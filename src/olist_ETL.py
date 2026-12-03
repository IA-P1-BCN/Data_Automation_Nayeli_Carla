"""Extracción, validación y transformación del ETL de Olist."""

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from src.config import DATABASE_URL, OUTPUT_DIR, QUERIES_DIR


def get_engine() -> Engine:
    """Crea y devuelve la conexión a MySQL."""
    # TODO: gestionar errores de conexión con mensajes claros.
    return create_engine(DATABASE_URL)


def read_query(query_path: Path) -> str:
    """Devuelve el contenido SQL de un archivo."""
    # TODO: comprobar que el archivo existe.
    return query_path.read_text(encoding="utf-8")


def extract(query_path: Path, engine: Engine) -> pd.DataFrame:
    """Ejecuta una consulta SQL y devuelve el resultado como DataFrame."""
    # TODO: usar pd.read_sql con la conexión.
    raise NotImplementedError("Implementar la extracción de datos.")


def validate(df: pd.DataFrame, key: str) -> None:
    """Valida el grano: la clave indicada no debe tener duplicados."""
    # TODO: comprobar df[key].duplicated() y lanzar ValueError si hay duplicados.
    raise NotImplementedError("Implementar la validación del grano.")


def transform(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica las transformaciones necesarias antes de exportar."""
    # TODO: renombrar, tipar y limpiar columnas.
    return df


def run_etl() -> None:
    """Ejecuta el pipeline completo y guarda los CSV en ``output/``."""
    # TODO: recorrer las consultas de queries/, extraer, validar,
    # transformar y guardar cada DataFrame en output/.
    raise NotImplementedError("Implementar el pipeline del ETL.")
