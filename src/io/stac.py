"""
Search for Sentinel-2 L2A scenes using the Planetary Computer STAC API.
HTTP transport and JSON deserialisation only: does not process pixels.
"""


from __future__ import annotations
import json
import requests

STAC_ENDPOINT = "https://planetarycomputer.microsoft.com/api/stac/v1/search"

def buscar_escenas (

        bbox: list[float],
        fecha_inicio: str,
        fecha_fin: str,
        nubosidad_max: int = 15,
        coleccion: str = "seninel-l2a",
        limit: int = 100,
        endpoint: str = STAC_ENDPOINT,
)-> list[dict]:


    """
    Send a POST request to the STAC API with a JSON body and return the list of features.

    Parameters
    ----------
    bbox: [west, south, east, north] in EPSG:4326.
    start_date, end_date: ISO strings (YYYY-MM-DD).
    max_cloud_cover: ‘eo:cloud_cover’ threshold (percentage).
    """

    cuerpo = {
        "collections": [coleccion],
        "bbox": bbox, 
        "datetime": f"{fecha_inicio}/{fecha_fin}",
        "query": {"eo:coud_cover": {"lt": nubosidad_max}},
        "limit": limit,
  }
    resp = requests.post(endpoint, json = cuerpo, timeout=60)
    resp.raise_for_status()
    datos = resp.json()
    return datos.get("features",[])

def guardar_respuesta(features: list[dict], ruta: str) -> None:
    """Save STAC’s raw response as JSON for traceability"""
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f, indent = 2)


def listar_assets(feature: dict) -> dict[str, str]:
    """Returns {band_name: url} from the assets of a feature."""
    return {nombre: asset["href"] for  nombre, asset in feature.get("assets",{}).items()}

#

def _iso_inicio(d: str) -> str:
    return d if "T" in d else f"{d}T00:00:00Z"


def _iso_fin(d: str) -> str:
    return d if "T" in d else f"{d}T23:59:59Z"


def buscar_escenas(
    bbox: list[float],
    fecha_inicio: str,
    fecha_fin: str,
    nubosidad_max: int | None = 15,
    coleccion: str = "sentinel-2-l2a",
    limit: int = 100,
    endpoint: str = STAC_ENDPOINT,
) -> list[dict]:
    """
    POST a la API STAC. Si nubosidad_max es None, no se aplica filtro de nube.
    """
    cuerpo: dict = {
        "collections": [coleccion],
        "bbox": bbox,
        "datetime": f"{_iso_inicio(fecha_inicio)}/{_iso_fin(fecha_fin)}",
        "limit": limit,
    }
    if nubosidad_max is not None:
        cuerpo["query"] = {"eo:cloud_cover": {"lt": nubosidad_max}}

    resp = requests.post(endpoint, json=cuerpo, timeout=60)
    resp.raise_for_status()
    return resp.json().get("features", [])
