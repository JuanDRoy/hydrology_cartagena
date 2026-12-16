"""
Recorta el NDWI (guardado en data/interim/indices) al bbox de Cartagena.
Convierte el bbox EPSG:4326 a UTM 18N con formulas propias y calcula
la ventana de pixeles usando la georreferencia del GeoTIFF B03.
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.io.geotiff_tags import leer_geotransform
from src.preprocess.proyeccion import wgs84_a_utm18n, ventana_utm

def histograma_bloques(arr: np.ndarray, bins: int, rango: tuple[float, float],
                       block: int = 512):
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

    item_id = "S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113"
    tif_b03 = ROOT / cfg["rutas"]["raw"] / "sentinel2" / f"{item_id}_B03.tif"
    gt = leer_geotransform(str(tif_b03))
    print("GeoTIFF:", gt)

    # bbox = [oeste, sur, este, norte]
    w, s, e, n = cfg["area"]["bbox"]
    corners = [(w, s), (w, n), (e, s), (e, n)]
    utm = [wgs84_a_utm18n(lon, lat) for lon, lat in corners]
    xs = [p[0] for p in utm]
    ys = [p[1] for p in utm]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    print(f"UTM bbox: x=[{x_min:.1f}, {x_max:.1f}]  y=[{y_min:.1f}, {y_max:.1f}]")

    r0_20, r1_20, c0_20, c1_20 = ventana_utm(gt, cfg["area"]["bbox"], 20)
    row_min, row_max = r0_20 * 2, r1_20 * 2
    col_min, col_max = c0_20 * 2, c1_20 * 2

    print("Ventana (row_min, row_max, col_min, col_max):",
          row_min, row_max, col_min, col_max)

    npy_path = ROOT / cfg["rutas"]["interim"] / "indices" / f"{item_id}_NDWI.npy"
    nd = np.load(npy_path)
    H, W = nd.shape
    r0, r1 = max(0, row_min), min(H, row_max)
    c0, c1 = max(0, col_min), min(W, col_max)
    nd_crop = nd[r0:r1, c0:c1]
    print("Shape recortado:", nd_crop.shape)

    out_npy = ROOT / cfg["rutas"]["interim"] / "indices" / f"{item_id}_NDWI_cartagena.npy"
    np.save(out_npy, nd_crop)
    print("Guardado:", out_npy)

    print("min/max:", float(np.nanmin(nd_crop)), float(np.nanmax(nd_crop)))
    print("NaN:", int(np.isnan(nd_crop).sum()))

    hist, edges = histograma_bloques(nd_crop, bins=250, rango=(-0.25, 0.25))
    centros = 0.5 * (edges[:-1] + edges[1:])
    zona = (centros > -0.15) & (centros < 0.15)
    idx_valle = np.where(zona)[0][np.argmin(hist[zona])]
    umbral = float(centros[idx_valle])
    print(f"Valle local: umbral = {umbral:+.4f}")

    n_agua = int((nd_crop > umbral).sum())
    area_km2 = n_agua * 100.0 / 1e6  # pixel 10 m x 10 m = 100 m2
    print(f"Pixeles agua: {n_agua}")
    print(f"Area: {area_km2:.3f} km2 ({area_km2 * 100.0:.1f} ha)")

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(centros, hist, width=(edges[1] - edges[0]))
    ax.axvline(umbral, color="red", linestyle="--", label=f"umbral={umbral:+.4f}")
    ax.set_title("Histograma NDWI Cartagena (bbox)")
    ax.set_xlabel("NDWI")
    ax.set_ylabel("Frecuencia")
    ax.legend()
    out_hist = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_NDWI_cartagena_hist.png"
    fig.savefig(out_hist, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Figura histograma:", out_hist)

    fig, ax = plt.subplots(figsize=(8, 8))
    im = ax.imshow(nd_crop, cmap="RdBu", vmin=-1, vmax=1)
    ax.set_title("NDWI Cartagena (bbox)")
    ax.axis("off")
    fig.colorbar(im, ax=ax, shrink=0.7, label="NDWI")
    out_map = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_NDWI_cartagena.png"
    fig.savefig(out_map, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Figura mapa:", out_map)


if __name__ == "__main__":
    main()