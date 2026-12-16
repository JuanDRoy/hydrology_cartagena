"""
NDWI a 20 m en Cartagena, agregando B03 y B08 primero y calculando
la diferencia normalizada sobre las reflectancias agregadas.

Este es el producto canonico para comparar con MNDWI_20m.
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.io.stac import buscar_escenas
from src.io.download import descargar_asset
from src.io.tiff import leer_banda
from src.io.geotiff_tags import leer_geotransform
from src.preprocess.metadata import parse_mtd_msil2a
from src.preprocess.radiometria import dn_a_reflectancia
from src.preprocess.alineacion import agregar_2x2
from src.preprocess.proyeccion import ventana_utm
from src.indices.water import ndwi


def histograma_bloques(arr, bins, rango, block=512):
    edges = np.linspace(rango[0], rango[1], bins + 1)
    hist = np.zeros(bins, dtype=np.int64)
    for i in range(0, arr.shape[0], block):
        b = arr[i:i + block]
        v = b[~np.isnan(b)]
        if v.size:
            h, _ = np.histogram(v, bins=edges)
            hist += h
    return hist, edges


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

    raw_s2 = ROOT / cfg["rutas"]["raw"] / "sentinel2"
    tif_b03 = raw_s2 / f"{item_id}_B03.tif"
    tif_b08 = raw_s2 / f"{item_id}_B08.tif"

    gt = leer_geotransform(str(tif_b03))
    r0_20, r1_20, c0_20, c1_20 = ventana_utm(gt, cfg["area"]["bbox"], 20)
    r0_10, r1_10 = r0_20 * 2, r1_20 * 2
    c0_10, c1_10 = c0_20 * 2, c1_20 * 2

    dn_b03 = leer_banda(str(tif_b03))
    dn_b08 = leer_banda(str(tif_b08))
    verde_10 = dn_a_reflectancia(
        dn_b03[r0_10:r1_10, c0_10:c1_10],
        meta["B03"]["offset"], meta["B03"]["cuantizacion"],
    )
    nir_10 = dn_a_reflectancia(
        dn_b08[r0_10:r1_10, c0_10:c1_10],
        meta["B08"]["offset"], meta["B08"]["cuantizacion"],
    )
    del dn_b03, dn_b08

    verde_20 = agregar_2x2(verde_10)
    nir_20 = agregar_2x2(nir_10)
    del verde_10, nir_10

    nd20 = ndwi(verde_20, nir_20)
    print("NDWI_20m shape:", nd20.shape)
    print("min/max:", float(np.nanmin(nd20)), float(np.nanmax(nd20)))
    print("media:", float(np.nanmean(nd20)))

    out_dir = ROOT / cfg["rutas"]["interim"] / "indices"
    out_dir.mkdir(parents=True, exist_ok=True)
    npy_path = out_dir / f"{item_id}_NDWI_cartagena_20m.npy"
    np.save(npy_path, nd20)
    print("Guardado:", npy_path)

    hist, edges = histograma_bloques(nd20, 250, (-0.25, 0.25))
    centros = 0.5 * (edges[:-1] + edges[1:])
    zona = (centros > -0.15) & (centros < 0.15)
    umbral = float(centros[np.where(zona)[0][np.argmin(hist[zona])]])
    print(f"Valle NDWI_20m: umbral = {umbral:+.4f}")

    n_agua = int((nd20 > umbral).sum())
    area_km2 = n_agua * 400.0 / 1e6
    print(f"Pixeles agua: {n_agua}  Area: {area_km2:.3f} km2")


if __name__ == "__main__":
    main()