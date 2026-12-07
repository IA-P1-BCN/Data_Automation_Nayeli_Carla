"""Extracción, validación y transformación del ETL de Olist."""

import logging
import os
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from src.config import (
    DATABASE_URL,
    DB_HOST,
    DB_NAME,
    DB_PORT,
    DB_USER,
    GRAIN_KEYS,
    OUTPUT_DIR,
    PAYMENTS_TOTAL_SQL,
    QUERIES_DIR,
    REVENUE_COLUMNS,
    REVENUE_TOLERANCE,
)

logger = logging.getLogger(__name__)


def get_engine() -> Engine:
    """Crea la conexión a MySQL y comprueba que funciona.

    Lanza ConnectionError con un mensaje claro si no se puede conectar.
    """
    engine = create_engine(DATABASE_URL)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise ConnectionError(
            f"No se puede conectar a MySQL en {DB_HOST}:{DB_PORT} "
            f"(base '{DB_NAME}', usuario '{DB_USER}').\n"
            "  Revisa que:\n"
            "  - MySQL esté en marcha (p. ej. el contenedor de Docker).\n"
            "  - Los datos de tu .env (host, puerto, usuario, contraseña, "
            "base) sean correctos.\n"
            f"  Detalle: {exc.orig if exc.orig else exc}"
        ) from exc
    return engine


def read_query(query_path: Path) -> str:
    """Devuelve la consulta SQL de un archivo, lista para ejecutar.

    Quita las líneas de comentario y el ';' final: el conector de MySQL
    falla ("Commands out of sync") si hay texto después del ';'.
    """
    if not query_path.exists():
        raise FileNotFoundError(f"No existe la consulta: {query_path}")

    lines = query_path.read_text(encoding="utf-8").splitlines()
    sql_lines = [line for line in lines if not line.lstrip().startswith("--")]
    query = "\n".join(sql_lines).strip().rstrip(";").strip()

    if not query:
        raise ValueError(f"{query_path.name}: no contiene ninguna consulta SQL")
    return query


def extract(query_path: Path, engine: Engine) -> pd.DataFrame:
    """Ejecuta una consulta SQL y devuelve el resultado como DataFrame."""
    query = read_query(query_path)

    try:
        return pd.read_sql(text(query), engine)
    except Exception as exc:
        raise RuntimeError(
            f"{query_path.stem}: error ejecutando la consulta SQL: {exc}"
        ) from exc


def validate_grain(df: pd.DataFrame, dataset_name: str) -> str:
    """Valida el grano de un dataset y devuelve su línea de resumen.

    Falla si la clave del grano tiene duplicados. Formato de log:
    ``dataset - filas - clave - OK``.
    """
    try:
        key = GRAIN_KEYS[dataset_name]
    except KeyError as exc:
        raise ValueError(
            f"{dataset_name}: no está definido en GRAIN_KEYS"
        ) from exc

    if key not in df.columns:
        raise ValueError(f"{dataset_name}: falta la columna clave '{key}'")

    duplicates = int(df[key].duplicated().sum())
    if duplicates:
        raise ValueError(
            f"{dataset_name}: {duplicates} filas duplicadas para la clave '{key}'"
        )

    return f"{dataset_name} - {len(df)} - {key} - OK"


def log_grain_summary(datasets: dict[str, pd.DataFrame]) -> None:
    """Muestra en el log el resumen de grano de todos los datasets procesados."""
    logger.info("=== Resumen de validación de grano (US-03) ===")
    for dataset_name, df in datasets.items():
        logger.info("  %s", validate_grain(df, dataset_name))


def get_payments_total(engine: Engine) -> float:
    """Devuelve SUM(payment_value) de la tabla order_payments."""
    result = pd.read_sql(text(PAYMENTS_TOTAL_SQL), engine)
    value = result["total"].iloc[0]
    return float(value) if pd.notna(value) else 0.0


def validate_revenue(
    df: pd.DataFrame,
    dataset_name: str,
    payments_total: float,
) -> str | None:
    """Compara el revenue del dataset con SUM(payment_value) de order_payments.

    Devuelve la línea de resumen, o ``None`` si el dataset no tiene revenue.
    """
    revenue_col = REVENUE_COLUMNS.get(dataset_name)
    if revenue_col is None:
        return None

    if revenue_col not in df.columns:
        raise ValueError(
            f"{dataset_name}: falta la columna de revenue '{revenue_col}'"
        )

    dataset_total = float(df[revenue_col].sum())
    difference = abs(dataset_total - payments_total)
    tolerance = max(payments_total * REVENUE_TOLERANCE, 1.0)

    if difference > tolerance:
        raise ValueError(
            f"{dataset_name}: revenue {dataset_total:.2f} != pagos "
            f"{payments_total:.2f} "
            f"(diferencia {difference:.2f} > {tolerance:.2f})"
        )

    return (
        f"{dataset_name} - revenue {dataset_total:.2f} "
        f"vs pagos {payments_total:.2f} - OK"
    )


