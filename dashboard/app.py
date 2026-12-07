"""Dashboard de Streamlit que lee los CSV generados en ``output/``."""

from __future__ import annotations

import json
import logging
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly import colors as plotly_colors
from plotly.subplots import make_subplots

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"

# US-12: límites de las 27 unidades federativas de Brasil (GeoJSON del IBGE).
BRAZIL_GEOJSON_PATH = Path(__file__).resolve().parent / "brazil_states.geojson"

# US-12 (diagnóstico): log temporal para entender cómo se pinta el mapa.
MAP_DEBUG_LOG = Path(tempfile.gettempdir()) / "olist_map_debug.log"

# US-11: `streamlit run dashboard/app.py` solo ve la carpeta dashboard/.
# Añadimos la raíz del proyecto para poder importar `src` (el ETL).
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Datasets esperados por el dashboard (nombre -> archivo CSV).
DATASETS = {
    "entregas_retrasos": "entregas_retrasos.csv",
    "clientes_actividad": "clientes_actividad.csv",
    "catalogo_productos": "catalogo_productos.csv",
    "vendedores": "vendedores.csv",
}

# Columnas que representan año / estado en cada dataset.
YEAR_COLUMNS = {
    "entregas_retrasos": "year",
    "clientes_actividad": "first_purchase_year",
}
STATE_COLUMNS = {
    "entregas_retrasos": "customer_state",
    "clientes_actividad": "customer_state",
    "vendedores": "state",
}

# US-07: un mes con menos del 5% de los pedidos de un mes típico (mediana)
# se considera incompleto (bordes del dataset) y no se dibuja.
MIN_MONTH_SHARE_OF_MEDIAN = 0.05

# US-07: grupos de clientes según su número de pedidos.
CUSTOMER_SEGMENTS = ["1 compra", "2 compras", "3+ compras"]


@st.cache_data(max_entries=8)
def _load_csv(path: str, mtime_ns: int) -> pd.DataFrame:
    """Carga un CSV cacheado; ``mtime_ns`` invalida la caché al regenerarlo."""
    return pd.read_csv(path)


def load_csv(name: str) -> pd.DataFrame:
    """Carga un CSV de ``output/`` con caché ligada a la fecha del fichero.

    Incluir ``mtime_ns`` en la clave hace que, tras ejecutar ``python main.py``,
    una recarga de la página lea los CSV nuevos sin reiniciar Streamlit.

    Lanza ``FileNotFoundError`` si el archivo no existe.
    """
    path = OUTPUT_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing output/{name}")
    return _load_csv(str(path), path.stat().st_mtime_ns)


def load_datasets() -> dict[str, pd.DataFrame]:
    """Carga todos los datasets esperados.

    Muestra un ``st.error`` por cada CSV faltante. Devuelve solo los que
    se pudieron cargar.
    """
    datasets: dict[str, pd.DataFrame] = {}
    for key, filename in DATASETS.items():
        try:
            datasets[key] = load_csv(filename)
        except FileNotFoundError:
            st.error(f"Missing `output/{filename}` — run `python main.py` first.")
    return datasets


def output_has_csv() -> bool:
    """Indica si ``output/`` contiene algún CSV generado."""
    return OUTPUT_DIR.exists() and any(OUTPUT_DIR.glob("*.csv"))


def _series_as_int(series: pd.Series) -> pd.Series:
    """Convierte una serie numérica a enteros ignorando nulos."""
    return pd.to_numeric(series, errors="coerce").dropna().astype(int)


def build_filters(datasets: dict[str, pd.DataFrame]) -> dict[str, list]:
    """Muestra filtros de año y estado en la barra lateral.

    Devuelve un dict con las listas seleccionadas (vacías = sin filtro).
    Los filtros se calculan a partir de todos los datasets que tengan
    esas columnas.
    """
    st.sidebar.header("Filtros")

    years: set[int] = set()
    for key, col in YEAR_COLUMNS.items():
        df = datasets.get(key)
        if df is not None and col in df.columns:
            years.update(_series_as_int(df[col]).tolist())

    states: set[str] = set()
    for key, col in STATE_COLUMNS.items():
        df = datasets.get(key)
        if df is not None and col in df.columns:
            states.update(
                df[col].dropna().astype(str).str.strip().loc[lambda s: s != ""].tolist()
            )

    year_options = sorted(years)
    state_options = sorted(states)

    def _clear_filters() -> None:
        # Los callbacks se ejecutan antes de crear los widgets, así que
        # asignar sus claves aquí sí los devuelve al valor por defecto.
        st.session_state["filter_years"] = year_options
        st.session_state["filter_states"] = state_options

    selected_years = st.sidebar.multiselect(
        "Año",
        options=year_options,
        default=year_options,
        key="filter_years",
        help="Filtra los datasets que tienen columna de año.",
    )
    selected_states = st.sidebar.multiselect(
        "Estado",
        options=state_options,
        default=state_options,
        key="filter_states",
        help="Filtra los datasets que tienen columna de estado.",
    )

    st.sidebar.button("Limpiar filtros", on_click=_clear_filters)

    return {"years": selected_years, "states": selected_states}


