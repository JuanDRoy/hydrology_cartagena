"""Barrido de umbrales de nubosidad para la busqueda STAC de Cartagena."""
import json
import sys
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.io.stac import STAC_ENDPOINT


def contar(cuerpo: dict) -> tuple[int, dict | None]:
    resp = requests.post(STAC_ENDPOINT, json=cuerpo, timeout=60)
    resp.raise_for_status()
    feats = resp.json().get("features", [])
    return len(feats), (feats[0] if feats else None)


with open(ROOT / "config" / "settings.json", encoding="utf-8") as f:
    cfg = json.load(f)

bbox = cfg["area"]["bbox"]
print("bbox:", bbox)

# 1) Sin filtro de nube y rango amplio: confirma que hay datos en la zona.
cuerpo_base = {
    "collections": ["sentinel-2-l2a"],
    "bbox": bbox,
    "datetime": "2023-01-01T00:00:00Z/2025-01-01T00:00:00Z",
    "limit": 100,
}
n, muestra = contar(cuerpo_base)
print(f"Sin filtro nube (2023-2025): {n} escenas")
if n:
    print("  primera:", muestra["id"], "cloud_cover:", muestra["properties"].get("eo:cloud_cover"))

# 2) Mismo rango, barrido de umbrales.
for umbral in [100, 50, 30, 20, 15, 10, 5]:
    c = dict(cuerpo_base)
    c["query"] = {"eo:cloud_cover": {"lt": umbral}}
    n, _ = contar(c)
    print(f"  nube < {umbral:>3}%: {n} escenas")

# 3) Rango exacto de settings, sin filtro de nube.
ini = cfg["sentinel2"]["fecha_inicio"]
fin = cfg["sentinel2"]["fecha_fin"]
cuerpo_rango = dict(cuerpo_base)
cuerpo_rango["datetime"] = f"{ini}T00:00:00Z/{fin}T23:59:59Z"
n, muestra = contar(cuerpo_rango)
print(f"Rango settings ({ini}/{fin}) sin filtro nube: {n} escenas")
if n:
    print("  primera:", muestra["id"], "cloud_cover:", muestra["properties"].get("eo:cloud_cover"))