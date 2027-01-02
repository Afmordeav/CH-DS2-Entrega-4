"""Extrae datos de Pokémon desde PokeAPI y los guarda en CSV y JSON."""

import csv
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "data_extracted.csv"
JSON_PATH = BASE_DIR / "data_extracted.json"


class ExtractionError(Exception):
    """Error esperable que se informa al usuario con un mensaje claro."""


class NotFoundError(ExtractionError):
    """El recurso solicitado no existe (HTTP 404)."""


def load_config():
    """Lee la configuración desde las variables de entorno (.env)."""
    load_dotenv(BASE_DIR / ".env")

    base_url = os.getenv("API_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        raise ExtractionError(
            "Falta la variable API_BASE_URL. Copia .env.example como .env."
        )

    try:
        limit = int(os.getenv("POKEMON_LIMIT", "50"))
        timeout = float(os.getenv("REQUEST_TIMEOUT", "10"))
    except ValueError as error:
        raise ExtractionError(
            "POKEMON_LIMIT y REQUEST_TIMEOUT deben ser números."
        ) from error
    if limit <= 0 or timeout <= 0:
        raise ExtractionError(
            "POKEMON_LIMIT y REQUEST_TIMEOUT deben ser mayores que cero."
        )

    return base_url, limit, timeout


def get_json(session, url, timeout, params=None):
    """Hace una petición GET y traduce cada fallo a un mensaje claro."""
    try:
        response = session.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as error:
        status = error.response.status_code
        if status == 404:
            raise NotFoundError(f"Recurso no encontrado (404): {url}") from error
        if status >= 500:
            raise ExtractionError(
                f"La API tiene un problema interno ({status}). Intenta más tarde."
            ) from error
        raise ExtractionError(f"La API rechazó la petición ({status}): {url}") from error
    except requests.exceptions.Timeout as error:
        raise ExtractionError(f"La API no respondió en {timeout} segundos.") from error
    except requests.exceptions.ConnectionError as error:
        raise ExtractionError(
            "No se pudo conectar con la API. Revisa tu conexión y API_BASE_URL."
        ) from error
    except requests.exceptions.JSONDecodeError as error:
        raise ExtractionError(f"La respuesta no es un JSON válido: {url}") from error
    except requests.exceptions.RequestException as error:
        raise ExtractionError(f"La petición falló: {error}") from error


def transform(raw):
    """Conserva solo los campos útiles y aplana las estructuras anidadas."""
    stats = {item["stat"]["name"]: item["base_stat"] for item in raw["stats"]}
    types = [item["type"]["name"] for item in raw["types"]]
    return {
        "id": raw["id"],
        "name": raw["name"],
        "primary_type": types[0],
        "secondary_type": types[1] if len(types) > 1 else None,
        "height_m": raw["height"] / 10,  # la API entrega decímetros
        "weight_kg": raw["weight"] / 10,  # la API entrega hectogramos
        "base_experience": raw["base_experience"],
        "hp": stats["hp"],
        "attack": stats["attack"],
        "defense": stats["defense"],
        "special_attack": stats["special-attack"],
        "special_defense": stats["special-defense"],
        "speed": stats["speed"],
    }


def extract(base_url, limit, timeout):
    """Obtiene el listado y luego el detalle de cada Pokémon."""
    records = []
    with requests.Session() as session:
        listing = get_json(
            session, f"{base_url}/pokemon", timeout, params={"limit": limit}
        )
        try:
            for item in listing["results"]:
                try:
                    raw = get_json(session, item["url"], timeout)
                except NotFoundError as error:
                    # Un recurso faltante no impide extraer los demás.
                    print(f"Aviso: se omite {item['name']}. {error}", file=sys.stderr)
                    continue
                records.append(transform(raw))
        except (KeyError, IndexError, TypeError) as error:
            raise ExtractionError(
                f"La respuesta de la API no tiene el formato esperado: {error!r}"
            ) from error

    if not records:
        raise ExtractionError("La API no devolvió datos para guardar.")
    return records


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
        base_url, limit, timeout = load_config()
        print(f"Extrayendo {limit} Pokémon desde {base_url} ...")
        records = extract(base_url, limit, timeout)
        save(records)
    except ExtractionError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Listo: {len(records)} registros en {CSV_PATH.name} y {JSON_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
