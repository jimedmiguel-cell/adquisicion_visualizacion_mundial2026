import os
import re
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


ruta_datasets = os.path.join("datasets_wc26", "datasetsWC26")

if not os.path.exists(ruta_datasets):
    ruta_datasets = "."

raw_dfs = {}
for file in os.listdir(ruta_datasets):
    if file.endswith(".csv"):
        file_path = os.path.join(ruta_datasets, file)
        try:
            df_temp = pd.read_csv(file_path, sep=";", encoding="utf-8-sig")
            if len(df_temp.columns) == 1:
                df_temp = pd.read_csv(file_path, sep=",", encoding="utf-8-sig")
        except Exception:
            df_temp = pd.read_csv(file_path, sep=",", encoding="utf-8-sig")

        df_temp.columns = df_temp.columns.str.strip()
        raw_dfs[file] = df_temp


#Cargamos todos los archivos almacenados en la carpeta para poder limpiar sus datos

df_matches_raw = raw_dfs["matches_mundial2026.csv"]
df_teams_raw = (
    raw_dfs["2026nationalteams.csv"]
    .dropna(subset=["team_id"])
    .drop_duplicates(subset=["team_id"])
)
df_stages_raw = raw_dfs["tournament_stages.csv"]
df_referees_raw = raw_dfs["index_referees.csv"]
df_squads_raw = raw_dfs["2026squads_and_players.csv"]
df_stats_raw = raw_dfs["2026player_stats.csv"].drop(
    columns=["Unnamed: 18"], errors="ignore"
)
df_register_raw = raw_dfs["2026match_register.csv"]

#
map_teams = dict(zip(df_teams_raw["team_id"], df_teams_raw["team_name"]))
map_stages = dict(zip(df_stages_raw["stage_id"], df_stages_raw["stage_name"]))
map_referees = dict(
    zip(df_referees_raw["referee_id"], df_referees_raw["name"])
)


def normalizar_fecha_mundial(fecha_str):
    if pd.isna(fecha_str):
        return None
    fecha_str = str(fecha_str).strip()

    # ISO
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", fecha_str)
    if m:
        y, m_num, d = m.groups()
        return f"{int(d):02d}/{int(m_num):02d}/{y}"

    # Puntos
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", fecha_str)
    if m:
        d, m_num, y = m.groups()
        return f"{int(d):02d}/{int(m_num):02d}/{y}"

    # Guiones con texto
    m = re.search(
        r"(\d{1,2})-([a-zA-Z]{3})-(\d{2,4})", fecha_str, re.IGNORECASE
    )
    if m:
        d, m_txt, y = m.groups()
        y_full = f"20{y}" if len(y) == 2 else y
        meses = {"jun": 6, "jul": 7, "may": 5}
        m_num = meses.get(m_txt.lower(), 6)
        return f"{int(d):02d}/{m_num:02d}/{y_full}"

    # Barras /
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", fecha_str)
    if m:
        n1, n2, y = map(int, m.groups())
        if n2 in [6, 7]:
            return f"{n1:02d}/{n2:02d}/{y}"
        elif n1 in [6, 7]:
            return f"{n2:02d}/{n1:02d}/{y}"

    # Texto
    try:
        dt = pd.to_datetime(fecha_str, errors="coerce")
        if pd.notna(dt):
            return dt.strftime("%d/%m/%Y")
    except Exception:
        pass

    return fecha_str


