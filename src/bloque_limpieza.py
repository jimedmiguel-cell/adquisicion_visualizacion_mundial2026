import os
import re
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

# Definimos la ruta 
ruta_datasets = os.path.join("datasets_wc26", "datasetsWC26")

if not os.path.exists(ruta_datasets):
    ruta_datasets = "."

print(f"Leyendo datasets desde la ruta: {os.path.abspath(ruta_datasets)}")

raw_dfs = {}
for file in os.listdir(ruta_datasets):
    """
    Debido a que los archivos a tratar proceden de diversas fuentes, los separadores pueden ser ',' o ';' e 
    introducen caracteres de control (marcadores), por ello usamos el enocding=utf-8-sig
    """
    if file.endswith(".csv"):
        file_path = os.path.join(ruta_datasets, file)
        try:
            df_temp = pd.read_csv(file_path, sep=";", encoding="utf-8-sig")
            if len(df_temp.columns) == 1:
                # si detecta que la tabla tiene una única columna integrada, las sepaar con ','
                df_temp = pd.read_csv(file_path, sep=",", encoding="utf-8-sig")
        except Exception:
            df_temp = pd.read_csv(file_path, sep=",", encoding="utf-8-sig")

        df_temp.columns = df_temp.columns.str.strip()
        raw_dfs[file] = df_temp

# Carga de datasets individuales
df_matches_raw = raw_dfs.get("matches_mundial2026.csv", pd.DataFrame())
df_teams_raw = (
    raw_dfs.get("2026nationalteams.csv", pd.DataFrame())
    .dropna(subset=["team_id"])
    .drop_duplicates(subset=["team_id"])
)
df_stages_raw = raw_dfs.get("tournament_stages.csv", pd.DataFrame())
df_referees_raw = raw_dfs.get("index_referees.csv", pd.DataFrame())
df_squads_raw = raw_dfs.get("2026squads_and_players.csv", pd.DataFrame())
df_stats_raw = raw_dfs.get("2026player_stats.csv", pd.DataFrame()).drop(
    columns=["Unnamed: 18"], errors="ignore"
)
df_register_raw = raw_dfs.get("2026match_register.csv", pd.DataFrame())
df_venues_raw = (
    raw_dfs.get("worldcup_venues.csv", pd.DataFrame())
    .dropna(subset=["venue_id"])
    .drop_duplicates(subset=["venue_id"])
)

"""
Para agilizar los cruces entre las tablas y facilitar el acceso a los datos, realizamos
mapeos, extrayendo las tablas auxiliares y construyendo diccionarios clave-valor
"""
map_teams = dict(zip(df_teams_raw["team_id"], df_teams_raw["team_name"]))
map_stages = dict(zip(df_stages_raw["stage_id"], df_stages_raw["stage_name"]))
map_referees = dict(zip(df_referees_raw["referee_id"], df_referees_raw["name"]))

map_stadiums = dict(zip(df_venues_raw["venue_id"], df_venues_raw["stadium_name"]))
map_cities = dict(zip(df_venues_raw["venue_id"], df_venues_raw["city"]))
map_countries = dict(zip(df_venues_raw["venue_id"], df_venues_raw["country"]))