def apply_filters(
    df: pd.DataFrame,
    dataset_key: str,
    filters: dict[str, list],
) -> pd.DataFrame:
    """Aplica los filtros activos al dataset si tiene las columnas.

    Solo filtra cuando el usuario deseleccionó opciones (si seleccionó
    todo, no recorta filas).
    """
    filtered = df

    year_col = YEAR_COLUMNS.get(dataset_key)
    selected_years = filters.get("years", [])
    if year_col and year_col in filtered.columns and selected_years:
        all_years = set(_series_as_int(df[year_col]).tolist())
        if set(selected_years) != all_years:
            year_values = pd.to_numeric(filtered[year_col], errors="coerce")
            filtered = filtered[year_values.isin(selected_years)]

    state_col = STATE_COLUMNS.get(dataset_key)
    selected_states = filters.get("states", [])
    if state_col and state_col in filtered.columns and selected_states:
        all_states = set(df[state_col].dropna().astype(str).str.strip())
        if set(selected_states) != all_states:
            state_values = filtered[state_col].astype(str).str.strip()
            filtered = filtered[state_values.isin(selected_states)]

    return filtered


def render_kpis(entregas: pd.DataFrame) -> None:
    """Muestra los KPIs principales (definidos en US-01) con ``st.metric``.

    KPIs calculados desde ``entregas_retrasos`` para que los filtros de
    año y estado se apliquen de forma consistente.
    """
    revenue = pd.to_numeric(entregas.get("revenue"), errors="coerce").fillna(0).sum()
    orders = len(entregas)
    average_ticket = revenue / orders if orders else 0.0

    delivered = pd.to_numeric(entregas.get("is_late"), errors="coerce").dropna()
    late_pct = delivered.mean() * 100 if not delivered.empty else 0.0

    review = pd.to_numeric(entregas.get("review_score"), errors="coerce").dropna()
    avg_review = review.mean() if not review.empty else 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Ingresos totales", f"R$ {revenue:,.2f}")
    c2.metric("Nº de pedidos", f"{orders:,}")
    c3.metric("Ticket medio", f"R$ {average_ticket:,.2f}")
    c4.metric("% entregas con retraso", f"{late_pct:.2f}%")
    c5.metric("Nota media de reseña", f"{avg_review:.2f} / 5")


# ---------------------------------------------------------------------------
# Funciones de gráficos. Cada una recibe datos ya filtrados.
# ---------------------------------------------------------------------------