# Creamos el DataFrame de PARTIDOS: 13 Columnas + index_partido
partidos = pd.DataFrame()
partidos["index_partido"] = df_matches_raw["match_id"]
partidos["fecha_partido"] = df_matches_raw["date"].apply(
    normalizar_fecha_mundial
)
partidos["ronda"] = df_matches_raw["stage_id"].map(map_stages).fillna("Grupos")
partidos["estadio"] = "Estadio Mundial 2026"
partidos["ciudad_partido"] = "Ciudad Sede"
partidos["pais_partido"] = "Norteamérica"
partidos["seleccion_local"] = df_matches_raw["home_team_id"].map(map_teams)
partidos["seleccion_visitante"] = df_matches_raw["away_team_id"].map(map_teams)
partidos["marcador_local"] = pd.to_numeric(
    df_matches_raw["home_score"], errors="coerce"
).fillna(0)
partidos["marcador_visitante"] = pd.to_numeric(
    df_matches_raw["away_score"], errors="coerce"
).fillna(0)
partidos["prorroga"] = np.where(
    df_matches_raw["result_type"] == "ExtraTime", "SI", "NO"
)
partidos["penalty_local"] = (
    pd.to_numeric(df_matches_raw["home_penalty_score"], errors="coerce")
    .fillna(0)
    .astype(int)
)
partidos["penalty_visitante"] = (
    pd.to_numeric(df_matches_raw["away_penalty_score"], errors="coerce")
    .fillna(0)
    .astype(int)
)
partidos["arbitro_partido"] = (
    df_matches_raw["referee_id"].map(map_referees).fillna("Por determinar")
)


# Ahora creamos el DataFrame de JUGADORES 15 Columnas + index nombre_jugador
df_players_merged = pd.merge(
    df_squads_raw,
    df_stats_raw[
        [
            "player_id",
            "matches_played",
            "minutes_played",
            "goals",
            "assists",
            "shots",
            "yellow_cards",
            "red_cards",
            "clean_sheets",
            "saves",
            "goals_conceded",
            "average_rating",
        ]
    ],
    on="player_id",
    how="left",
)

jugadores = pd.DataFrame()
jugadores["nombre_jugador"] = df_players_merged["player_name"]
jugadores["seleccion_nacional"] = df_players_merged["team_id"].map(map_teams)
jugadores["club_jugador"] = df_players_merged["club_team"]
jugadores["partidos_seleccion"] = pd.to_numeric(
    df_players_merged["caps"], errors="coerce"
).fillna(0)
jugadores["posicion"] = df_players_merged["position"]
jugadores["valor_mercado"] = pd.to_numeric(
    df_players_merged["market_value_eur"], errors="coerce"
)
jugadores["partidos_jugados"] = pd.to_numeric(
    df_players_merged["matches_played"], errors="coerce"
).fillna(0)
jugadores["minutos_jugados"] = pd.to_numeric(
    df_players_merged["minutes_played"], errors="coerce"
).fillna(0)
jugadores["goles"] = pd.to_numeric(
    df_players_merged["goals"], errors="coerce"
).fillna(0)
jugadores["asistencias"] = pd.to_numeric(
    df_players_merged["assists"], errors="coerce"
).fillna(0)
jugadores["tiros"] = pd.to_numeric(
    df_players_merged["shots"], errors="coerce"
).fillna(0)
jugadores["tarjetas_amarillas"] = pd.to_numeric(
    df_players_merged["yellow_cards"], errors="coerce"
).fillna(0)
jugadores["tarjetas_rojas"] = pd.to_numeric(
    df_players_merged["red_cards"], errors="coerce"
).fillna(0)
jugadores["paradas"] = pd.to_numeric(
    df_players_merged["saves"], errors="coerce"
).fillna(0)
jugadores["goles_concedidos"] = pd.to_numeric(
    df_players_merged["goals_conceded"], errors="coerce"
).fillna(0)
jugadores["calificacion_media"] = pd.to_numeric(
    df_players_merged["average_rating"], errors="coerce"
)


# Creamos el último DataFrame EVENTOS: 5 Columnas + index_evento
map_player_name = dict(
    zip(df_squads_raw["player_id"], df_squads_raw["player_name"])
)

