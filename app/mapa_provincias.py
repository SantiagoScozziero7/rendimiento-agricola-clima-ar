"""Mapa interactivo de provincias argentinas para el dashboard de Streamlit.

Cruza los datos de producción agrícola (df_recortado.csv) con los polígonos
de provincias de la API Georef (datos.gob.ar, CC-BY 4.0) para mostrar un mapa
coroplético: al hacer click en una provincia, se despliega un panel con su
detalle (ranking de cultivos, rendimiento promedio, evolución temporal).
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

GEOJSON_PATH = Path(__file__).resolve().parent.parent / "data" / "raw" / "provincias.geojson"


def normalizar(nombre: str) -> str:
    """Normaliza un nombre de provincia para comparar dataset y GeoJSON.

    Pasa a mayúsculas y quita tildes. Se usa SOLO como clave de comparación
    interna: el nombre que termina usándose para el cruce con Plotly es
    siempre el texto original del GeoJSON (ver `mapear_a_nombres_geojson`),
    porque `featureidkey` necesita matchear carácter a carácter.

    Args:
        nombre: Nombre de provincia, en cualquier capitalización/acentuación.

    Returns:
        Nombre en mayúsculas, sin tildes, con espacios al borde recortados.
    """
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", nombre) if unicodedata.category(c) != "Mn"
    )
    return sin_tildes.upper().strip()


@st.cache_data
def cargar_geojson() -> dict:
    """Lee el GeoJSON de provincias argentinas guardado en el repo.

    Cada feature trae `properties.nombre` en formato título, con tildes
    (p. ej. 'Córdoba', 'Neuquén').
    """
    with open(GEOJSON_PATH, encoding="utf-8") as f:
        return json.load(f)


def mapear_a_nombres_geojson(nombres_dataset: list[str], geojson: dict) -> dict[str, str | None]:
    """Resuelve, para cada nombre de provincia del dataset, el 'nombre' exacto del GeoJSON.

    El cruce se hace comparando versiones normalizadas (sin tildes, en
    mayúsculas) de ambos lados, pero el valor que se devuelve es el string
    **original** del GeoJSON (con su acentuación/capitalización real), porque
    `featureidkey='properties.nombre'` necesita matchear carácter a carácter,
    no una versión normalizada. Comparar solo un lado normalizado contra el
    otro sin normalizar (el bug original de este módulo) deja el mapa
    completamente en blanco.

    Args:
        nombres_dataset: Nombres de provincia tal como aparecen en el dataset.
        geojson: GeoJSON de provincias (de `cargar_geojson()`).

    Returns:
        Diccionario {nombre_del_dataset: nombre_exacto_del_geojson}. El valor
        es ``None`` si no se encontró ninguna coincidencia (por ejemplo,
        "Tierra del Fuego" si el GeoJSON usa el nombre oficial completo).
    """
    geo_por_normalizado = {
        normalizar(f["properties"]["nombre"]): f["properties"]["nombre"]
        for f in geojson["features"]
    }

    mapeo = {}
    for nombre in nombres_dataset:
        clave = normalizar(nombre)
        if clave in geo_por_normalizado:
            mapeo[nombre] = geo_por_normalizado[clave]
            continue
        # Fallback: nombres oficiales largos (p. ej. Tierra del Fuego) empiezan
        # igual que la versión corta que suele usarse en datasets de producción.
        coincidencia = next(
            (v for k, v in geo_por_normalizado.items() if k.startswith(clave)), None
        )
        mapeo[nombre] = coincidencia
    return mapeo


def resumen_por_provincia(
    df: pd.DataFrame, geojson: dict, columna_valor: str = "rendimiento_kgxha"
) -> pd.DataFrame:
    """Agrega el dataset a nivel provincia: valor promedio + cultivo dominante.

    Args:
        df: DataFrame con, al menos, las columnas 'provincia', 'cultivo' y
            `columna_valor`.
        geojson: GeoJSON de provincias, usado para resolver el nombre exacto
            de cruce (ver `mapear_a_nombres_geojson`).
        columna_valor: Columna numérica a promediar por provincia
            (por defecto, el rendimiento).

    Returns:
        DataFrame con una fila por provincia: 'provincia', 'nombre_geojson'
        (clave exacta de cruce con el GeoJSON, o ``None`` si no se encontró),
        el promedio de `columna_valor`, y 'cultivo_principal'.
    """
    resumen = (
        df.groupby("provincia")
        .agg(
            valor_promedio=(columna_valor, "mean"),
            cultivo_principal=(
                "cultivo",
                lambda s: s.mode().iloc[0] if not s.mode().empty else None,
            ),
        )
        .reset_index()
    )
    mapeo = mapear_a_nombres_geojson(resumen["provincia"].tolist(), geojson)
    resumen["nombre_geojson"] = resumen["provincia"].map(mapeo)
    return resumen


def render_mapa(df: pd.DataFrame, columna_valor: str = "rendimiento_kgxha") -> None:
    """Dibuja el mapa coroplético y, al hacer click, el detalle de la provincia.

    Args:
        df: Dataset completo (una fila por cultivo-departamento-año).
        columna_valor: Variable a colorear en el mapa (por defecto, rendimiento).
    """
    geojson = cargar_geojson()
    resumen = resumen_por_provincia(df, geojson, columna_valor)

    sin_match = resumen[resumen["nombre_geojson"].isna()]["provincia"].tolist()
    if sin_match:
        st.warning(
            "No se encontró polígono en el GeoJSON para: "
            + ", ".join(sin_match)
            + ". Esas provincias no se van a pintar en el mapa."
        )
    resumen_valido = resumen.dropna(subset=["nombre_geojson"]).reset_index(drop=True)

    if resumen_valido.empty:
        st.error("Ninguna provincia del dataset pudo cruzarse con el GeoJSON. Revisá los nombres.")
        return

    fig = px.choropleth(
        resumen_valido,
        geojson=geojson,
        locations="nombre_geojson",
        featureidkey="properties.nombre",
        color="valor_promedio",
        color_continuous_scale="YlGn",
        hover_name="provincia",
        hover_data={"nombre_geojson": False, "cultivo_principal": True},
        labels={"valor_promedio": columna_valor},
    )
    fig.update_geos(fitbounds="locations", visible=False)  # visible=True SOLO para diagnóstico
    fig.update_layout(margin=dict(l=0, r=0, t=30, b=0))

    evento = st.plotly_chart(
        fig,
        on_select="rerun",
        selection_mode="points",
        key="mapa_provincias",
    )

    puntos = evento.selection.points if evento and evento.selection else []
    if not puntos:
        st.info("Hacé click en una provincia del mapa para ver su detalle.")
        return

    idx = puntos[0].get("point_index", puntos[0].get("point_number"))
    provincia_sel = resumen_valido.iloc[idx]["provincia"]
    _mostrar_detalle(df, provincia_sel, columna_valor)


def _mostrar_detalle(df: pd.DataFrame, provincia: str, columna_valor: str) -> None:
    """Panel de detalle para la provincia seleccionada: ranking y evolución."""
    sub = df[df["provincia"] == provincia]

    st.subheader(f"📍 {provincia}")
    col1, col2 = st.columns(2)
    col1.metric(f"{columna_valor} promedio", f"{sub[columna_valor].mean():,.0f}")
    col2.metric("Cultivos distintos", sub["cultivo"].nunique())

    ranking = (
        sub.groupby("cultivo")["produccion_tm"].sum().sort_values(ascending=False).head(5)
        if "produccion_tm" in sub.columns
        else sub.groupby("cultivo")[columna_valor].mean().sort_values(ascending=False).head(5)
    )
    st.bar_chart(ranking)

    evolucion = sub.groupby("año")[columna_valor].mean()
    st.line_chart(evolucion)