def transform(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica las transformaciones necesarias antes de exportar."""
    # TODO: renombrar, tipar y limpiar columnas.
    return df


def _replace_atomically(source: Path, destination: Path) -> None:
    """Reemplaza ``destination`` por ``source`` de forma atómica.

    En Windows, ``os.replace`` puede fallar si otro proceso (por ejemplo,
    Streamlit) está leyendo el CSV en ese instante; se reintenta unas veces.
    """
    for attempt in range(5):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.2)


def run_etl() -> None:
    """Ejecuta el pipeline completo y guarda los CSV en ``output/``.

    Primero valida todos los datasets y escribe cada resultado en un fichero
    temporal. Solo si todo es correcto reemplaza los CSV definitivos, de modo
    que un fallo a mitad no deja una mezcla de datos nuevos y viejos.
    """
    start = time.perf_counter()
    logger.info("Inicio del ETL de Olist")

    engine = get_engine()
    logger.info("Conexión a MySQL OK")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    # Limpiar temporales de ejecuciones anteriores que se interrumpieron.
    # Se ignoran los recientes para no interferir con otro ETL en marcha.
    for stale_tmp in OUTPUT_DIR.glob("*.tmp"):
        if time.time() - stale_tmp.stat().st_mtime > 3600:
            stale_tmp.unlink(missing_ok=True)

    summary: list[str] = []
    pending: list[tuple[Path, Path, str]] = []
    failed = False

    try:
        query_paths = sorted(QUERIES_DIR.glob("*.sql"))
        if not query_paths:
            raise FileNotFoundError(
                f"No se encontraron consultas .sql en {QUERIES_DIR}"
            )

        found = {path.stem for path in query_paths}
        expected = set(GRAIN_KEYS)
        missing = expected - found
        if missing:
            raise FileNotFoundError(
                "Faltan consultas para datasets esperados: "
                + ", ".join(sorted(missing))
            )
        unknown = found - expected
        if unknown:
            raise ValueError(
                "Consultas sin clave en GRAIN_KEYS: "
                + ", ".join(sorted(unknown))
            )

        total = len(query_paths)
        logger.info("%d consultas encontradas en %s/", total, QUERIES_DIR.name)

        payments_total = get_payments_total(engine)

        for position, query_path in enumerate(query_paths, start=1):
            dataset_name = query_path.stem
            step = f"[{position}/{total}] {dataset_name}:"

            logger.info("%s extrayendo...", step)
            df = transform(extract(query_path, engine))
            logger.info("%s %d filas, %d columnas", step, len(df), len(df.columns))

            # Validar siempre antes de escribir: si algo falla, no se
            # reemplaza ningún CSV.
            summary.append(validate_grain(df, dataset_name))
            revenue_line = validate_revenue(df, dataset_name, payments_total)
            if revenue_line:
                summary.append(revenue_line)
            logger.info("%s validación OK", step)

            output_path = OUTPUT_DIR / f"{dataset_name}.csv"
            tmp_path = output_path.with_name(
                f".{output_path.name}.{os.getpid()}.tmp"
            )
            pending.append((tmp_path, output_path, dataset_name))
            df.to_csv(tmp_path, index=False)

        # Todos los datasets están validados y escritos en temporal: ahora
        # se reemplazan los CSV definitivos.
        for position, (tmp_path, output_path, dataset_name) in enumerate(
            pending, start=1
        ):
            _replace_atomically(tmp_path, output_path)
            logger.info(
                "[%d/%d] %s: guardado en %s/%s",
                position,
                total,
                dataset_name,
                OUTPUT_DIR.name,
                output_path.name,
            )

        elapsed = time.perf_counter() - start
        logger.info("ETL terminado: %d CSV en %s/ (%.1f s)", total, OUTPUT_DIR.name, elapsed)
    except Exception:
        failed = True
        for tmp_path, _, _ in pending:
            tmp_path.unlink(missing_ok=True)
        raise
    finally:
        logger.info("=== Resumen de validación (US-03) ===")
        if summary:
            for line in summary:
                logger.info("  %s", line)
        else:
            logger.info("  (sin datasets validados)")

        if failed:
            logger.error("=== ETL detenido: no se han generado todos los CSV ===")
        else:
            logger.info("=== %d comprobaciones OK ===", len(summary))