eventos = pd.DataFrame()
eventos["index_evento"] = df_register_raw["event_id"]
eventos["minuto_evento"] = pd.to_numeric(
    df_register_raw["minute"], errors="coerce"
)
eventos["index_partido"] = df_register_raw["match_id"]
eventos["nombre_jugador"] = df_register_raw["player_id"].map(map_player_name)
eventos["tipo_evento"] = df_register_raw["event_type"]
eventos["seleccion_evento"] = df_register_raw["team_id"].map(map_teams)


# filtramos los datos anómalos
minutos_invalidos = (eventos["minuto_evento"] < 1) | (
    eventos["minuto_evento"] > 130
)
eventos.loc[minutos_invalidos, "minuto_evento"] = np.nan

partidos = partidos.drop_duplicates().reset_index(drop=True)
jugadores = jugadores.drop_duplicates(subset=["nombre_jugador"]).reset_index(
    drop=True
)
eventos = eventos.drop_duplicates().reset_index(drop=True)


"""
Realizamos la imputación de los datos faltantes
"""

# Valor_mercado -> imputación por la MEDIA de todos los jugadores de la misma selección del jugador a imputar
media_valor_sel = jugadores.groupby("seleccion_nacional")[
    "valor_mercado"
].transform("mean")
jugadores["valor_mercado"] = jugadores["valor_mercado"].fillna(media_valor_sel)
jugadores["valor_mercado"] = jugadores["valor_mercado"].fillna(
    jugadores["valor_mercado"].mean()
)

# Calificacion_media: imputación por REGRESIÓN (correlaciones y estadísticas)
# En este caso, se distingue entre los porteros y los demás jugadores.
es_portero = jugadores["posicion"].str.contains(
    "Portero|GK|Goalkeeper", case=False, na=False
)
features_campo = [
    "goles",
    "asistencias",
    "tarjetas_amarillas",
    "tarjetas_rojas",
]
features_portero = [
    "paradas",
    "goles_concedidos",
    "tarjetas_amarillas",
    "tarjetas_rojas",
]


def imputar_regresion(df_sub, features):
    """
    Función que realiza la imputación de los datos por regresión
    """
    df_sub = df_sub.copy()
    train = df_sub[df_sub["calificacion_media"].notna()]
    pred = df_sub[df_sub["calificacion_media"].isna()]

    if not pred.empty and not train.empty:
        model = LinearRegression()
        model.fit(train[features], train["calificacion_media"])
        preds = model.predict(pred[features])
        df_sub.loc[df_sub["calificacion_media"].isna(), "calificacion_media"] = (
            preds
        )

    return df_sub["calificacion_media"]


jugadores.loc[~es_portero, "calificacion_media"] = imputar_regresion(
    jugadores[~es_portero], features_campo
)
jugadores.loc[es_portero, "calificacion_media"] = imputar_regresion(
    jugadores[es_portero], features_portero
)


# minuto_evento: imputación por interpolación (evaluando eventos previos y posteriores del mimso partido)
eventos = eventos.sort_values(
    by=["index_partido", "index_evento"]
).reset_index(drop=True)

eventos["minuto_evento"] = (
    eventos.groupby("index_partido")["minuto_evento"]
    .transform(lambda group: group.interpolate(method="linear")) # interpolación lineal
    .bfill()
    .ffill()
)
eventos["minuto_evento"] = eventos["minuto_evento"].round().astype(int)


# =============================================================================
# PASO 8: Exportación a Excel
# =============================================================================
partidos.set_index("index_partido").to_excel("partidosWC26.xlsx")
jugadores.set_index("nombre_jugador").to_excel("jugadoresWC2026.xlsx")
eventos.set_index("index_evento").to_excel("eventosWC26.xlsx")

print("Los ficheros Excel se han generado correctamente.")
print("Mostramos las primeras 5 líneas de los dataframes 'partidos', 'jugadores' y 'eventos'")
print(partidos.head(5))
print('-'*50)
print(jugadores.head(5))
print('-'*50)
print(eventos.head(5))
print('-'*50)