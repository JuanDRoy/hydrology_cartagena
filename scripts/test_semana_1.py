"""
Week 1 Smoke Test:
1) Find STAC scenes for Cartagena.
2) Download a B03 band.
3) Read it using tifffile.
4) Extract the georeference using geotiff_tags.

Do not transform pixels: simply demonstrate that the acquisition pipeline
works end-to-end.
"""
import json
import sys
from pathlib import Path

# La raiz del proyecto es el padre de scripts/
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Se importa como 'src.io...' y no como 'io...' para no sombrear
# el modulo estandar io (que Python carga al arrancar).
from src.io.stac import buscar_escenas, listar_assets
from src.io.download import descargar_asset, nombre_archivo
from src.io.tiff import leer_banda
from src.io.geotiff_tags import leer_geotransform


def main() -> None:
    with open(ROOT / "config" / "settings.json", encoding="utf-8") as f:
        cfg = json.load(f)

    features = buscar_escenas(
        bbox=cfg["area"]["bbox"],
        fecha_inicio=cfg["sentinel2"]["fecha_inicio"],
        fecha_fin=cfg["sentinel2"]["fecha_fin"],
        nubosidad_max=cfg["sentinel2"]["nubosidad_max"],
        limit=5,
    )
    print(f"Escenas encontradas: {len(features)}")
    if not features:
        raise SystemExit("No hay escenas; ajustar fechas o nubosidad.")

    feat = features[0]
    item_id = feat["id"]
    print("Escena elegida:", item_id)

    assets = listar_assets(feat)
    url_b03 = assets["B03"]

    destino = Path(ROOT) / cfg["rutas"]["raw"] / "sentinel2" / nombre_archivo(item_id, "B03")
    print("Descargando a:", destino)
    descargar_asset(url_b03, destino)
    print("Descargado.")

    arr = leer_banda(str(destino))
    print("Array:", arr.shape, arr.dtype, "min/max:", float(arr.min()), float(arr.max()))

    gt = leer_geotransform(str(destino))
    print(f"GeoTIFF: x0={gt.x0}, y0={gt.y0}, dx={gt.dx}, dy={gt.dy}")


if __name__ == "__main__":
    main()