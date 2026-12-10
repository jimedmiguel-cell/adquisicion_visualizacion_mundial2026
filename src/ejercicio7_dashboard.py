from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Estadios Mundial 2026", layout="wide")

RAIZ = Path(__file__).resolve().parent.parent
RUTA_PARTIDOS = RAIZ / "partidosWC26.xlsx"
RUTA_ESTADIOS = RAIZ / "estadiosWC2026_coordenadas.xlsx"


@st.cache_data
def cargar_datos():
    df_p = pd.read_excel(RUTA_PARTIDOS)
    df_e = pd.read_excel(RUTA_ESTADIOS)

    # Calcular goles totales por partido
    df_p["goles_partido"] = (
        pd.to_numeric(df_p["marcador_local"], errors="coerce").fillna(0)
        + pd.to_numeric(df_p["marcador_visitante"], errors="coerce").fillna(0)
    )

    # Cruzar partidos con las coordenadas de cada estadio
    df = df_p.merge(
        df_e[["estadio", "latitud", "longitud"]],
        on="estadio",
        how="left",
    )
    return df


df = cargar_datos()

st.title("Mundial 2026: Partidos y Goles por Estadio")

# Selector de ronda en la barra lateral
rondas = ["Todas las rondas"] + sorted(df["ronda"].dropna().unique().tolist())
ronda_seleccionada = st.sidebar.selectbox("Selecciona la ronda:", rondas)

if ronda_seleccionada != "Todas las rondas":
    df_filtrado = df[df["ronda"] == ronda_seleccionada]
else:
    df_filtrado = df

# Agrupar por estadio: partidos jugados y goles marcados
resumen = (
    df_filtrado.groupby(["estadio", "ciudad_partido", "pais_partido", "latitud", "longitud"], as_index=False)
    .agg(
        partidos_jugados=("index_partido", "count"),
        goles_marcados=("goles_partido", "sum"),
    )
)

# Mapa de burbujas centrado en America
fig = px.scatter_geo(
    resumen,
    lat="latitud",
    lon="longitud",
    size="partidos_jugados",
    color="goles_marcados",
    hover_name="estadio",
    hover_data={
        "ciudad_partido": True,
        "pais_partido": True,
        "partidos_jugados": True,
        "goles_marcados": True,
        "latitud": False,
        "longitud": False,
    },
    color_continuous_scale="YlOrRd",
    size_max=40,
    scope="north america",
    title=f"Distribución por estadio ({ronda_seleccionada})",
    labels={
        "partidos_jugados": "Partidos jugados",
        "goles_marcados": "Goles marcados",
        "ciudad_partido": "Ciudad",
        "pais_partido": "País",
    },
)

fig.update_geos(
    showcountries=True,
    countrycolor="lightgray",
    showland=True,
    landcolor="#f7f7f7",
    showocean=True,
    oceancolor="#e6f2ff",
)
fig.update_layout(margin={"r": 0, "t": 50, "l": 0, "b": 0}, height=600)

st.plotly_chart(fig, use_container_width=True)

# Tabla resumen debajo del mapa
st.subheader("Detalle por estadio")
st.dataframe(
    resumen[["estadio", "ciudad_partido", "pais_partido", "partidos_jugados", "goles_marcados"]]
    .sort_values("goles_marcados", ascending=False),
    use_container_width=True,
    hide_index=True,
)