def build_time_trend_figure(df: pd.DataFrame) -> tuple[go.Figure | None, list[str]]:
    """Prepara el gráfico de ingresos (barras) y pedidos (línea) por mes.

    Devuelve la figura (o ``None`` si no hay datos) y la lista de meses
    excluidos por incompletos (ver ``MIN_MONTH_SHARE_OF_MEDIAN``).
    """
    required = {"year", "month", "order_id", "revenue"}
    if df.empty or not required.issubset(df.columns):
        return None, []

    data = df[["year", "month", "order_id", "revenue"]].copy()
    data["revenue"] = pd.to_numeric(data["revenue"], errors="coerce").fillna(0)
    data["period"] = pd.to_datetime(
        {"year": data["year"], "month": data["month"], "day": 1},
        errors="coerce",
    )
    monthly = (
        data.dropna(subset=["period"])
        .groupby("period", as_index=False)
        .agg(orders=("order_id", "size"), revenue=("revenue", "sum"))
        .sort_values("period")
    )

    # Los bordes del dataset (p. ej. sep 2016 o sep-oct 2018) tienen muy pocos
    # pedidos: se excluyen para que no parezca una caída de ventas. El umbral
    # es relativo para que funcione también al filtrar un estado pequeño.
    min_orders = monthly["orders"].median() * MIN_MONTH_SHARE_OF_MEDIAN
    is_complete = monthly["orders"] >= min_orders
    excluded = monthly.loc[~is_complete, "period"].dt.strftime("%b %Y").tolist()
    monthly = monthly[is_complete]
    if monthly.empty:
        return None, excluded

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=monthly["period"],
            y=monthly["revenue"],
            name="Ingresos (R$)",
            hovertemplate="%{x|%b %Y}<br>Ingresos: R$ %{y:,.0f}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=monthly["period"],
            y=monthly["orders"],
            name="Pedidos",
            mode="lines+markers",
            hovertemplate="%{x|%b %Y}<br>Pedidos: %{y:,}<extra></extra>",
        ),
        secondary_y=True,
    )

    peak = monthly.loc[monthly["revenue"].idxmax()]
    fig.add_annotation(
        x=peak["period"],
        y=peak["revenue"],
        text=f"Pico: {peak['period']:%b %Y}",
        showarrow=True,
        arrowhead=2,
    )

    fig.update_layout(
        title="Ingresos y pedidos por mes",
        legend={"orientation": "h", "y": -0.2},
        margin=dict(t=50, b=40),
        hovermode="x unified",
    )
    fig.update_yaxes(title_text="Ingresos (R$)", secondary_y=False)
    fig.update_yaxes(title_text="Pedidos", secondary_y=True, showgrid=False)
    fig.update_xaxes(dtick="M2", tickformat="%b %Y", tickangle=-45)
    return fig, excluded


def chart_time_trend(df: pd.DataFrame) -> None:
    """US-07: tendencia temporal (ingresos y pedidos por mes)."""
    fig, excluded = build_time_trend_figure(df)
    if fig is None:
        st.info("No hay datos de pedidos por mes para los filtros seleccionados.")
        return

    st.plotly_chart(fig, width="stretch")
    if excluded:
        st.caption(
            "Meses incompletos excluidos (bordes del dataset, con muy pocos "
            f"pedidos): {', '.join(excluded)}."
        )


def build_customer_behavior_figure(
    df: pd.DataFrame,
) -> tuple[go.Figure | None, float, float]:
    """Prepara el gráfico de % de clientes y % de ingresos por nº de compras.

    Agrupa a los clientes en "1 compra", "2 compras" y "3+ compras".
    Devuelve la figura (o ``None`` si no hay datos), el % de clientes que
    repiten y el % de ingresos que aportan.
    """
    required = {"customer_unique_id", "orders", "revenue"}
    if df.empty or not required.issubset(df.columns):
        return None, 0.0, 0.0

    data = df[["customer_unique_id", "orders", "revenue"]].copy()
    data["orders"] = pd.to_numeric(data["orders"], errors="coerce")
    data["revenue"] = pd.to_numeric(data["revenue"], errors="coerce").fillna(0)
    data = data.dropna(subset=["orders"])
    if data.empty:
        return None, 0.0, 0.0

    data["segment"] = pd.cut(
        data["orders"],
        bins=[0, 1, 2, float("inf")],
        labels=CUSTOMER_SEGMENTS,
    )
    segments = (
        data.groupby("segment", observed=False)
        .agg(customers=("customer_unique_id", "size"), revenue=("revenue", "sum"))
        .reset_index()
    )

    total_customers = segments["customers"].sum()
    total_revenue = segments["revenue"].sum()
    segments["% de clientes"] = segments["customers"] / total_customers * 100
    segments["% de ingresos"] = (
        segments["revenue"] / total_revenue * 100 if total_revenue else 0.0
    )

    is_repeat = segments["segment"] != CUSTOMER_SEGMENTS[0]
    repeat_customers_pct = float(segments.loc[is_repeat, "% de clientes"].sum())
    repeat_revenue_pct = float(segments.loc[is_repeat, "% de ingresos"].sum())

    long = segments.melt(
        id_vars=["segment", "customers"],
        value_vars=["% de clientes", "% de ingresos"],
        var_name="Medida",
        value_name="Porcentaje",
    )
    fig = px.bar(
        long,
        x="segment",
        y="Porcentaje",
        color="Medida",
        barmode="group",
        text_auto=".1f",
        custom_data=["customers"],
        labels={"segment": "Compras por cliente", "Porcentaje": "%"},
        title="Clientes de 1 compra vs. clientes que repiten",
    )
    fig.update_traces(
        hovertemplate=(
            "%{x}<br>%{y:.1f}%<br>Clientes en el grupo: %{customdata[0]:,}"
            "<extra></extra>"
        ),
    )
    fig.update_layout(
        yaxis={"range": [0, 105], "ticksuffix": "%"},
        legend={"orientation": "h", "y": -0.2, "title": None},
        margin=dict(t=50, b=40),
    )
    return fig, repeat_customers_pct, repeat_revenue_pct


