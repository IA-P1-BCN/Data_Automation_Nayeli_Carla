"""Dashboard de Streamlit que lee los CSV generados en ``output/``."""

from pathlib import Path

import pandas as pd
import streamlit as st

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"


@st.cache_data
def load_csv(name: str) -> pd.DataFrame:
    """Carga un CSV de ``output/`` con caché."""
    # TODO: comprobar que el archivo existe.
    return pd.read_csv(OUTPUT_DIR / name)


def main() -> None:
    """Punto de entrada del dashboard."""
    st.set_page_config(page_title="Dashboard Olist", layout="wide")
    st.title("📊 Dashboard Olist")
    st.caption("Análisis de pedidos, clientes, vendedores y entregas.")

    # TODO: cargar los datasets, mostrar KPIs, filtros y gráficos.
    st.info("Dashboard en construcción.")


if __name__ == "__main__":
    main()
