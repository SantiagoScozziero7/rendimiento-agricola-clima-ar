"""Dashboard principal del proyecto Agro-Clima.

Punto de entrada de la app de Streamlit. Carga los datos una sola vez
(cacheados), arma los filtros de la barra lateral y llama a cada sección
del dashboard (mapa interactivo, KPIs, rankings, etc.).

Correr con: streamlit run app/dashboard.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from mapa_provincias import render_mapa

RUTA_DATOS = "data/processed/df_recortado.csv"


@st.cache_data
def cargar_datos(ruta: str) -> pd.DataFrame:
    """Carga el dataset procesado, cacheado para no releerlo en cada interacción.

    Args:
        ruta: Ruta al CSV procesado (relativa a la raíz del repo).

    Returns:
        DataFrame con una fila por cultivo-departamento-año.
    """
    return pd.read_csv(ruta)


def main() -> None:
    """Arma la página: configuración, filtros y secciones del dashboard."""
    st.set_page_config(page_title="Agro-Clima Argentina", layout="wide")
    st.title("🌾 Rendimiento agrícola y clima en Argentina (1981–2024)")

    df = cargar_datos(RUTA_DATOS)

    # --- Filtros en la barra lateral ---
    st.sidebar.header("Filtros")
    cultivos = sorted(df["cultivo"].unique())
    cultivo_sel = st.sidebar.multiselect("Cultivo", cultivos, default=cultivos)

    años = sorted(df["año"].unique())
    rango_años = st.sidebar.slider(
        "Rango de años",
        min_value=int(min(años)),
        max_value=int(max(años)),
        value=(int(min(años)), int(max(años))),
    )

    df_filtrado = df[
        df["cultivo"].isin(cultivo_sel) & df["año"].between(rango_años[0], rango_años[1])
    ]

    if df_filtrado.empty:
        st.warning("No hay datos para los filtros seleccionados.")
        return

    # --- KPIs generales ---
    col1, col2, col3 = st.columns(3)
    col1.metric("Filas filtradas", f"{len(df_filtrado):,}")
    col2.metric("Rendimiento promedio (kg/ha)", f"{df_filtrado['rendimiento_kgxha'].mean():,.0f}")
    col3.metric("Provincias representadas", df_filtrado["provincia"].nunique())

    # --- Mapa interactivo ---
    st.header("Distribución geográfica")
    render_mapa(df_filtrado, columna_valor="rendimiento_kgxha")

    # TODO: portar acá el resto de las secciones de Dashboard_Agricola_Argentina.ipynb
    # (rankings de cultivos, heatmap cultivo x provincia, correlación climática, etc.)


if __name__ == "__main__":
    main()