def chart_customer_behavior(df: pd.DataFrame) -> None:
    """US-07: comportamiento de clientes (1 compra vs. repetidores)."""
    fig, repeat_customers_pct, repeat_revenue_pct = build_customer_behavior_figure(df)
    if fig is None:
        st.info("No hay datos de clientes para los filtros seleccionados.")
        return

    st.plotly_chart(fig, width="stretch")
    st.caption(
        f"Solo el {repeat_customers_pct:.1f}% de los clientes repite compra, "
        f"pero aporta el {repeat_revenue_pct:.1f}% de los ingresos. "
        "Filtros: año de la primera compra y estado del último pedido."
    )


def build_revenue_by_state(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega ingresos y pedidos por estado de cliente.

    Devuelve una fila por UF (``state``, ``revenue``, ``orders``) ordenada de
    mayor a menor ingreso. Si faltan columnas o no hay datos, devuelve un
    DataFrame vacío.
    """
    required = {"customer_state", "revenue"}
    if df.empty or not required.issubset(df.columns):
        return pd.DataFrame()

    data = df[["customer_state", "revenue"]].copy()
    data["customer_state"] = data["customer_state"].astype(str).str.strip()
    data["revenue"] = pd.to_numeric(data["revenue"], errors="coerce").fillna(0)
    data = data[data["customer_state"] != ""]

    return (
        data.groupby("customer_state", as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("revenue", "size"))
        .rename(columns={"customer_state": "state"})
        .sort_values("revenue", ascending=False, ignore_index=True)
    )


def load_brazil_geojson() -> dict:
    """Carga los límites de los estados de Brasil incluidos en el repo."""
    with BRAZIL_GEOJSON_PATH.open(encoding="utf-8") as file:
        return json.load(file)


def _map_logger() -> logging.Logger:
    """Logger a fichero temporal para diagnosticar el render del mapa."""
    logger = logging.getLogger("olist.map")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(MAP_DEBUG_LOG, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        )
        logger.addHandler(handler)
    return logger


def _map_diagnostics(
    grouped: pd.DataFrame,
    geojson: dict,
    fig: go.Figure,
) -> tuple[pd.DataFrame, list[str]]:
    """Calcula qué color recibe cada estado y lo registra en el log.

    Sirve para comprobar si el mapa "se ve en blanco" porque muchos estados
    caen en el extremo casi blanco de la escala de color. Devuelve la tabla
    de diagnóstico y la lista de estados con color casi blanco.
    """
    logger = _map_logger()
    siglas = [feature["properties"]["sigla"] for feature in geojson["features"]]
    locations = list(fig.data[0].locations)
    z = np.asarray(fig.data[0].z, dtype=float)

    z_min = float(np.nanmin(z)) if z.size else 0.0
    z_max = float(np.nanmax(z)) if z.size else 0.0
    if z_max > z_min:
        normalized = (z - z_min) / (z_max - z_min)
    else:
        normalized = np.zeros_like(z)

    scale = "YlGnBu"
    colors = plotly_colors.sample_colorscale(scale, normalized.tolist(), colortype="rgb")
    rows = []
    for state, revenue, orders, z_value, color in zip(
        locations,
        grouped["revenue"],
        grouped["orders"],
        z,
        colors,
    ):
        rgb = [int(value) for value in re.findall(r"\d+", color)[:3]]
        luminance = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
        rows.append(
            {
                "estado": state,
                "ingresos": f"R$ {float(revenue):,.2f}",
                "pedidos": int(orders),
                "z_log10": round(float(z_value), 3),
                "color_rgb": color,
                "luminancia": round(luminance, 1),
                "visible_sobre_blanco": luminance <= 235,
            }
        )

    diagnostics = pd.DataFrame(rows)
    near_white = diagnostics.loc[
        ~diagnostics["visible_sobre_blanco"], "estado"
    ].tolist()
    missing_geometry = sorted(set(locations) - set(siglas))
    missing_data = sorted(set(siglas) - set(locations))

    logger.info("=== DIAGNÓSTICO DEL MAPA ===")
    logger.info(
        "GeoJSON: %d features | siglas=%s",
        len(siglas),
        ",".join(siglas),
    )
    logger.info(
        "Datos: %d estados con ingresos | sin geometría en el GeoJSON: %s",
        len(grouped),
        missing_geometry or "ninguno",
    )
    logger.info(
        "GeoJSON sin datos: %s", missing_data or "ninguno"
    )
    logger.info(
        "Ingresos: min=%.2f max=%.2f suma=%.2f",
        float(grouped["revenue"].min()),
        float(grouped["revenue"].max()),
        float(grouped["revenue"].sum()),
    )
    logger.info(
        "Color = log10(ingresos): min=%.3f max=%.3f | escala=%s",
        z_min,
        z_max,
        scale,
    )
    logger.info(
        "Colores casi blancos (luminancia>235): %d/%d -> %s",
        len(near_white),
        len(locations),
        near_white or "ninguno",
    )
    logger.info(
        "geo: projection=%s fitbounds=%s height=%s | colorbar=%s",
        fig.layout.geo.projection.type,
        fig.layout.geo.fitbounds,
        fig.layout.height,
        fig.layout.coloraxis.colorbar.ticktext,
    )
    logger.info(
        "Fichero de log: %s", MAP_DEBUG_LOG
    )
    return diagnostics, near_white


def chart_revenue_map(df: pd.DataFrame) -> None:
    """US-12: mapa coroplético de ingresos por estado de Brasil."""
    grouped = build_revenue_by_state(df)
    if grouped.empty:
        st.info("No hay datos de estado/ingresos para el mapa con estos filtros.")
        return

    try:
        geojson = load_brazil_geojson()
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"No se pudo cargar el mapa de Brasil: {exc}")
        return

    state_names = {
        feature["properties"]["sigla"]: feature["properties"]["name"]
        for feature in geojson["features"]
    }
    grouped = grouped.assign(
        state_name=grouped["state"].map(state_names).fillna(grouped["state"]),
        # Los ingresos están muy concentrados en SP: con escala lineal el
        # resto de estados queda casi blanco. El color usa log10(revenue)
        # para que todos sean visibles; el tooltip muestra el valor real.
        revenue_log=np.log10(grouped["revenue"].clip(lower=1)),
    )

    fig = px.choropleth(
        grouped,
        geojson=geojson,
        locations="state",
        featureidkey="properties.sigla",
        color="revenue_log",
        hover_name="state_name",
        custom_data=["state", "revenue", "orders"],
        color_continuous_scale="YlGnBu",
        labels={"revenue_log": "Ingresos (R$)"},
        title="Ingresos por estado",
    )
    fig.update_traces(
        # Gris oscuro: en tema Streamlit los bordes blancos se pierden
        # sobre estados claros de la escala YlGnBu.
        marker_line_color="#334155",
        marker_line_width=0.6,
        hovertemplate=(
            "<b>%{hovertext} (%{customdata[0]})</b><br>"
            "Ingresos: R$ %{customdata[1]:,.2f}<br>"
            "Pedidos: %{customdata[2]:,}"
            "<extra></extra>"
        ),
    )
    # Encuadre por geometrías del GeoJSON (no por códigos UF, que chocan
    # con ISO de países). Mercator mantiene la forma real de Brasil.
    fig.update_geos(
        fitbounds="geojson",
        visible=False,
        showframe=False,
        bgcolor="rgba(0,0,0,0)",
        projection_type="mercator",
    )
    fig.update_layout(
        height=760,
        margin=dict(t=50, l=0, r=0, b=0),
        coloraxis_colorbar=dict(
            title="Ingresos (R$)",
            tickvals=[4, 5, 6, 6.7],
            ticktext=["10 mil", "100 mil", "1 M", "5 M"],
        ),
    )
    diagnostics, near_white = _map_diagnostics(grouped, geojson, fig)

    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Escala de color logarítmica: los ingresos están muy concentrados en "
        "pocos estados y así se distinguen todos."
    )

    # US-12 (diagnóstico temporal): si el mapa se ve blanco, aquí se ve por qué.
    with st.expander("🐞 Diagnóstico del mapa (temporal)"):
        st.write(
            f"- GeoJSON: **{len(geojson['features'])}** estados\n"
            f"- Estados con datos: **{len(grouped)}**\n"
            f"- Escala de color: **YlGnBu** sobre `log10(ingresos)`\n"
            f"- Estados con color casi blanco (no se distinguen del fondo): "
            f"**{len(near_white)}/{len(diagnostics)}**"
            + (f" → `{', '.join(near_white)}`" if near_white else "")
        )
        st.dataframe(diagnostics, hide_index=True)
        st.caption(f"Log completo: `{MAP_DEBUG_LOG}`")


def chart_revenue_by_state(df: pd.DataFrame) -> None:
    """US-08: ingresos por estado (barras, ordenado desc)."""
    grouped = build_revenue_by_state(df)
    if grouped.empty:
        st.info("No hay datos para los filtros seleccionados.")
        return

    fig = px.bar(
        grouped,
        x="state",
        y="revenue",
        labels={"state": "Estado", "revenue": "Ingresos (R$)"},
        title="Ingresos por estado",
        text_auto=".2s",
    )
    fig.update_layout(
        xaxis={"categoryorder": "total descending", "tickangle": -45},
        margin=dict(t=50, b=40),
    )
    st.plotly_chart(fig, width="stretch")


def _format_city(city: str) -> str:
    """'rio de janeiro' -> 'Rio de Janeiro' (Olist guarda las ciudades en minúsculas)."""
    small_words = {"de", "da", "do", "das", "dos", "e"}
    words = str(city).strip().split()
    return " ".join(
        w if (i > 0 and w in small_words) else w.capitalize()
        for i, w in enumerate(words)
    )


def build_top_cities(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """Top ciudades del cliente por ingresos.

    Agrupa por ciudad **y** estado: en Olist hay ciudades con el mismo
    nombre en estados distintos (p. ej. "alvorada", en RS y TO).
    """
    needed = {"customer_city", "customer_state", "revenue"}
    if df.empty or not needed.issubset(df.columns):
        return pd.DataFrame()

    data = df.assign(revenue=pd.to_numeric(df["revenue"], errors="coerce").fillna(0))
    top = (
        data.groupby(["customer_city", "customer_state"], as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("revenue", "size"))
        .nlargest(top_n, "revenue")
    )
    top["city"] = (
        top["customer_city"].map(_format_city) + " (" + top["customer_state"] + ")"
    )
    return top[["city", "revenue", "orders"]].reset_index(drop=True)


def chart_top_cities(df: pd.DataFrame) -> None:
    """Top 10 ciudades por ingresos (barras horizontales)."""
    if not df.empty and "customer_city" not in df.columns:
        st.info(
            "Falta la columna `customer_city`: vuelve a ejecutar el ETL "
            "(`python main.py` o el botón **Actualizar datos**)."
        )
        return

    top = build_top_cities(df)
    if top.empty:
        st.info("No hay datos de ciudades para los filtros seleccionados.")
        return

    fig = px.bar(
        top.sort_values("revenue"),
        x="revenue",
        y="city",
        orientation="h",
        labels={"city": "Ciudad (estado)", "revenue": "Ingresos (R$)", "orders": "Pedidos"},
        title="Top 10 ciudades por ingresos",
        text_auto=".2s",
        hover_data={"orders": ":,"},
    )
    fig.update_layout(margin=dict(t=50, l=10, r=10))
    st.plotly_chart(fig, width="stretch")
    share = top["revenue"].sum() / pd.to_numeric(df["revenue"], errors="coerce").sum()
    st.caption(f"Estas 10 ciudades suman el {share:.1%} de los ingresos de la selección.")


def chart_top_sellers_categories(
    vendedores: pd.DataFrame,
    catalogo: pd.DataFrame,
) -> None:
    """US-08: top vendedores y categorías por ingresos (Top 10)."""
    tabs = st.tabs(["Top categorías", "Top vendedores"])

    with tabs[0]:
        if catalogo.empty or not {"category", "revenue"}.issubset(catalogo.columns):
            st.info("No hay datos de categorías para mostrar.")
        else:
            top_cat = (
                catalogo.assign(
                    category=catalogo["category"].fillna("unknown").astype(str),
                    revenue=pd.to_numeric(catalogo["revenue"], errors="coerce").fillna(0),
                )
                .groupby("category", as_index=False)["revenue"]
                .sum()
                .nlargest(10, "revenue")
                .sort_values("revenue", ascending=True)
            )
            fig = px.bar(
                top_cat,
                x="revenue",
                y="category",
                orientation="h",
                labels={"category": "Categoría (EN)", "revenue": "Ingresos (R$)"},
                title="Top 10 categorías por ingresos",
                text_auto=".2s",
            )
            fig.update_layout(
                yaxis={"categoryorder": "total ascending"},
                margin=dict(t=50, l=10, r=10),
            )
            st.plotly_chart(fig, width="stretch")

    with tabs[1]:
        if vendedores.empty or not {"seller_id", "revenue"}.issubset(vendedores.columns):
            st.info("No hay datos de vendedores para mostrar.")
        else:
            top_sellers = (
                vendedores.assign(
                    seller_id=vendedores["seller_id"].astype(str),
                    revenue=pd.to_numeric(vendedores["revenue"], errors="coerce").fillna(0),
                )
                .groupby("seller_id", as_index=False)["revenue"]
                .sum()
                .nlargest(10, "revenue")
                .sort_values("revenue", ascending=True)
            )
            fig = px.bar(
                top_sellers,
                x="revenue",
                y="seller_id",
                orientation="h",
                labels={"seller_id": "Seller ID", "revenue": "Ingresos (R$)"},
                title="Top 10 vendedores por ingresos",
                text_auto=".2s",
            )
            fig.update_layout(
                yaxis={"categoryorder": "total ascending"},
                margin=dict(t=50, l=10, r=10),
            )
            st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------------------
# US-11: tabla resumen por estado con descarga CSV.
# ---------------------------------------------------------------------------


def build_state_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Resume ``entregas_retrasos`` por estado con los mismos KPIs de US-01.

    Una fila por estado. Las columnas quedan numéricas para que la tabla
    se pueda ordenar bien al hacer clic en la cabecera.
    """
    needed = {"customer_state", "revenue", "is_late", "review_score"}
    if df.empty or not needed.issubset(df.columns):
        return pd.DataFrame()

    data = df.assign(
        revenue=pd.to_numeric(df["revenue"], errors="coerce").fillna(0),
        is_late=pd.to_numeric(df["is_late"], errors="coerce"),
        review_score=pd.to_numeric(df["review_score"], errors="coerce"),
    )
    summary = (
        data.groupby("customer_state")
        .agg(
            orders=("revenue", "size"),
            revenue=("revenue", "sum"),
            # mean() ignora los nulos: pedidos no entregados / sin reseña.
            late_pct=("is_late", "mean"),
            avg_review=("review_score", "mean"),
        )
        .reset_index()
    )
    summary["average_ticket"] = summary["revenue"] / summary["orders"]
    summary["late_pct"] = summary["late_pct"] * 100
    summary = summary.rename(columns={"customer_state": "state"})

    columns = ["state", "orders", "revenue", "average_ticket", "late_pct", "avg_review"]
    return summary[columns].sort_values("revenue", ascending=False, ignore_index=True)


def render_summary_table(df: pd.DataFrame) -> None:
    """Muestra la tabla resumen por estado y el botón para descargarla."""
    summary = build_state_summary(df)
    if summary.empty:
        st.info("No hay datos para la tabla resumen con los filtros seleccionados.")
        return

    st.dataframe(
        summary,
        hide_index=True,
        column_config={
            "state": st.column_config.TextColumn("Estado"),
            "orders": st.column_config.NumberColumn("Pedidos", format="%d"),
            "revenue": st.column_config.NumberColumn("Ingresos (R$)", format="%.2f"),
            "average_ticket": st.column_config.NumberColumn(
                "Ticket medio (R$)", format="%.2f"
            ),
            "late_pct": st.column_config.NumberColumn("% con retraso", format="%.2f%%"),
            "avg_review": st.column_config.NumberColumn("Nota media", format="%.2f"),
        },
    )
    st.caption("Haz clic en una cabecera para ordenar. Respeta los filtros de la barra lateral.")
    st.download_button(
        "Descargar CSV",
        data=summary.round(2).to_csv(index=False).encode("utf-8"),
        file_name="olist_resumen_por_estado.csv",
        mime="text/csv",
    )


def render_charts(filtered: dict[str, pd.DataFrame]) -> None:
    """Renderiza la zona de gráficos."""
    st.subheader("Gráficos")

    st.markdown("#### Distribución geográfica de ingresos")
    chart_revenue_map(filtered.get("entregas_retrasos", pd.DataFrame()))

    left, right = st.columns(2)

    with left:
        st.markdown("#### Tendencia temporal")
        chart_time_trend(filtered.get("entregas_retrasos", pd.DataFrame()))

        st.markdown("#### Comportamiento de clientes")
        chart_customer_behavior(filtered.get("clientes_actividad", pd.DataFrame()))

    with right:
        st.markdown("#### Ingresos por estado")
        chart_revenue_by_state(filtered.get("entregas_retrasos", pd.DataFrame()))

        st.markdown("#### Top ciudades")
        chart_top_cities(filtered.get("entregas_retrasos", pd.DataFrame()))

        st.markdown("#### Top vendedores y categorías")
        chart_top_sellers_categories(
            filtered.get("vendedores", pd.DataFrame()),
            filtered.get("catalogo_productos", pd.DataFrame()),
        )


# ---------------------------------------------------------------------------
# US-11: botón para volver a ejecutar el ETL desde el dashboard.
# ---------------------------------------------------------------------------


def render_etl_button() -> None:
    """Botón en la barra lateral que regenera los CSV de ``output/``.

    Si el ETL va bien, borra la caché y recarga la página para leer los
    CSV nuevos. Si falla (por ejemplo, MySQL apagado), muestra el error
    sin romper el dashboard: los CSV anteriores siguen ahí.
    """
    st.sidebar.header("Datos")

    # Tras st.rerun() se pierde lo mostrado antes, así que guardamos
    # el aviso de éxito en session_state y lo enseñamos en la nueva carga.
    if st.session_state.pop("etl_success", False):
        st.sidebar.success("Datos actualizados desde MySQL.")

    if not st.sidebar.button("Actualizar datos (ETL)"):
        return

    # Import aquí: solo hace falta (y solo conecta a MySQL) al pulsar.
    from src.olist_ETL import run_etl

    try:
        with st.spinner("Ejecutando el ETL... puede tardar un minuto."):
            run_etl()
    except Exception as exc:  # noqa: BLE001 - cualquier fallo se muestra al usuario
        st.sidebar.error(
            f"No se pudo actualizar: {exc}\n\n"
            "Comprueba que MySQL está en marcha. Se siguen mostrando los datos anteriores."
        )
        return

    st.cache_data.clear()
    st.session_state["etl_success"] = True
    st.rerun()


def main() -> None:
    """Punto de entrada del dashboard."""
    st.set_page_config(page_title="Dashboard Olist", layout="wide")
    st.title("📊 Dashboard Olist")
    st.caption("Análisis de pedidos, clientes, vendedores y entregas.")

    # Antes de comprobar output/: si está vacío, el botón permite generarlo.
    render_etl_button()

    if not output_has_csv():
        st.warning(
            "La carpeta `output/` está vacía o no contiene CSVs. "
            "Ejecuta `python main.py` o pulsa **Actualizar datos (ETL)** "
            "en la barra lateral para generar los datasets."
        )
        st.stop()

    datasets = load_datasets()
    if not datasets:
        st.warning(
            "No se pudo cargar ningún dataset. Ejecuta `python main.py` primero."
        )
        st.stop()

    filters = build_filters(datasets)
    filtered = {
        key: apply_filters(df, key, filters) for key, df in datasets.items()
    }

    st.subheader("KPIs principales")
    entregas = filtered.get("entregas_retrasos")
    if entregas is None:
        st.error(
            "No se pudo cargar `output/entregas_retrasos.csv`. "
            "Los KPIs dependen de este dataset (US-01)."
        )
    else:
        render_kpis(entregas)
        st.caption(
            f"Mostrando {len(entregas):,} pedidos tras aplicar filtros."
        )

    render_charts(filtered)

    st.subheader("Resumen por estado")
    render_summary_table(filtered.get("entregas_retrasos", pd.DataFrame()))


if __name__ == "__main__":
    main()
