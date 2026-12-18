"""
Turbidity diagnostic for Cartagena water bodies.

Three products on the canonical 20 m UTM 18N grid:
  1. NDWI standalone mask:  (B03 - B08)/(B03 + B08) > 0.05
  2. MNDWI primary mask:    (B03 - B11)/(B03 + B11) > 0.10
  3. NDTI turbidity index:  (B04 - B03)/(B04 + B03)    [Lacaux et al., 2007]

Purpose:
  Compare NDWI and MNDWI masks to identify areas captured by one
  but not the other, and evaluate their turbidity via NDTI.
  Tests whether MNDWI > 0.10 excludes turbid water.

Bands:
  B03 (green, 560 nm, 10 m), B04 (red, 665 nm, 10 m),
  B08 (NIR, 842 nm, 10 m),   B11 (SWIR1, 1610 nm, 20 m)

Outputs:
  data/interim/indices/<item_id>_NDTI_cartagena_20m.npy
  data/processed/reportes/<item_id>_turbidity_comparison.png
  data/processed/reportes/<item_id>_NDTI_histogram.png

All figure labels in English; SI units (km^2, ha).
Indices are dimensionless in [-1, 1].
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap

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
from src.indices.difference import diferencia_normalizada
from src.vectorize.area_por_pixeles import contar_pixeles, area_km2

THR_NDWI = 0.05
THR_MNDWI = 0.10
RES_M = 20.0


def load_band_20m(feat, item_id, banda, meta, raw_dir, r0_20, r1_20, c0_20, c1_20):
    """Load band, aggregate 10 m -> 20 m if needed, crop to Cartagena window."""
    tif_path = raw_dir / f"{item_id}_{banda}.tif"
    if not tif_path.exists():
        print(f"Downloading {banda} ...")
        descargar_asset(feat["assets"][banda]["href"], tif_path)
    dn = leer_banda(str(tif_path))
    gt = leer_geotransform(str(tif_path))
    if abs(gt.dx - 10.0) < 0.5:
        r0, r1 = r0_20 * 2, r1_20 * 2
        c0, c1 = c0_20 * 2, c1_20 * 2
        crop = dn[r0:r1, c0:c1]
        refl = dn_a_reflectancia(crop, meta[banda]["offset"], meta[banda]["cuantizacion"])
        return agregar_2x2(refl)
    crop = dn[r0_20:r1_20, c0_20:c1_20]
    return dn_a_reflectancia(crop, meta[banda]["offset"], meta[banda]["cuantizacion"])


def region_stats(ndti, mask):
    vals = ndti[mask & np.isfinite(ndti)]
    if vals.size == 0:
        return None
    return {
        "n": int(vals.size),
        "mean": float(vals.mean()),
        "median": float(np.median(vals)),
        "p10": float(np.percentile(vals, 10)),
        "p90": float(np.percentile(vals, 90)),
        "frac_positive": float((vals > 0).mean()),
    }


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
    meta = parse_mtd_msil2a(xml_path)

    raw_dir = ROOT / cfg["rutas"]["raw"] / "sentinel2"
    tif_b03 = raw_dir / f"{item_id}_B03.tif"
    gt = leer_geotransform(str(tif_b03))
    r0_20, r1_20, c0_20, c1_20 = ventana_utm(gt, cfg["area"]["bbox"], 20)

    print("Loading bands ...")
    green = load_band_20m(feat, item_id, "B03", meta, raw_dir, r0_20, r1_20, c0_20, c1_20)
    red   = load_band_20m(feat, item_id, "B04", meta, raw_dir, r0_20, r1_20, c0_20, c1_20)
    nir   = load_band_20m(feat, item_id, "B08", meta, raw_dir, r0_20, r1_20, c0_20, c1_20)
    swir1 = load_band_20m(feat, item_id, "B11", meta, raw_dir, r0_20, r1_20, c0_20, c1_20)

    ndwi  = diferencia_normalizada(green, nir)
    mndwi = diferencia_normalizada(green, swir1)
    ndti  = diferencia_normalizada(red, green)

    mask_ndwi  = np.isfinite(ndwi)  & (ndwi  > THR_NDWI)
    mask_mndwi = np.isfinite(mndwi) & (mndwi > THR_MNDWI)

    inter      = mask_ndwi & mask_mndwi
    only_ndwi  = mask_ndwi & ~mask_mndwi
    only_mndwi = mask_mndwi & ~mask_ndwi
    union      = mask_ndwi | mask_mndwi

    a = lambda m: area_km2(m, RES_M)
    print("\n=== Mask comparison (20 m grid, SI units) ===")
    print(f"NDWI  > {THR_NDWI:.2f}           : {contar_pixeles(mask_ndwi):>8d} px  {a(mask_ndwi):7.3f} km^2")
    print(f"MNDWI > {THR_MNDWI:.2f}           : {contar_pixeles(mask_mndwi):>8d} px  {a(mask_mndwi):7.3f} km^2")
    print(f"Intersection             : {contar_pixeles(inter):>8d} px  {a(inter):7.3f} km^2")
    print(f"NDWI only (MNDWI misses) : {contar_pixeles(only_ndwi):>8d} px  {a(only_ndwi):7.3f} km^2")
    print(f"MNDWI only (NDWI misses) : {contar_pixeles(only_mndwi):>8d} px  {a(only_mndwi):7.3f} km^2")
    print(f"Union (OR)               : {contar_pixeles(union):>8d} px  {a(union):7.3f} km^2")

    print("\n=== NDTI per region (turbidity indicator; > 0 = more turbid) ===")
    for name, m in [
        ("all pixels",        np.ones_like(mask_ndwi, dtype=bool)),
        ("intersection",      inter),
        ("NDWI only",         only_ndwi),
        ("MNDWI only",        only_mndwi),
        ("MNDWI water body",  mask_mndwi),
    ]:
        s = region_stats(ndti, m)
        if s is None:
            print(f"  {name:22s}: empty")
        else:
            print(f"  {name:22s}: n={s['n']:>7d}  mean={s['mean']:+.3f}  "
                  f"median={s['median']:+.3f}  p10={s['p10']:+.3f}  p90={s['p90']:+.3f}  "
                  f"frac(NDTI>0)={s['frac_positive']:.2f}")

    base = ROOT / cfg["rutas"]["interim"] / "indices"
    base.mkdir(parents=True, exist_ok=True)
    npy_ndti = base / f"{item_id}_NDTI_cartagena_20m.npy"
    np.save(npy_ndti, ndti)
    print(f"\nSaved NDTI: {npy_ndti}")

    # Figure 1: spatial comparison
    fig, axes = plt.subplots(2, 2, figsize=(14, 14))

    axes[0, 0].imshow(mask_mndwi, cmap="Blues", interpolation="nearest")
    axes[0, 0].set_title(
        f"MNDWI > {THR_MNDWI:.2f}\nWater area = {a(mask_mndwi):.2f} km$^2$"
    )
    axes[0, 0].axis("off")

    axes[0, 1].imshow(mask_ndwi, cmap="Blues", interpolation="nearest")
    axes[0, 1].set_title(
        f"NDWI > {THR_NDWI:.2f}\nWater area = {a(mask_ndwi):.2f} km$^2$"
    )
    axes[0, 1].axis("off")

    diff = np.zeros(mask_ndwi.shape, dtype=np.int8)
    diff[inter]      = 1
    diff[only_ndwi]  = 2
    diff[only_mndwi] = 3
    cmap_diff = ListedColormap(["white", "#08306b", "#e66101", "#7b3294"])
    axes[1, 0].imshow(diff, cmap=cmap_diff, vmin=0, vmax=3, interpolation="nearest")
    axes[1, 0].set_title("Mask difference")
    axes[1, 0].plot([], [], color="#08306b", linewidth=8,
                    label=f"Both ({a(inter):.2f} km$^2$)")
    axes[1, 0].plot([], [], color="#e66101", linewidth=8,
                    label=f"NDWI only ({a(only_ndwi):.2f} km$^2$)")
    axes[1, 0].plot([], [], color="#7b3294", linewidth=8,
                    label=f"MNDWI only ({a(only_mndwi):.2f} km$^2$)")
    axes[1, 0].legend(loc="lower right", fontsize=9, frameon=True)
    axes[1, 0].axis("off")

    im = axes[1, 1].imshow(np.clip(ndti, -0.5, 0.5),
                           cmap="YlOrRd", vmin=-0.5, vmax=0.5)
    axes[1, 1].set_title(
        "NDTI = (B04 - B03)/(B04 + B03)\nTurbidity indicator"
    )
    axes[1, 1].axis("off")
    fig.colorbar(im, ax=axes[1, 1], shrink=0.7,
                 label="NDTI (dimensionless)")

    out1 = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_turbidity_comparison.png"
    out1.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out1, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Figure 1: {out1}")

    # Figure 2: NDTI histograms by region
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    edges = np.linspace(-0.5, 0.5, 101)

    series = [
        ("MNDWI water (primary)", mask_mndwi, "#08306b"),
        ("NDWI only (MNDWI misses)", only_ndwi, "#e66101"),
        ("MNDWI only (NDWI misses)", only_mndwi, "#7b3294"),
    ]
    for name, mask, color in series:
        vals = ndti[mask & np.isfinite(ndti)]
        if vals.size:
            axes[0].hist(vals, bins=edges, alpha=0.5, color=color,
                         density=True, label=f"{name} (n={vals.size})")
    axes[0].axvline(0.0, color="black", linestyle="--", linewidth=0.8)
    axes[0].set_xlabel("NDTI (dimensionless)")
    axes[0].set_ylabel("Density")
    axes[0].set_title("NDTI distribution by region")
    axes[0].legend(fontsize=9)
    axes[0].grid(True, alpha=0.3)

    for name, mask, color in [
        ("MNDWI water", mask_mndwi, "#08306b"),
        ("NDWI only",   only_ndwi,  "#e66101"),
        ("MNDWI only",  only_mndwi, "#7b3294"),
    ]:
        vals = ndti[mask & np.isfinite(ndti)]
        if vals.size:
            sv = np.sort(vals)
            cdf = np.arange(1, sv.size + 1) / sv.size
            axes[1].plot(sv, cdf, color=color, label=name)
    axes[1].axvline(0.0, color="black", linestyle="--", linewidth=0.8)
    axes[1].set_xlabel("NDTI (dimensionless)")
    axes[1].set_ylabel("Cumulative probability")
    axes[1].set_title("NDTI cumulative distribution by region")
    axes[1].legend(fontsize=9)
    axes[1].grid(True, alpha=0.3)

    out2 = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_NDTI_histogram.png"
    fig.savefig(out2, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Figure 2: {out2}")


if __name__ == "__main__":
    main()