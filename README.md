Proyecto realizado con apoyo de Claude Code

# Extracción y almacenamiento seguro de datos vía API

Script en Python que consulta los hospitales de Cali, Colombia, en
[OpenStreetMap](https://www.openstreetmap.org/) mediante
[Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API), limpia la
respuesta y guarda el resultado en `data_extracted.csv` y `data_extracted.json`.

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

| Variable | Descripción |
| --- | --- |
| `OVERPASS_URLS` | Servidores de Overpass separados por comas, en orden de preferencia |
| `USER_AGENT` | Nombre con el que el script se identifica ante el servidor |
| `OSM_RELATION_ID` | ID en OpenStreetMap del límite del municipio (`1320707` = Cali) |
| `REQUEST_TIMEOUT` | Segundos máximos de espera por petición |

Overpass es pública y no pide API key, así que `.env` solo contiene configuración.
Aun así está en `.gitignore`: si se usara una API con credenciales, irían ahí y
nunca en el código.

## Ejecución

```bash
python extract_data.py
```

Salida esperada (la cantidad puede variar, porque el mapa se actualiza a diario):

```text
Consultando hospitales en OpenStreetMap ...
Listo: 378 registros en data_extracted.csv y data_extracted.json
```

Los servidores son compartidos y a veces están ocupados. En ese caso aparecen
avisos mientras el script prueba con otro servidor o reintenta.

Cada ejecución correcta reemplaza los archivos de datos anteriores.

## Datos obtenidos

Datos extraídos el 2 de enero de 2027. De cada elemento se conservan estos campos:

| Campo | Descripción |
| --- | --- |
| `osm_type`, `osm_id` | Identifican el elemento en OpenStreetMap |
| `name` | Nombre |
| `category` | Categoría aproximada, calculada a partir del nombre |
| `latitude`, `longitude` | Coordenadas (en edificios, el centro) |
| `address`, `phone` | Dirección y teléfono |
| `emergency` | Si atiende urgencias (`yes` / `no`) |

Los campos sin información en OpenStreetMap quedan vacíos (`null` en el JSON).

### Limitaciones

La consulta trae todo lo etiquetado como `amenity=hospital` dentro del municipio.
En Cali esa etiqueta incluye muchos lugares que no son hospitales, como ópticas,
laboratorios y consultorios: 321 de los 378 registros citan como fuente
`minproteccion - calidad`, una carga masiva de prestadores. El script los conserva y agrega
`category` para poder filtrarlos:

| `category` | El nombre contiene | Registros |
| --- | --- | --- |
| `hospital` | "hospital" | 14 |
| `clinica` | "clínica" | 40 |
| `centro_de_salud` | "centro de salud" o "puesto de salud" | 63 |
| `otro` | Ninguna de las anteriores | 261 |

Es una regla simple y comete errores: `clinica` incluye clínicas odontológicas y
`otro` incluye centros grandes como Imbanaco. Los datos los mantiene la comunidad,
así que puede haber lugares cerrados, repetidos o ausentes. No deben usarse para
buscar atención de urgencias.

## Manejo de errores

Si no se obtienen los datos, el script muestra un mensaje claro, termina con
código `1` y no modifica los datos anteriores.

| Situación | Comportamiento |
| --- | --- |
| Servidor ocupado (429, 502, 503, 504) | Prueba el siguiente servidor; hace hasta 3 intentos con cada uno |
| Otro error HTTP (404, 500...), sin conexión, tiempo agotado o JSON inválido | Muestra un aviso y prueba el siguiente servidor |
| Ningún servidor responde | Informa el problema y termina |
| Consulta incompleta, vacía o con otro formato | Informa el problema y termina |
| Configuración faltante o inválida | Indica qué variable corregir |

## Licencia de los datos

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Datos
disponibles bajo la licencia [ODbL](https://opendatacommons.org/licenses/odbl/).
