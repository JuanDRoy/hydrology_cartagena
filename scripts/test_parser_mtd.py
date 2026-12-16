"""
Descarga (si hace falta) el MTD_MSIL2A.xml del primer item y lo parsea
con src.preprocess.metadata.parse_mtd_msil2a.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.io.stac import buscar_escenas
from src.io.download import descargar_asset
from src.preprocess.metadata import parse_mtd_msil2a


def main() -> None:
    with open(ROOT / "config" / "settings.json", encoding="utf-8") as f:
        cfg = json.load(f)

    feats = buscar_escenas(
        bbox=cfg["area"]["bbox"],
        fecha_inicio=cfg["sentinel2"]["fecha_inicio"],
        fecha_fin=cfg["sentinel2"]["fecha_fin"],
        nubosidad_max=cfg["sentinel2"]["nubosidad_max"],
        limit=1,
    )
    feat = feats[0]
    item_id = feat["id"]
    print("Item:", item_id)

    xml_path = ROOT / cfg["rutas"]["metadatos"] / f"{item_id}_MTD_MSIL2A.xml"
    if not xml_path.exists():
        href = feat["assets"]["product-metadata"]["href"]
        print("Descargando XML...")
        descargar_asset(href, xml_path)
    print("XML:", xml_path)

    d = parse_mtd_msil2a(xml_path)
    for banda in ("B03", "B08", "B11"):
        print(banda, d.get(banda))


if __name__ == "__main__":
    main()