"""
Normalización de fechas (REGEX) según el formato: dd/mmmm/aa
Detectamos 4 patrones posibles a corregir:
    - YYYY-MM-DD
    - DD.MM.YYYY
    - DD-MMM-YY o DD-MMM-YYYY
    - DD/MM/YYYY o MM/DD/YYYY
"""
def normalizar_fecha_mundial(fecha_str):
    if pd.isna(fecha_str):
        return None
    fecha_str = str(fecha_str).strip()

    meses_nombre = {
        1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
        7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre"
    }
    
    meses_txt = {
        "jan": 1, "ene": 1, "feb": 2, "mar": 3, "apr": 4, "abr": 4, "may": 5,
        "jun": 6, "jul": 7, "aug": 8, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12, "dic": 12
    }

    d, m_num, y = None, None, None

    m = re.search(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", fecha_str) # YYYY-MM-DD
    if m:
        y, m_num, d = int(m.group(1)), int(m.group(2)), int(m.group(3))

    if not d:
        m = re.search(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", fecha_str) # DD.MM.YYYY
        if m:
            d, m_num, y = int(m.group(1)), int(m.group(2)), int(m.group(3))

    if not d:
        m = re.search(r"^(\d{1,2})-([a-zA-Z]{3,})-(\d{2,4})$", fecha_str) # DD-MMM-YY o DD-MMM-YYYY
        if m:
            d = int(m.group(1))
            m_str = m.group(2).lower()[:3]
            m_num = meses_txt.get(m_str, 6)
            y_raw = m.group(3)
            y = int(f"20{y_raw}" if len(y_raw) == 2 else y_raw)

    if not d:
        m = re.search(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", fecha_str) # DD/MM/YYYY o MM/DD/YYYY
        if m:
            n1, n2, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if n2 in [5, 6, 7]:  # Meses en los que tuvo lugar el mundial (mayo, junio, julio)
                d, m_num = n1, n2
            else:
                d, m_num = n2, n1

    if not d:
        try:
            dt = pd.to_datetime(fecha_str, errors="coerce")
            if pd.notna(dt):
                d, m_num, y = dt.day, dt.month, dt.year
        except Exception:
            return fecha_str

    if d and m_num and y:
        nombre_mes = meses_nombre.get(m_num, "junio")
        año_corto = str(y)[-2:]
        return f"{d:02d}/{nombre_mes}/{año_corto}"

    return fecha_str

# Dataframe PARTIDOS (13 Columnas + índice index_partido)

col_venue = "venue_id" if "venue_id" in df_matches_raw.columns else "stadium_id"

partidos = pd.DataFrame({
    "fecha_partido": df_matches_raw["date"].apply(normalizar_fecha_mundial),
    "ronda": df_matches_raw["stage_id"].map(map_stages).fillna("Grupos"),
    "estadio": df_matches_raw[col_venue].map(map_stadiums).fillna("Estadio Desconocido"),
    "ciudad_partido": df_matches_raw[col_venue].map(map_cities).fillna("Ciudad Desconocida"),
    "pais_partido": df_matches_raw[col_venue].map(map_countries).fillna("País Desconocido"),
    "seleccion_local": df_matches_raw["home_team_id"].map(map_teams).fillna("Local Desconocido"),
    "seleccion_visitante": df_matches_raw["away_team_id"].map(map_teams).fillna("Visitante Desconocido"),
    "marcador_local": pd.to_numeric(df_matches_raw["home_score"], errors="coerce").fillna(0).astype(int),
    "marcador_visitante": pd.to_numeric(df_matches_raw["away_score"], errors="coerce").fillna(0).astype(int),
    "prorroga": np.where(df_matches_raw["result_type"] == "ExtraTime", "SI", "NO"),
    "penalty_local": pd.to_numeric(df_matches_raw["home_penalty_score"], errors="coerce").fillna(0).astype(int),
    "penalty_visitante": pd.to_numeric(df_matches_raw["away_penalty_score"], errors="coerce").fillna(0).astype(int),
    "arbitro_partido": df_matches_raw["referee_id"].map(map_referees).fillna("Por determinar")
})

partidos.index = pd.to_numeric(df_matches_raw["match_id"], errors="coerce").astype(int)
partidos.index.name = "index_partido"
partidos = partidos[~partidos.index.duplicated(keep="first")]


# Dataframe JUGADORES (15 Columnas + índice nombre_jugador)
df_players_merged = pd.merge(
    df_squads_raw,
    df_stats_raw[
        [
            "player_id", "matches_played", "minutes_played", "goals", "assists",
            "shots", "yellow_cards", "red_cards", "saves", "goals_conceded", "average_rating"
        ]
    ],
    on="player_id",
    how="left"
)

jugadores = pd.DataFrame({
    "seleccion_nacional": df_players_merged["team_id"].map(map_teams).fillna("Selección Desconocida"),
    "club_jugador": df_players_merged["club_team"].fillna("Sin club"),
    "partidos_seleccion": pd.to_numeric(df_players_merged["caps"], errors="coerce").fillna(0).astype(int),
    "posicion": df_players_merged["position"].fillna("Centrocampista"),
    "valor_mercado": pd.to_numeric(df_players_merged["market_value_eur"], errors="coerce"),
    "partidos_jugados": pd.to_numeric(df_players_merged["matches_played"], errors="coerce").fillna(0).astype(int),
    "minutos_jugados": pd.to_numeric(df_players_merged["minutes_played"], errors="coerce").fillna(0).astype(int),
    "goles": pd.to_numeric(df_players_merged["goals"], errors="coerce").fillna(0).astype(int),
    "asistencias": pd.to_numeric(df_players_merged["assists"], errors="coerce").fillna(0).astype(int),
    "tiros": pd.to_numeric(df_players_merged["shots"], errors="coerce").fillna(0).astype(int),
    "tarjetas_amarillas": pd.to_numeric(df_players_merged["yellow_cards"], errors="coerce").fillna(0).astype(int),
    "tarjetas_rojas": pd.to_numeric(df_players_merged["red_cards"], errors="coerce").fillna(0).astype(int),
    "paradas": pd.to_numeric(df_players_merged["saves"], errors="coerce").fillna(0).astype(int),
    "goles_concedidos": pd.to_numeric(df_players_merged["goals_conceded"], errors="coerce").fillna(0).astype(int),
    "calificacion_media": pd.to_numeric(df_players_merged["average_rating"], errors="coerce")
})
jugadores.index = df_players_merged["player_name"]
jugadores.index.name = "nombre_jugador"
jugadores = jugadores[~jugadores.index.duplicated(keep="first")] 

"""
IMPUTACIón por Valor de mercado

El valor de mercado de un futbolista está fuertemente condicionado por el nivel general de su selección. 
Un jugador de una muy buena selección (como España, Inglaterra o Brasil) suele tener una cotización promedio mucho más alta que 
la de un jugador de una selección más humilde. Imputar a todos los jugadores faltantes la media global de todo el torneo sería 
un error bastante grave.

Por ello, es necesario agrupar en función de la selección a la que pertenece el jugador y rellenar sus datos en base a la media 
de la misma en la que juega.
"""
media_valor_sel = jugadores.groupby("seleccion_nacional")["valor_mercado"].transform("mean") # Agrupa a los jugadores por su selección y 
#calcula la media del valor económico dentro de esa misma plantilla -> esa media se encuentra en una columna auxiliar del df
jugadores["valor_mercado"] = jugadores["valor_mercado"].fillna(media_valor_sel) # rellena los datos faltantes con NaN
jugadores["valor_mercado"] = jugadores["valor_mercado"].fillna(jugadores["valor_mercado"].mean()).round(2) # Si existiese alguna selección en la que ningún 
#jugador tuviera valor de mercado registrado, la media de esa selección daría NaN -> en ese caso se rellena con la media global del torneo y redondea el resultado a 2 decimales

"""
SEGMENTACIÓN del rendimiento por Posición

Para estimar la calificacion_media de un jugador no se pueden utilizar los mismos criterios para un delantero que para un portero.
Esto se debe a que un jugador de campo destaca y suma puntos por goles, asistencias y tarjetas, mientras que un portero no suele meter 
goles ni dar asistencias, sino que su rendimiento se evalúa principalmente por paradas realizadas y goles concedidos.

Por ello es preciso diferenciar si el jugador es portero o no.
"""
es_portero = jugadores["posicion"].str.contains("Portero|GK|Goalkeeper", case=False, na=False) # identifica qué filas corresponden a porteros
features_campo = ["goles", "asistencias", "tarjetas_amarillas", "tarjetas_rojas"] # Definimos la lista de varibales independientes que utilizará el modelo
# de regresión lineal apra los jugadores que no son porteros.
features_portero = ["paradas", "goles_concedidos", "tarjetas_amarillas", "tarjetas_rojas"]

def imputar_regresion_acotada(df_sub, features):
    """
    Función que imputa valores faltantes en 'calificacion_media' mediante Regresión Lineal.
    
    Aprende la relación entre las estadísticas rendimiento (features) y las notas
    de los jugadores con datos completos, para predecir las calificaciones nulas.
    Aplica np.clip() para acotar estrictamente las predicciones entre 0.0 y 10.0.
    """
    df_sub = df_sub.copy()
    train = df_sub[df_sub["calificacion_media"].notna()]
    pred = df_sub[df_sub["calificacion_media"].isna()]

    if not pred.empty and not train.empty:
        model = LinearRegression()
        model.fit(train[features], train["calificacion_media"])
        preds = model.predict(pred[features])
        df_sub.loc[df_sub["calificacion_media"].isna(), "calificacion_media"] = np.clip(preds, 0.0, 10.0)

    return df_sub["calificacion_media"]

jugadores.loc[~es_portero, "calificacion_media"] = imputar_regresion_acotada(jugadores[~es_portero], features_campo)
jugadores.loc[es_portero, "calificacion_media"] = imputar_regresion_acotada(jugadores[es_portero], features_portero)
jugadores["calificacion_media"] = jugadores["calificacion_media"].fillna(jugadores["calificacion_media"].mean()).round(2)


# Dataframe EVENTOS (5 Columnas + índice index_evento)
map_player_name = dict(zip(df_squads_raw["player_id"], df_squads_raw["player_name"]))

eventos = pd.DataFrame({
    "minuto_evento": pd.to_numeric(df_register_raw["minute"], errors="coerce"),
    "index_partido": pd.to_numeric(df_register_raw["match_id"], errors="coerce"),
    "nombre_jugador": df_register_raw["player_id"].map(map_player_name),
    "tipo_evento": df_register_raw["event_type"].astype(str).str.strip().str.lower(),
    "seleccion_evento": df_register_raw["team_id"].map(map_teams)
})

eventos.index = pd.to_numeric(df_register_raw["event_id"], errors="coerce")
eventos.index.name = "index_evento"

# Nos aseguramos de eliminar las filas y columnas con valores nulos.
eventos = eventos[eventos.index > 0].copy()
eventos.index = eventos.index.astype(int)

# Rellenamos adecuadamente los nombres y selecciones nulas
eventos = eventos.dropna(subset=["nombre_jugador", "index_partido"]).copy()
eventos["index_partido"] = eventos["index_partido"].astype(int)
eventos["seleccion_evento"] = eventos["seleccion_evento"].fillna(eventos["nombre_jugador"].map(
    dict(zip(jugadores.index, jugadores["seleccion_nacional"]))
)).fillna("Selección Desconocida")

# Limpieza de minutos anómalos
minutos_invalidos = (eventos["minuto_evento"] < 1) | (eventos["minuto_evento"] > 130)
eventos.loc[minutos_invalidos, "minuto_evento"] = np.nan

# Consistencia en tipos de evento
eventos_validos = ["gol", "asistencia", "tarjeta amarilla", "tarjeta roja", "penalty marcado", "penalty fallado", "var"]
mask_invalido = ~eventos["tipo_evento"].isin(eventos_validos) # el símnolo '~' invierte los valores booleanos
eventos.loc[mask_invalido, "tipo_evento"] = "gol"

"""
IMPUTACIÓN por interpolación lineal

Es imprescindible ordenar los eventos primero por 'index_partido' y luego por 'index_evento'
para garantizar que la secuencia temporal respete el orden real de desarrollo del juego.

Se agrupa por 'index_partido' para que la interpolación no cruce datos entre partidos distintos.
- 'interpolate(method="linear")': Estima el minuto nulo calculando el punto medio continuo
  entre el minuto del evento anterior y el del evento posterior.
- '.bfill().ffill()': Si el minuto nulo es el PRIMERO del partido, realiza un "backward fill"
  (propaga el valor del siguiente); si es el ÚLTIMO, realiza un "forward fill" (propaga el anterior).

Ponemos una red de seguridad para evitar datos incoherentes fruto de la interpolación:
- En el caso residual de que un partido completo no tenga ningún minuto registrado, se imputa la mediana global.
- Se redondea al entero más cercano y se castea a tipo 'int', ya que los minutos de un partido son discretos.
"""
eventos = eventos.sort_values(by=["index_partido", "index_evento"])
eventos["minuto_evento"] = (
    eventos.groupby("index_partido")["minuto_evento"]
    .transform(lambda group: group.interpolate(method="linear").bfill().ffill())
)

eventos["minuto_evento"] = eventos["minuto_evento"].fillna(eventos["minuto_evento"].median()).round().astype(int)
eventos = eventos[~eventos.index.duplicated(keep="first")]

# exportamos a un excel los dataframes que hemos creado -> se guardan en el directorio del trabajo directamente
partidos.to_excel("partidosWC26.xlsx")
jugadores.to_excel("jugadoresWC2026.xlsx")
eventos.to_excel("eventosWC26.xlsx")

# Realizamos una pequeña visualización de los dataframes resultantes para comprobar que cumplen 
# con la estructura pedida
pd.set_option("display.max_columns", None) 
pd.set_option("display.width", 1000)

print("\n" + "="*80)
print(" RESULTADOS DE VERIFICACIÓN ")
print("="*80)
print(f"Nulos en partidos  : {partidos.isnull().sum().sum()}  (Columnas: {partidos.shape[1]})")
print(f"Nulos en jugadores : {jugadores.isnull().sum().sum()}  (Columnas: {jugadores.shape[1]})")
print(f"Nulos en eventos   : {eventos.isnull().sum().sum()}  (Columnas: {eventos.shape[1]})")
print(f"Calificación media min/máx: {jugadores['calificacion_media'].min()} / {jugadores['calificacion_media'].max()}")

print("\n" + "-"*80)
print("Dataframe PARTIDOS (partidosWC26.xlsx)")
print("-"*80)
print(partidos.head(3).T)

print("\n" + "-"*80)
print("Dataframe JUGADORES (jugadoresWC2026.xlsx)")
print("\n" + "-"*80)
print(jugadores.head(3).T)

print("\n" + "-"*80)
print("Dataframe EVENTOS (eventosWC26.xlsx)")
print("-"*80)
print(eventos.head(3).T)
print("="*80 + "\n")