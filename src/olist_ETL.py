"""Extracción, validación y transformación del ETL de Olist."""

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from src.config import DATABASE_URL, GRAIN_KEYS, OUTPUT_DIR, QUERIES_DIR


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


def validate_grain(df: pd.DataFrame, dataset_name: str) -> str:
    """Valida el grano de un dataset y devuelve su línea de resumen.

    Falla si la clave del grano tiene duplicados. Formato de log:
    ``dataset - filas - clave - OK``.
    """
    key = GRAIN_KEYS[dataset_name]

    if key not in df.columns:
        raise ValueError(f"{dataset_name}: falta la columna clave '{key}'")

    duplicates = int(df[key].duplicated().sum())
    if duplicates:
        raise ValueError(
            f"{dataset_name}: {duplicates} filas duplicadas para la clave '{key}'"
        )

    line = f"{dataset_name} - {len(df)} - {key} - OK"
    print(line)
    return line


def log_grain_summary(datasets: dict[str, pd.DataFrame]) -> None:
    """Imprime el resumen de grano de todos los datasets procesados."""
    print("\n=== Resumen de validación de grano (US-03) ===")
    for dataset_name, df in datasets.items():
        validate_grain(df, dataset_name)


def transform(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica las transformaciones necesarias antes de exportar."""
    # TODO: renombrar, tipar y limpiar columnas.
    return df


def run_etl() -> None:
    """Ejecuta el pipeline completo y guarda los CSV en ``output/``."""
    # TODO: recorrer las consultas de queries/, extraer, transformar,
    # validar el grano con validate_grain() y guardar cada DataFrame en output/.
    raise NotImplementedError("Implementar el pipeline del ETL.")
