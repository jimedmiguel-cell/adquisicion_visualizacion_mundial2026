import json
import os
import time
import unicodedata
from pathlib import Path
import pandas as pd
import requests
from dotenv import load_dotenv

# Rutas automáticas basadas en la raíz del proyecto (funciona ejecutes desde donde ejecutes)
RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

BASE_URL = "https://v3.football.api-sports.io"
EXCEL_ENTRADA = RAIZ / "jugadoresWC2026.xlsx"
EXCEL_SALIDA = RAIZ / "jugadoresWC2026_enriquecido.xlsx"
CACHE_JSON = RAIZ / "cache_jugadores_api.json"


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
        time.sleep(6.5)  # Máximo ~9 peticiones/minuto
        return r.json()
    raise RuntimeError("Demasiados errores 429 seguidos.")


def descargar_jugadores_por_equipo(api_key: str) -> list:
    # Cargar progreso previo si existe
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