"""
Sequential filtering for Cartagena at 10 m, shown as continuous index maps
with white background for out-of-class pixels.

Order:
  1) Vegetation: NDVI = (B08 - B04)/(B08 + B04), veg = NDVI > 0.20
     -> removed from working copies
  2) Urban:      NDBI = (B11 - B08)/(B11 + B08), urb = NDBI > 0.10
     -> evaluated only on non-vegetation pixels
     -> guarded: not removed as urban if raw NDWI > 0 (probable water)
     -> removed from working copies
  3) Water:      NDWI = (B03 - B08)/(B03 + B08) on remaining pixels
     -> shown only where NDWI > 0 (white elsewhere, no soil "noise")

Each product is a continuous map with colorbar. Three independent plt.show().
Pure numpy, no for loops in processing. Nothing is saved.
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
from src.preprocess.proyeccion import ventana_utm
from src.indices.difference import diferencia_normalizada

THR_VEG = 0.20
THR_URB = 0.10
THR_WATER = 0.00
RES_M = 10.0


def area_km2(n_px: int, res_m: float = RES_M) -> float:
    return n_px * (res_m ** 2) / 1e6


def load_band_10m(feat, item_id, banda, meta, raw_dir,
                  r0_10, r1_10, c0_10, c1_10):
    tif = raw_dir / f"{item_id}_{banda}.tif"
    if not tif.exists():
        print(f"Downloading {banda} ...")
        descargar_asset(feat["assets"][banda]["href"], tif)
    dn = leer_banda(str(tif))
    return dn_a_reflectancia(
        dn[r0_10:r1_10, c0_10:c1_10],
        meta[banda]["offset"], meta[banda]["cuantizacion"],
    )


def load_band_20m_to_10m(feat, item_id, banda, meta, raw_dir,
                         r0_20, r1_20, c0_20, c1_20):
    tif = raw_dir / f"{item_id}_{banda}.tif"
    if not tif.exists():
        print(f"Downloading {banda} ...")
        descargar_asset(feat["assets"][banda]["href"], tif)
    dn = leer_banda(str(tif))
    refl = dn_a_reflectancia(
        dn[r0_20:r1_20, c0_20:c1_20],
        meta[banda]["offset"], meta[banda]["cuantizacion"],
    )
    return np.repeat(np.repeat(refl, 2, axis=0), 2, axis=1)


def cmap_with_white(cmap_name: str):
    c = plt.get_cmap(cmap_name).copy()
    c.set_bad("white")
    return c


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

    meta = parse_mtd_msil2a(
        ROOT / cfg["rutas"]["metadatos"] / f"{item_id}_MTD_MSIL2A.xml"
    )
    raw_dir = ROOT / cfg["rutas"]["raw"] / "sentinel2"

    gt_b03 = leer_geotransform(str(raw_dir / f"{item_id}_B03.tif"))
    r0_20, r1_20, c0_20, c1_20 = ventana_utm(gt_b03, cfg["area"]["bbox"], 20)
    r0_10, r1_10 = r0_20 * 2, r1_20 * 2
    c0_10, c1_10 = c0_20 * 2, c1_20 * 2

    green = load_band_10m(feat, item_id, "B03", meta, raw_dir, r0_10, r1_10, c0_10, c1_10)
    red   = load_band_10m(feat, item_id, "B04", meta, raw_dir, r0_10, r1_10, c0_10, c1_10)
    nir   = load_band_10m(feat, item_id, "B08", meta, raw_dir, r0_10, r1_10, c0_10, c1_10)
    swir1 = load_band_20m_to_10m(feat, item_id, "B11", meta, raw_dir, r0_20, r1_20, c0_20, c1_20)

    ndwi_raw = diferencia_normalizada(green, nir)

    # 1) Vegetation
    ndvi = diferencia_normalizada(nir, red)
    veg = np.isfinite(ndvi) & (ndvi > THR_VEG)
    n_veg = int(veg.sum())
    print(f"[1] Vegetation (NDVI > {THR_VEG:.2f}): "
          f"{n_veg} px = {area_km2(n_veg):.2f} km^2")

    green_w = green.copy()
    nir_w = nir.copy()
    swir1_w = swir1.copy()
    green_w[veg] = np.nan
    nir_w[veg] = np.nan
    swir1_w[veg] = np.nan

    # 2) Urban on non-vegetation, guarded against water
    ndbi = diferencia_normalizada(swir1_w, nir_w)
    urban_candidate = np.isfinite(ndbi) & (ndbi > THR_URB)
    urban = urban_candidate & ~(np.isfinite(ndwi_raw) & (ndwi_raw > 0.0))
    n_urb = int(urban.sum())
    print(f"[2] Urban (NDBI > {THR_URB:.2f}, non-veg, guarded): "
          f"{n_urb} px = {area_km2(n_urb):.2f} km^2")

    green_w[urban] = np.nan
    nir_w[urban] = np.nan

    # 3) Water on remaining
    ndwi_clean = diferencia_normalizada(green_w, nir_w)
    water = np.isfinite(ndwi_clean) & (ndwi_clean > THR_WATER)
    n_water = int(water.sum())
    print(f"[3] Water (NDWI > {THR_WATER:.2f}, after veg+urban): "
          f"{n_water} px = {area_km2(n_water):.2f} km^2")

    # --- Display: continuous index within class, white elsewhere ---

    veg_vis = np.where(veg, ndvi, np.nan)
    fig1, ax1 = plt.subplots(figsize=(10, 10))
    im1 = ax1.imshow(veg_vis, cmap=cmap_with_white("YlGn"),
                     vmin=THR_VEG, vmax=0.8, interpolation="nearest")
    ax1.set_title(f"1. Vegetation distribution — NDVI > {THR_VEG:.2f} (10 m)\n"
                  f"{n_veg} px = {area_km2(n_veg):.2f} km$^2$")
    ax1.axis("off")
    fig1.colorbar(im1, ax=ax1, shrink=0.7, label="NDVI (dimensionless)")
    fig1.tight_layout()
    plt.show()

    urb_vis = np.where(urban, ndbi, np.nan)
    fig2, ax2 = plt.subplots(figsize=(10, 10))
    im2 = ax2.imshow(urb_vis, cmap=cmap_with_white("OrRd"),
                     vmin=THR_URB, vmax=0.5, interpolation="nearest")
    ax2.set_title(f"2. Urban distribution — NDBI > {THR_URB:.2f} on non-vegetation\n"
                  f"{n_urb} px = {area_km2(n_urb):.2f} km$^2$")
    ax2.axis("off")
    fig2.colorbar(im2, ax=ax2, shrink=0.7, label="NDBI (dimensionless)")
    fig2.tight_layout()
    plt.show()

    water_vis = np.where(water, ndwi_clean, np.nan)
    fig3, ax3 = plt.subplots(figsize=(10, 10))
    im3 = ax3.imshow(water_vis, cmap=cmap_with_white("Blues"),
                     vmin=THR_WATER, vmax=0.8, interpolation="nearest")
    ax3.set_title(f"3. Water sources — NDWI > {THR_WATER:.2f} after veg+urban\n"
                  f"{n_water} px = {area_km2(n_water):.2f} km$^2$")
    ax3.axis("off")
    fig3.colorbar(im3, ax=ax3, shrink=0.7, label="NDWI (dimensionless)")
    fig3.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()