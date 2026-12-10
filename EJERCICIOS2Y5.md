Bloque 4 - Análisis de las APIs (Ejercicios 2 y 5)

Ejercicio 2: Análisis de la API de API-Football
URL base: https://v3.football.api-sports.io
Documentación: https://www.api-football.com/documentation-v3
Endpoints utilizados:`/teams` (para obtener los IDs de las selecciones) y `/players` (para descargar las plantillas con fecha de nacimiento, altura y peso).
Parámetros principales: `league`, `season`, `team` y `page`.
Formato de respuesta: JSON estructurado con los campos `response`, `paging` y `errors`.
Autenticación: Requiere registro y una clave API enviada en la cabecera `x-apisports-key`. Por seguridad, la clave se guarda en un archivo `.env` ignorado por Git.
Límites del plan gratuito: Máximo 100 llamadas al día, 10 llamadas por minuto, acceso a temporadas 2022-2024 y un límite máximo de `page=3` por consulta.
Estrategia de eficiencia aplicada: Para no superar las 100 llamadas diarias ni el límite de 3 páginas, se consultan primero los equipos y después los jugadores por selección (máximo 2 páginas por equipo), aplicando pausas de 6,5 segundos para evitar errores `429` y guardando los resultados en un archivo JSON local a modo de caché.

Ejercicio 5: Análisis de la API de OpenStreetMap
Web / Servicio utilizado:** OpenStreetMap a través de su servicio oficial de geocodificación Nominatim (`https://nominatim.openstreetmap.org/search`).
Parámetros principales:** `q` (búsqueda por nombre del estadio, ciudad y país), `format=json` y `limit=1`.
Formato de respuesta:** Lista JSON donde cada resultado incluye las coordenadas geográficas en los campos `lat` (latitud) y `lon` (longitud).
Autenticación: API abierta; no requiere usuario ni clave de acceso, pero exige enviar una cabecera `User-Agent` identificativa en todas las peticiones para evitar bloqueos (`403`).
Límites y buenas prácticas: Límite de 1 petición por segundo (`time.sleep(1.1)`), uso de `requests.Session()`, `timeout=10`, validación de errores HTTP con `raise_for_status()` y búsqueda en cascada (estadio + ciudad + país) para maximizar los aciertos.