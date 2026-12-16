"""
Downloading assets (COG) from the URLs returned by STAC.
HTTP transport only: does not transform pixels.
"""

from __future__ import annotations
from pathlib import Path
import requests

def descargar_asset(url: str, destino: Path, chunk_size: int = 1 << 20) -> Path:
    """
    Stream an asset to a “destination”.
    Returns the path of the written file.
    """
    destino.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream = True, timeout=120) as resp:
        resp.raise_for_status()
        with open(destino, "wb") as f:
            for chunk in resp.iter_content(chunk_size=chunk_size):
                if chunk:
                    f.write(chunk)
    return destino


def nombre_archivo(item_id: str, banda: str, extension: str = "tif") -> str:
    """Deterministic name: <item_id>_<band>.<ext>."""
    return f"{item_id}_{banda}.{extension}"

#

SAS_SIGN_ENDPOINT = "https://planetarycomputer.microsoft.com/api/sas/v1/sign"


def firmar_url(href: str, timeout: int = 30) -> str:
    """Obtiene una URL firmada con SAS para un asset de Planetary Computer."""
    resp = requests.get(SAS_SIGN_ENDPOINT, params={"href": href}, timeout=timeout)
    resp.raise_for_status()
    return resp.json()["href"]


def descargar_asset(url: str, destino: Path, chunk_size: int = 1 << 20) -> Path:
    """Firma la URL y descarga el asset por streaming."""
    url_firmada = firmar_url(url)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url_firmada, stream=True, timeout=120) as resp:
        resp.raise_for_status()
        with open(destino, "wb") as f:
            for chunk in resp.iter_content(chunk_size=chunk_size):
                if chunk:
                    f.write(chunk)
    return destino