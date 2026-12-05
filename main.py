"""Punto de entrada del ETL de Olist.

Ejecuta la extracción, validación y transformación de los datos y
genera los CSV en la carpeta ``output/``.

Uso:
    python main.py
"""

import logging
import sys

from src.olist_ETL import run_etl

logger = logging.getLogger("main")


def main() -> None:
    """Lanza el pipeline completo del ETL.

    Sale con código 0 si todo va bien y con código 1 si hay cualquier error,
    para que un script o una tarea programada sepa que ha fallado.
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    try:
        run_etl()
    except (ConnectionError, ValueError, RuntimeError, FileNotFoundError) as exc:
        # Errores conocidos: el mensaje ya explica qué revisar.
        logger.error("❌ %s", exc)
        sys.exit(1)
    except Exception:
        # Errores inesperados: se muestra el detalle completo para depurar.
        logger.exception("❌ Error inesperado en el ETL")
        sys.exit(1)


if __name__ == "__main__":
    main()
