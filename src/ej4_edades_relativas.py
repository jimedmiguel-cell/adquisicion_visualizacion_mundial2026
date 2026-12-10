import json
import os
import time
import unicodedata
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import requests
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent 
load_dotenv(RAIZ / ".env")

BASE_URL = "https://v3.football.api-sports.io"
EXCEL_ENTRADA = RAIZ / "jugadoresWC2026.xlsx"
EXCEL_SALIDA = RAIZ / "jugadoresWC2026_enriquecido.xlsx"
CACHE_JSON = RAIZ / "cache_jugadores_api.json"
GRAFICO_EJ4 = RAIZ / "ej4_fechas_nacimiento.png"


def normalizar(texto: str) -> str:
    if not isinstance(texto, str):
        return ""
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("utf-8")
    return " ".join(texto.lower().strip().split())


def pedir_con_reintento(sesion: requests.Session, url: str, params: dict) -> dict:
    """Hace la petición respetando el límite de 10 llamadas/minuto y reintentando ante 429."""
    for intento in range(3):
        r = sesion.get(url, params=params, timeout=10)
        if r.status_code == 429:
            espera = int(r.headers.get("Retry-After", 65))
            print(f"Límite por minuto alcanzado (429). Esperando {espera}s...")
            time.sleep(espera)
            continue
        r.raise_for_status()
        time.sleep(6.5)  # Máximo unas 9 peticiones/minuto
        return r.json()
    raise RuntimeError("Demasiados errores 429 seguidos.")


def descargar_jugadores_por_equipo(api_key: str) -> list:
    # Cargamos el progreso previo si existe
    if CACHE_JSON.exists():
        with open(CACHE_JSON, "r", encoding="utf-8") as f:
            cache = json.load(f)
        # Si ya terminamos en una ejecución anterior, devolvemos directamente
        if isinstance(cache, dict) and cache.get("completado"):
            print("Cargando todos los jugadores desde caché local sin gastar llamadas...")
            return cache["jugadores"]
    else:
        cache = {"equipos_hechos": [], "jugadores": [], "completado": False}

    sesion = requests.Session()
    sesion.headers.update({"x-apisports-key": api_key})

    datos_teams = pedir_con_reintento(sesion, f"{BASE_URL}/teams", {"league": 1, "season": 2022})
    if datos_teams.get("errors"):
        raise RuntimeError(f"Error al pedir equipos: {datos_teams['errors']}")

    equipos = [t["team"] for t in datos_teams.get("response", [])]
    print(f"Encontradas {len(equipos)} selecciones. Descargando plantillas (tardará ~7 min por el límite de 10/min)...")

    for i, eq in enumerate(equipos, start=1):
        team_id = eq["id"]
        team_name = eq["name"]

        if team_id in cache["equipos_hechos"]:
            continue

        pagina = 1
        total_paginas = 1

        while pagina <= total_paginas and pagina <= 3:
            params = {"team": team_id, "season": 2022, "page": pagina}
            datos = pedir_con_reintento(sesion, f"{BASE_URL}/players", params)

            if datos.get("errors"):
                print(f"Aviso en {team_name}: {datos['errors']}")
                break

            cache["jugadores"].extend(datos.get("response", []))
            total_paginas = datos.get("paging", {}).get("total", 1)
            pagina += 1

        cache["equipos_hechos"].append(team_id)
        with open(CACHE_JSON, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)

        print(f"[{i}/{len(equipos)}] {team_name} listo ({len(cache['jugadores'])} jugadores acumulados)")

    cache["completado"] = True
    with open(CACHE_JSON, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)

    return cache["jugadores"]



