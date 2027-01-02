Proyecto realizado con apoyo de Claude Code

# Extracción y almacenamiento seguro de datos vía API

Script en Python que consulta [PokeAPI](https://pokeapi.co/), limpia la respuesta
y guarda el resultado en `data_extracted.csv` y `data_extracted.json`.

## Estructura

| Archivo | Contenido |
| --- | --- |
| `extract_data.py` | Script de extracción, transformación y guardado |
| `data_extracted.csv` / `data_extracted.json` | Datos obtenidos (mismos registros en ambos formatos) |
| `.env.example` | Plantilla de configuración |
| `requirements.txt` | Dependencias |
| `.gitignore` | Excluye `.env` y archivos temporales |

## Instalación

Requiere Python 3.9 o superior.

```bash
git clone https://github.com/Afmordeav/CH-DS2-Entrega-4.git
cd CH-DS2-Entrega-4

python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Configuración

Crea tu archivo `.env` a partir de la plantilla:

```bash
cp .env.example .env           # Windows: copy .env.example .env
```

| Variable | Descripción | Valor en la plantilla |
| --- | --- | --- |
| `API_BASE_URL` | URL base de la API (obligatoria) | `https://pokeapi.co/api/v2` |
| `POKEMON_LIMIT` | Cantidad de Pokémon a extraer | `50` |
| `REQUEST_TIMEOUT` | Segundos máximos de espera por petición | `10` |

PokeAPI es pública y no pide API key, así que `.env` solo contiene configuración.
Aun así está en `.gitignore`: si se usara una API con credenciales, irían ahí y
nunca en el código.

## Ejecución

```bash
python extract_data.py
```

Salida esperada:

```text
Extrayendo 50 Pokémon desde https://pokeapi.co/api/v2 ...
Listo: 50 registros en data_extracted.csv y data_extracted.json
```

Cada ejecución correcta reemplaza los archivos de datos anteriores.

## Datos obtenidos

De la respuesta original se conservan solo estos campos:

| Campo | Descripción |
| --- | --- |
| `id`, `name` | Identificador y nombre |
| `primary_type`, `secondary_type` | Tipos (el segundo queda vacío si no existe) |
| `height_m`, `weight_kg` | Altura y peso, convertidos a metros y kilogramos |
| `base_experience` | Experiencia base |
| `hp`, `attack`, `defense`, `special_attack`, `special_defense`, `speed` | Estadísticas base |

## Manejo de errores

Si algo falla, el script muestra un mensaje claro y termina con código `1`.
Si el fallo ocurre durante la extracción, los datos anteriores no se modifican.

| Situación | Comportamiento |
| --- | --- |
| 404 en un Pokémon | Muestra un aviso, lo omite y continúa |
| 404 en el listado | Informa el error y termina |
| Error 5xx u otro código HTTP | Informa el código y termina |
| Sin conexión o tiempo agotado | Informa el problema y termina |
| Respuesta inválida o con otro formato | Informa el problema y termina |
| Configuración faltante o inválida | Indica qué variable corregir |
