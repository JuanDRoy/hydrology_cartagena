import json
import sys
from pathlib import Path
import tifffile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.io.stac import buscar_escenas, listar_assets

# Load config
with open(ROOT / "config" / "settings.json", encoding="utf-8") as f:
    cfg = json.load(f)

features = buscar_escenas(
    bbox=cfg["area"]["bbox"],
    fecha_inicio=cfg["sentinel2"]["fecha_inicio"],
    fecha_fin=cfg["sentinel2"]["fecha_fin"],
    nubosidad_max=cfg["sentinel2"]["nubosidad_max"],
    limit=1,
)
feat = features[0]
print("Item id:", feat["id"])
print("proj:epsg:", feat["properties"].get("proj:epsg"))
print("raster:bands B03:", feat["assets"]["B03"].get("raster:bands"))

# Find the downloaded file
tif_path = ROOT / cfg["rutas"]["raw"] / "sentinel2" / f"{feat['id']}_B03.tif"
print("TIF:", tif_path)
with tifffile.TiffFile(str(tif_path)) as tif:
    page = tif.pages[0]
    print("Tags:")
    for tag in page.tags.values():
        if tag.code in (33922, 33550, 34264):
            print(f"  {tag.name} ({tag.code}): {tag.value}")