def analizar_fechas_nacimiento():
    """Ejercicio 4: distribución por trimestre y mes de nacimiento."""
    df = pd.read_excel(EXCEL_SALIDA)
    fechas = pd.to_datetime(df["fecha_nacimiento"], format="%Y-%m-%d", errors="coerce").dropna()
    n = len(fechas)
    if n == 0:
        print("No hay fechas de nacimiento que analizar")
        return

    trimestres = fechas.dt.quarter.value_counts().reindex(range(1, 5), fill_value=0)
    meses = fechas.dt.month.value_counts().reindex(range(1, 13), fill_value=0)
    # Esperado si los nacimientos se repartieran por igual todos los días del año
    dias_trim = [90.25, 91, 92, 92]
    dias_mes = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    esperado_trim = [n * d / 365.25 for d in dias_trim]
    esperado_mes = [n * d / 365.25 for d in dias_mes]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 8))
    paneles = [
        (ax1, trimestres, esperado_trim, ["Ene-Mar", "Abr-Jun", "Jul-Sep", "Oct-Dic"], "trimestre"),
        (ax2, meses, esperado_mes, ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul",
                                    "Ago", "Sep", "Oct", "Nov", "Dic"], "mes"),
    ]
    for ax, datos, esperado, etiquetas, nombre in paneles:
        barras = ax.bar(etiquetas, datos.values, color="#2a78d6", width=0.7)
        ax.plot(etiquetas, esperado, color="#52514e", linestyle="--", marker="o",
                label="Esperado si no hubiera efecto")
        ax.bar_label(barras, label_type="center", color="white", fontweight="bold")
        ax.set_title(f"Jugadores por {nombre} de nacimiento")
        ax.set_ylabel("Jugadores")
        ax.set_ylim(0, max(datos.max(), max(esperado)) * 1.25)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False)

    fig.suptitle(f"Fecha de nacimiento (datos de {n} de {len(df)} jugadores)")
    fig.tight_layout()
    fig.savefig(GRAFICO_EJ4, dpi=150)
    plt.close(fig)

    chi2 = sum((o - e) ** 2 / e for o, e in zip(trimestres, esperado_trim))
    print(f"Jugadores con fecha: {n} de {len(df)}")
    for t, v in trimestres.items():
        print(f"  T{t}: {v} ({v / n:.1%})")
    # 7.815 = valor crítico de chi-cuadrado con 3 grados de libertad al 5 %
    print(f"Chi-cuadrado = {chi2:.2f} (significativo al 5 % si > 7.815)")
    print(f"Gráfico guardado en: {GRAFICO_EJ4}")


def main():
    api_key = os.environ.get("API_FOOTBALL_KEY")
    if not api_key:
        raise ValueError("No se encontro API_FOOTBALL_KEY en el archivo .env")

    jugadores_api = descargar_jugadores_por_equipo(api_key)

    indice_api = {}
    for item in jugadores_api:
        p = item.get("player", {})
        info = {
            "fecha_nacimiento": (p.get("birth") or {}).get("date") or "No disponible",
            "altura_jugador": p.get("height") or "No disponible",
            "peso_jugador": p.get("weight") or "No disponible",
        }
        claves = [
            normalizar(p.get("name", "")),
            normalizar(f"{p.get('firstname', '')} {p.get('lastname', '')}"),
        ]
        for clave in claves:
            if clave and clave not in indice_api:
                indice_api[clave] = info

    df = pd.read_excel(EXCEL_ENTRADA)

    fechas, alturas, pesos = [], [], []
    encontrados = 0

    for nombre in df["nombre_jugador"]:
        datos_j = indice_api.get(normalizar(nombre))
        if datos_j:
            encontrados += 1
            fechas.append(datos_j["fecha_nacimiento"])
            alturas.append(datos_j["altura_jugador"])
            pesos.append(datos_j["peso_jugador"])
        else:
            fechas.append("No disponible")
            alturas.append("No disponible")
            pesos.append("No disponible")

    df["fecha_nacimiento"] = fechas
    df["altura_jugador"] = alturas
    df["peso_jugador"] = pesos

    df.to_excel(EXCEL_SALIDA, index=False)
    print(f"Encontrados {encontrados} de {len(df)} jugadores")
    print(f"Archivo guardado en: {EXCEL_SALIDA}")


if __name__ == "__main__":
    main()
    """
    De los 201 jugadores de los que tenemos la fecha, 69 nacieron entre enero y marzo y 64 entre abril y junio. En cambio, 
    solo 35 nacieron entre julio y septiembre y 33 entre octubre y diciembre. Es decir, el 66% nació en la primera mitad del año.
    
    Si la fecha de nacimiento no influyera, cada trimestre tendria mas o menos un 25%. La prueba chi-cuadrado da 22.36, bastante
    por encima de 7.815, asi que la diferencia es dificil de explicar solo por azar.
    
    Esto encaja con lo que se llama efecto de la edad relativa. En las categorías inferiores se suele agrupar a los niños por año 
    de nacimiento, y los nacidos en los primeros meses son algo mayores que sus compañeros. Éstos suelen estar más desarrollados, 
    con lo que destacan antes y tienen máss posibilidades de que los elijan.
    
    Aun así, hay que tener cuidado: solo tenemos datos de 201 de los 1241 jugadores y no son una muestra al azar (salen de las 
    plantillas del Mundial 2022), por lo que no podemos asegurar que pase lo mismo con todos los del Mundial 2026.
    Además, no todos los países empiezan el año de sus categorias en enero.
    """
    
    analizar_fechas_nacimiento()