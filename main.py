"""Punto de entrada del ETL de Olist.

Ejecuta la extracción, validación y transformación de los datos y
genera los CSV en la carpeta ``output/``.

Uso:
    python main.py
"""

from src.olist_ETL import run_etl


def main() -> None:
    """Lanza el pipeline completo del ETL."""
    # TODO: añadir logging y manejo de errores a nivel de entrada.
    run_etl()


if __name__ == "__main__":
    main()
