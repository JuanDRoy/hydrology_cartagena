"""
Sequential filtering for Cartagena at 10 m, shown as three continuous
index maps superimposed in ONE single image (one axes, three colorbars).

Order:
  1) Vegetation: NDVI = (B08 - B04)/(B08 + B04), veg = NDVI > 0.20
     -> removed from working copies
  2) Urban:      NDBI = (B11 - B08)/(B11 + B08), urb = NDBI > 0.10
     -> evaluated only on non-vegetation pixels
     -> guarded: not removed as urban if raw NDWI > 0 (probable water)
     -> removed from working copies
  3) Water:      NDWI = (B03 - B08)/(B03 + B08) on remaining pixels
     -> shown only where NDWI > 0

Because the three classes are mutually exclusive after sequential
filtering, overlaying them on the same axes is lossless: each pixel
belongs to at most one class.

Pure numpy, no for loops in processing. Single plt.show(); nothing saved.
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


def cmap_with_transparent(cmap_name: str):
    c = plt.get_cmap(cmap_name).copy()
    c.set_bad((1.0, 1.0, 1.0, 0.0))  # transparente donde hay NaN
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

    # Continuous arrays per class (NaN outside the class)
    veg_vis   = np.where(veg,   ndvi,       np.nan)
    urb_vis   = np.where(urban, ndbi,       np.nan)
    water_vis = np.where(water, ndwi_clean, np.nan)

    # Single image (one main axes) + 3 colorbars on the right
    fig = plt.figure(figsize=(12, 9))
    fig.patch.set_facecolor("white")

    gs = fig.add_gridspec(
        3, 2, width_ratios=[32, 1], wspace=0.04, hspace=0.25
    )
    ax = fig.add_subplot(gs[:, 0])
    cax1 = fig.add_subplot(gs[0, 1])
    cax2 = fig.add_subplot(gs[1, 1])
    cax3 = fig.add_subplot(gs[2, 1])

    ax.set_facecolor("white")

    # Superimpose the three continuous maps on the same axes
    im1 = ax.imshow(
        veg_vis, cmap=cmap_with_transparent("YlGn"),
        vmin=THR_VEG, vmax=0.8, interpolation="nearest",
    )
    im2 = ax.imshow(
        urb_vis, cmap=cmap_with_transparent("OrRd"),
        vmin=THR_URB, vmax=0.5, interpolation="nearest",
    )
    im3 = ax.imshow(
        water_vis, cmap=cmap_with_transparent("Blues"),
        vmin=THR_WATER, vmax=0.8, interpolation="nearest",
    )

    ax.set_title(
        "Cartagena sequential filtering — continuous indices overlaid (10 m)\n"
        f"Vegetation: {area_km2(n_veg):.2f} km$^2$   |   "
        f"Urban: {area_km2(n_urb):.2f} km$^2$   |   "
        f"Water: {area_km2(n_water):.2f} km$^2$"
    )
    ax.axis("off")

    # Colorbars on the right
    cb1 = fig.colorbar(im1, cax=cax1)
    cb1.set_label(f"NDVI > {THR_VEG:.2f} (Vegetation)", fontsize=8)
    cb1.ax.tick_params(labelsize=7)

    cb2 = fig.colorbar(im2, cax=cax2)
    cb2.set_label(f"NDBI > {THR_URB:.2f} (Urban)", fontsize=8)
    cb2.ax.tick_params(labelsize=7)

    cb3 = fig.colorbar(im3, cax=cax3)
    cb3.set_label(f"NDWI > {THR_WATER:.2f} (Water)", fontsize=8)
    cb3.ax.tick_params(labelsize=7)

    out_fig = (
        ROOT / cfg["rutas"]["processed"] / "reportes"
        / f"{item_id}_landcover_filtered_10m.png"
    )
    out_fig.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_fig, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Figure: {out_fig}")


if __name__ == "__main__":
    main()