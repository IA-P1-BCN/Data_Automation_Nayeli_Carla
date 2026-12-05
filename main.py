"""Punto de entrada del ETL de Olist.

Ejecuta la extracción, validación y transformación de los datos y
genera los CSV en la carpeta ``output/``.

Uso:
    python main.py
"""

import sys

from src.olist_ETL import run_etl


def main() -> None:
    """Lanza el pipeline completo del ETL."""
    try:
        run_etl()
    except (ConnectionError, ValueError, RuntimeError, FileNotFoundError) as exc:
        print(f"\n❌ ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
