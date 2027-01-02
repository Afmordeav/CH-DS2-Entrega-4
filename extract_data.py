"""Extrae los hospitales de Cali desde OpenStreetMap y los guarda en CSV y JSON."""

import csv
import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "data_extracted.csv"
JSON_PATH = BASE_DIR / "data_extracted.json"

# Los servidores de Overpass son compartidos y suelen estar ocupados.
RETRY_STATUS = {429, 502, 503, 504}
ROUND_WAITS = (0, 5, 15)  # segundos de espera antes de cada ronda de intentos

# Overpass identifica el área de una relación sumando este número a su ID.
AREA_ID_OFFSET = 3_600_000_000


class ExtractionError(Exception):
    """Error esperable que se informa al usuario con un mensaje claro."""


def load_config():
    """Lee la configuración desde las variables de entorno (.env)."""
    load_dotenv(BASE_DIR / ".env")

    config = {}
    for name in ("OVERPASS_URLS", "USER_AGENT", "OSM_RELATION_ID"):
        config[name] = os.getenv(name, "").strip()
        if not config[name]:
            raise ExtractionError(
                f"Falta la variable {name}. Copia .env.example como .env."
            )

    try:
        config["OSM_RELATION_ID"] = int(config["OSM_RELATION_ID"])
        config["REQUEST_TIMEOUT"] = int(os.getenv("REQUEST_TIMEOUT", "60"))
    except ValueError as error:
        raise ExtractionError(
            "OSM_RELATION_ID y REQUEST_TIMEOUT deben ser números enteros."
        ) from error
    if config["OSM_RELATION_ID"] <= 0 or config["REQUEST_TIMEOUT"] <= 0:
        raise ExtractionError(
            "OSM_RELATION_ID y REQUEST_TIMEOUT deben ser mayores que cero."
        )
    return config


def build_query(relation_id, timeout):
    """Arma la consulta: todo elemento amenity=hospital dentro del municipio."""
    return (
        f"[out:json][timeout:{timeout}];"
        f"area({AREA_ID_OFFSET + relation_id})->.zona;"
        'nwr["amenity"="hospital"](area.zona);'
        "out center;"
    )


def request_json(url, query, user_agent, timeout):
    """Hace una petición GET y devuelve el JSON, o lanza un error de requests."""
    response = requests.get(
        url,
        params={"data": query},
        headers={"User-Agent": user_agent},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def describe_error(error, timeout):
    """Traduce un error de requests a un mensaje claro."""
    if isinstance(error, requests.exceptions.HTTPError):
        status = error.response.status_code
        if status == 404:
            return "no se encontró el servicio (404)"
        if status == 429:
            return "demasiadas peticiones (429)"
        if status >= 500:
            return f"servidor no disponible ({status})"
        return f"petición rechazada ({status})"
    if isinstance(error, requests.exceptions.Timeout):
        return f"sin respuesta en {timeout} segundos"
    if isinstance(error, requests.exceptions.ConnectionError):
        return "no se pudo conectar"
    if isinstance(error, requests.exceptions.JSONDecodeError):
        return "la respuesta no es un JSON válido"
    return f"la petición falló ({error})"


def is_temporary(error):
    """Indica si vale la pena volver a intentar con el mismo servidor."""
    if isinstance(error, requests.exceptions.HTTPError):
        return error.response.status_code in RETRY_STATUS
    return False


def fetch(config):
    """Consulta los servidores en orden y reintenta los que estén ocupados."""
    timeout = config["REQUEST_TIMEOUT"]
    query = build_query(config["OSM_RELATION_ID"], timeout)
    urls = [url.strip() for url in config["OVERPASS_URLS"].split(",") if url.strip()]

    data = None
    for wait in ROUND_WAITS:
        if not urls:
            break
        if wait:
            print(f"Reintento en {wait} s ...", file=sys.stderr)
            time.sleep(wait)
        busy = []
        for url in urls:
            try:
                data = request_json(url, query, config["USER_AGENT"], timeout)
                break
            except requests.exceptions.RequestException as error:
                print(f"Aviso: {url}: {describe_error(error, timeout)}", file=sys.stderr)
                if is_temporary(error):
                    busy.append(url)
        if data is not None:
            break
        urls = busy

    if data is None:
        raise ExtractionError(
            "Ningún servidor entregó los datos. Revisa tu conexión y OVERPASS_URLS, "
            "o intenta más tarde."
        )

    # Overpass puede responder 200 con datos incompletos y avisarlo en "remark".
    if isinstance(data, dict) and data.get("remark"):
        raise ExtractionError(f"Overpass no completó la consulta: {data['remark']}")
    return data


def categorize(name):
    """Clasificación aproximada según las palabras del nombre."""
    text = (name or "").lower()
    if "centro de salud" in text or "puesto de salud" in text:
        return "centro_de_salud"
    if "hospital" in text:
        return "hospital"
    if "clínica" in text or "clinica" in text:
        return "clinica"
    return "otro"


def transform(element):
    """Conserva solo los campos útiles y unifica etiquetas equivalentes."""
    tags = element["tags"]
    # Los nodos traen su coordenada; los polígonos, la de su centro.
    point = element if element["type"] == "node" else element["center"]
    street = " # ".join(
        tags[key] for key in ("addr:street", "addr:housenumber") if key in tags
    )
    name = tags.get("name")
    return {
        "osm_type": element["type"],
        "osm_id": element["id"],
        "name": name,
        "category": categorize(name),
        "latitude": point["lat"],
        "longitude": point["lon"],
        "address": tags.get("addr:full") or street or None,
        "phone": tags.get("contact:phone") or tags.get("phone"),
        "emergency": tags.get("emergency"),
    }


def extract(config):
    """Obtiene los elementos y los convierte en registros limpios."""
    data = fetch(config)
    try:
        records = [transform(element) for element in data["elements"]]
    except (KeyError, TypeError) as error:
        raise ExtractionError(
            f"La respuesta no tiene el formato esperado: {error!r}"
        ) from error
    if not records:
        raise ExtractionError("La consulta no devolvió datos. Revisa OSM_RELATION_ID.")
    return sorted(records, key=lambda record: (record["osm_type"], record["osm_id"]))


def save(records):
    """Guarda los registros en CSV y JSON."""
    try:
        with CSV_PATH.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
        with JSON_PATH.open("w", encoding="utf-8") as file:
            json.dump(records, file, ensure_ascii=False, indent=2)
            file.write("\n")
    except OSError as error:
        raise ExtractionError(f"No se pudieron guardar los datos: {error}") from error


def main():
    try:
        config = load_config()
        print("Consultando hospitales en OpenStreetMap ...")
        records = extract(config)
        save(records)
    except ExtractionError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Listo: {len(records)} registros en {CSV_PATH.name} y {JSON_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
