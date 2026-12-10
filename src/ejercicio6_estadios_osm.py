import time
from pathlib import Path
import pandas as pd
import requests

# Rutas para la estructura del proyecto
RAIZ = Path(__file__).resolve().parent.parent
EXCEL_ENTRADA = RAIZ / "partidosWC26.xlsx"
EXCEL_SALIDA = RAIZ / "estadiosWC2026_coordenadas.xlsx"

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {
    # OpenStreetMap exige un user agent identificativo para no bloquear con 403
    "User-Agent": "proyecto-mundial2026-comillas/1.0 (estudiante@alu.comillas.edu)",
    "Accept": "application/json",
}


def buscar_coordenadas(sesion: requests.Session, estadio: str, ciudad: str = "", pais: str = ""):
    """Consulta Nominatim (OpenStreetMap) probando de más específico a más general."""
    consultas = [
        f"{estadio}, {ciudad}, {pais}".strip(", "),
        f"{estadio}, {pais}".strip(", "),
        str(estadio).strip(),
    ]

    for query in consultas:
        if not query:
            continue
        params = {
            "q": query,
            "format": "json",
            "limit": 1,
        }
        try:
            r = sesion.get(NOMINATIM_URL, params=params, timeout=10)
            r.raise_for_status()
            resultados = r.json()
        except requests.exceptions.RequestException as e:
            print(f"  Error de red buscando '{query}': {e}")
            time.sleep(1.2)
            continue

        # Limite de Nominatim, max 1 peticion por segundo
        time.sleep(1.1)

        if resultados:
            lat = float(resultados[0]["lat"])
            lon = float(resultados[0]["lon"])
            return lat, lon

    return None, None


def main():
    df_partidos = pd.read_excel(EXCEL_ENTRADA)

    # Extraemos los estadios unicos con su ciudad y pais para mejorar la busquieda
    cols = [c for c in ["estadio", "ciudad_partido", "pais_partido"] if c in df_partidos.columns]
    df_estadios = df_partidos[cols].drop_duplicates(subset=["estadio"]).reset_index(drop=True)

    print(f"Buscando coordenadas de {len(df_estadios)} estadios en OpenStreetMap")

    sesion = requests.Session()
    sesion.headers.update(HEADERS)

    latitudes = []
    longitudes = []

    for _, fila in df_estadios.iterrows():
        estadio = fila["estadio"]
        ciudad = fila.get("ciudad_partido", "")
        pais = fila.get("pais_partido", "")

        lat, lon = buscar_coordenadas(sesion, estadio, ciudad, pais)
        latitudes.append(lat)
        longitudes.append(lon)

        if lat is not None:
            print(f"[OK] {estadio}: lat: {lat:.5f}, lon: {lon:.5f}")
        else:
            print(f"[NO ENCONTRADO] {estadio} ({ciudad}, {pais})")

    df_estadios["latitud"] = latitudes
    df_estadios["longitud"] = longitudes

    df_estadios.to_excel(EXCEL_SALIDA, index=False)
    encontrados = df_estadios["latitud"].notna().sum()
    print(f"Encontrados {encontrados}/{len(df_estadios)} estadios.")
    print(f"Archivo guardado en: {EXCEL_SALIDA}")


if __name__ == "__main__":
    main()