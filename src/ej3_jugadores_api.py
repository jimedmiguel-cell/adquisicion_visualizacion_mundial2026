import json
import os
import time
import unicodedata
import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://v3.football.api-sports.io/players"
EXCEL_ENTRADA = "jugadoresWC2026.xlsx"
EXCEL_SALIDA = "jugadoresWC2026_enriquecido.xlsx"
CACHE_JSON = "cache_jugadores_api.json"


def normalizar(texto: str) -> str:
    """Quita tildes, espacios extra y pasa a minúsculas para cruzar nombres mejor."""
    if not isinstance(texto, str):
        return ""
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("utf-8")
    return " ".join(texto.lower().strip().split())


def descargar_jugadores_mundial(api_key: str) -> list:
    """Descarga todos los jugadores del Mundial 2026 paginando y guarda caché local."""
    if os.path.exists(CACHE_JSON):
        print(f"Cargando datos desde caché local ({CACHE_JSON}) sin gastar llamadas...")
        with open(CACHE_JSON, "r", encoding="utf-8") as f:
            return json.load(f)

    sesion = requests.Session()
    sesion.headers.update({"x-apisports-key": api_key})

    jugadores_api = []
    pagina = 1
    total_paginas = 1

    while pagina <= total_paginas:
        if jugadores_api:
            with open(CACHE_JSON, "w", encoding="utf-8") as f:
                json.dump(jugadores_api, f, ensure_ascii=False, indent=2)
    
        params = {"league": 1, "season": 2022, "page": pagina}
        r = sesion.get(API_URL, params=params, timeout=10)
        r.raise_for_status()
        datos = r.json()

        # Comprobar si la API devuelve un error de negocio con código 200
        if datos.get("errors"):
            print("Error de la API:", datos["errors"])
            break

        jugadores_api.extend(datos.get("response", []))
        total_paginas = datos.get("paging", {}).get("total", 1)
        print(f"Página {pagina}/{total_paginas} descargada ({len(jugadores_api)} jugadores)")

        pagina += 1
        time.sleep(0.5)  # Pausa de cortesía entre peticiones

    with open(CACHE_JSON, "w", encoding="utf-8") as f:
        json.dump(jugadores_api, f, ensure_ascii=False, indent=2)

    return jugadores_api


def main():
    api_key = os.environ.get("API_FOOTBALL_KEY")
    if not api_key:
        raise ValueError("No se encontró API_FOOTBALL_KEY en el archivo .env")

    # 1. Descargar (o cargar de caché) los jugadores de la API
    jugadores_api = descargar_jugadores_mundial(api_key)

    # 2. Crear un diccionario de búsqueda rápida por nombre normalizado
    indice_api = {}
    for item in jugadores_api:
        p = item.get("player", {})
        info = {
            "fecha_nacimiento": (p.get("birth") or {}).get("date") or "No disponible",
            "altura_jugador": p.get("height") or "No disponible",
            "peso_jugador": p.get("weight") or "No disponible",
        }

        # Indexamos tanto por 'name' como por 'firstname + lastname'
        claves = [
            normalizar(p.get("name", "")),
            normalizar(f"{p.get('firstname', '')} {p.get('lastname', '')}"),
        ]
        for clave in claves:
            if clave and clave not in indice_api:
                indice_api[clave] = info

    # 3. Cargar el Excel original y cruzar los datos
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
    print(f"\n¡Listo! Encontrados {encontrados} de {len(df)} jugadores.")
    print(f"Archivo guardado en: {EXCEL_SALIDA}")


if __name__ == "__main__":
    main()