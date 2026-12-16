"""Aplica correccion radiometrica a B03 y muestra estadisticas."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.io.stac import buscar_escenas
from src.io.tiff import leer_banda
from src.preprocess.metadata import parse_mtd_msil2a
from src.preprocess.radiometria import dn_a_reflectancia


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

    xml_path = ROOT / cfg["rutas"]["metadatos"] / f"{item_id}_MTD_MSIL2A.xml"
    meta = parse_mtd_msil2a(xml_path)

    tif_path = ROOT / cfg["rutas"]["raw"] / "sentinel2" / f"{item_id}_B03.tif"
    dn = leer_banda(str(tif_path))
    offset = meta["B03"]["offset"]
    cuant = meta["B03"]["cuantizacion"]
    refl = dn_a_reflectancia(dn, offset, cuant)

    print("DN shape:", dn.shape, "dtype:", dn.dtype)
    print("DN min/max:", float(dn.min()), float(dn.max()))
    print("Reflectancia min/max:", float(refl.min()), float(refl.max()))
    print("Reflectancia media:", float(refl.mean()))


if __name__ == "__main__":
    main()