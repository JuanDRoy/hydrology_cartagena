"""
Parseo del MTD_MSIL2A.xml con xml.etree.ElementTree (stdlib).
Extrae BOA_ADD_OFFSET y BOA_QUANTIFICATION_VALUE por banda.

La correspondencia band_id -> nombre de banda se obtiene del bloque
Spectral_Information (atributo physicalBand), tal como lo declara ESA.
Los nombres se normalizan a la convencion STAC (B01..B09, B8A, B10..B12)
para que coincidan con los assets y con config/settings.json.
"""
from __future__ import annotations
import re
import xml.etree.ElementTree as ET
from pathlib import Path

_PATRON_BANDA = re.compile(r"^B(\d+)(A?)$")


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _normalizar_nombre(physical: str) -> str:
    """
    'B3'  -> 'B03'   (sin sufijo: pad a 2 digitos)
    'B8A' -> 'B8A'   (con sufijo: sin pad, coincide con STAC)
    'B11' -> 'B11'
    """
    m = _PATRON_BANDA.match(physical.strip())
    if not m:
        return physical.strip()
    numero, sufijo = m.group(1), m.group(2)
    if sufijo:
        return f"B{numero}{sufijo}"
    return f"B{int(numero):02d}"


def parse_mtd_msil2a(ruta: str | Path) -> dict:
    """
    Devuelve {banda: {'offset': float, 'cuantizacion': float}}.
    """
    tree = ET.parse(str(ruta))
    root = tree.getroot()

    cuant = None
    for el in root.iter():
        if _local(el.tag) == "BOA_QUANTIFICATION_VALUE" and el.text:
            cuant = float(el.text.strip())
            break
    if cuant is None:
        raise ValueError("No se encontro BOA_QUANTIFICATION_VALUE")

    id_a_nombre: dict[str, str] = {}
    for el in root.iter():
        if _local(el.tag) == "Spectral_Information":
            bid = el.attrib.get("bandId")
            physical = el.attrib.get("physicalBand")
            if bid is not None and physical is not None:
                id_a_nombre[bid] = _normalizar_nombre(physical)

    offsets: dict[str, float] = {}
    for el in root.iter():
        if _local(el.tag) == "BOA_ADD_OFFSET" and el.text:
            bid = el.attrib.get("band_id")
            if bid is not None:
                offsets[bid] = float(el.text.strip())

    resultado: dict[str, dict[str, float]] = {}
    for bid, offset in offsets.items():
        nombre = id_a_nombre.get(bid)
        if nombre:
            resultado[nombre] = {"offset": offset, "cuantizacion": cuant}
    return resultado