"""
Calcula MNDWI en el bbox de Cartagena.

Pasos:
  - lee config y busca la primera escena (limit=1)
  - parsea MTD_MSIL2A.xml
  - descarga B11 (20 m) si falta
  - calcula ventana UTM 18N a partir del bbox
  - recorta B11 con su propia georreferencia (dx=20) y B03 alineado en pares
  - agrega B03 2x2 (10 m -> 20 m)
  - MNDWI = (B03_20m - B11) / (B03_20m + B11)
  - guarda .npy, imprime estadisticas, histograma, mapa y comparativa con NDWI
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
from src.preprocess.proyeccion import wgs84_a_utm18n
from src.indices.water import mndwi, ndwi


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


def ventana_utm(gt, bbox, res_m):
    """Devuelve (r0, r1, c0, c1) alineado a la malla de resolucion res_m."""
    w, s, e, n = bbox
    pts = [wgs84_a_utm18n(lon, lat) for lon, lat in [(w, s), (w, n), (e, s), (e, n)]]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    c0 = int(np.floor((x_min - gt.x0) / res_m))
    c1 = int(np.ceil((x_max - gt.x0) / res_m))
    r0 = int(np.floor((y_max - gt.y0) / (-res_m)))
    r1 = int(np.ceil((y_min - gt.y0) / (-res_m)))
    return r0, r1, c0, c1, (x_min, x_max, y_min, y_max)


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

    raw_s2 = ROOT / cfg["rutas"]["raw"] / "sentinel2"
    tif_b03 = raw_s2 / f"{item_id}_B03.tif"
    tif_b11 = raw_s2 / f"{item_id}_B11.tif"

    if not tif_b11.exists():
        print("Descargando B11 ...")
        descargar_asset(feat["assets"]["B11"]["href"], tif_b11)

    gt_b03 = leer_geotransform(str(tif_b03))
    gt_b11 = leer_geotransform(str(tif_b11))
    print("GeoTIFF B03:", gt_b03)
    print("GeoTIFF B11:", gt_b11)

    # Ventana en malla de 20 m (B11)
    r0_20, r1_20, c0_20, c1_20, utm = ventana_utm(gt_b11, cfg["area"]["bbox"], 20.0)
    print(f"UTM bbox: x=[{utm[0]:.1f}, {utm[1]:.1f}] y=[{utm[2]:.1f}, {utm[3]:.1f}]")
    print("Ventana 20m (B11):", r0_20, r1_20, c0_20, c1_20)

    # Misma ventana proyectada a malla 10 m (multiplicando indices por 2)
    r0_10, r1_10 = r0_20 * 2, r1_20 * 2
    c0_10, c1_10 = c0_20 * 2, c1_20 * 2
    print("Ventana 10m (B03):", r0_10, r1_10, c0_10, c1_10)

    # Cargar y recortar B11 (20 m)
    dn_b11 = leer_banda(str(tif_b11))
    b11_crop = dn_b11[r0_20:r1_20, c0_20:c1_20]
    swir1 = dn_a_reflectancia(b11_crop, meta["B11"]["offset"], meta["B11"]["cuantizacion"])
    del dn_b11, b11_crop

    # Cargar y recortar B03 (10 m) en limites pares, luego agregar 2x2
    dn_b03 = leer_banda(str(tif_b03))
    b03_crop = dn_b03[r0_10:r1_10, c0_10:c1_10]
    verde_10 = dn_a_reflectancia(b03_crop, meta["B03"]["offset"], meta["B03"]["cuantizacion"])
    del dn_b03, b03_crop
    verde_20 = agregar_2x2(verde_10)
    del verde_10

    print("verde_20:", verde_20.shape, "swir1:", swir1.shape)
    if verde_20.shape != swir1.shape:
        raise ValueError(f"Formas no coinciden: {verde_20.shape} vs {swir1.shape}")

    mnd = mndwi(verde_20, swir1)
    print("MNDWI shape:", mnd.shape, "dtype:", mnd.dtype)
    print("MNDWI min/max:", float(np.nanmin(mnd)), float(np.nanmax(mnd)))
    print("MNDWI media:", float(np.nanmean(mnd)))
    print("MNDWI NaN:", int(np.isnan(mnd).sum()))

    out_dir = ROOT / cfg["rutas"]["interim"] / "indices"
    npy_mndwi = out_dir / f"{item_id}_MNDWI_cartagena_20m.npy"
    np.save(npy_mndwi, mnd)
    print("Guardado:", npy_mndwi)

    # Histograma fino y valle
    hist, edges = histograma_bloques(mnd, bins=250, rango=(-0.25, 0.25))
    centros = 0.5 * (edges[:-1] + edges[1:])
    zona = (centros > -0.15) & (centros < 0.15)
    idx_valle = np.where(zona)[0][np.argmin(hist[zona])]
    umbral = float(centros[idx_valle])
    print(f"Valle local MNDWI: umbral = {umbral:+.4f}")

    n_agua = int((mnd > umbral).sum())
    # pixel 20m x 20m = 400 m2
    area_km2 = n_agua * 400.0 / 1e6
    print(f"Pixeles agua (> {umbral:+.4f}): {n_agua}")
    print(f"Area: {area_km2:.3f} km2 ({area_km2 * 100.0:.1f} ha)")

    # Comparativa con NDWI si existe el .npy recortado a 10m
    ndwi_path = out_dir / f"{item_id}_NDWI_cartagena.npy"
    ndwi_20 = None
    if ndwi_path.exists():
        nd_crop10 = np.load(ndwi_path)
        # Recortar desde el mismo origen par para comparar alineado
        nd_crop10_al = nd_crop10[(r0_10 - 4478):(r1_10 - 4478), (c0_10 - 3980):(c1_10 - 3980)]
        # Nota: si las dimensiones de nd_crop10_al no son multiplos exactos, agregar_2x2 recorta
        ndwi_20 = agregar_2x2(nd_crop10_al)
        # Ajustar forma si hay diferencia de 1 pixel
        h = min(ndwi_20.shape[0], mnd.shape[0])
        w = min(ndwi_20.shape[1], mnd.shape[1])
        ndwi_20 = ndwi_20[:h, :w]
        mnd_cmp = mnd[:h, :w]
    else:
        mnd_cmp = mnd

    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    axes[0].bar(centros, hist, width=(edges[1] - edges[0]), alpha=0.8)
    axes[0].axvline(umbral, color="red", linestyle="--", label=f"umbral={umbral:+.4f}")
    axes[0].set_title("Histograma MNDWI Cartagena (20 m)")
    axes[0].set_xlabel("MNDWI")
    axes[0].set_ylabel("Frecuencia")
    axes[0].legend()

    im = axes[1].imshow(mnd_cmp, cmap="RdBu", vmin=-1, vmax=1)
    axes[1].set_title("MNDWI Cartagena (20 m)")
    axes[1].axis("off")
    fig.colorbar(im, ax=axes[1], shrink=0.7, label="MNDWI")

    out_fig = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_MNDWI_cartagena.png"
    out_fig.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_fig, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Figura:", out_fig)

    if ndwi_20 is not None:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        axes[0].imshow(ndwi_20, cmap="RdBu", vmin=-1, vmax=1)
        axes[0].set_title("NDWI (20 m, agregado)")
        axes[0].axis("off")
        im = axes[1].imshow(mnd_cmp, cmap="RdBu", vmin=-1, vmax=1)
        axes[1].set_title("MNDWI (20 m)")
        axes[1].axis("off")
        fig.colorbar(im, ax=axes[1], shrink=0.7, label="indice")
        out_cmp = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_NDWI_vs_MNDWI.png"
        fig.savefig(out_cmp, dpi=120, bbox_inches="tight")
        plt.close(fig)
        print("Comparativa:", out_cmp)


if __name__ == "__main__":
    main()