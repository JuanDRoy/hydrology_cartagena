"""
Inspecciona el histograma fino del NDWI guardado y evalua un umbral.
Trabaja solo en numpy y lee el .npy de data/interim/indices.
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def histograma_bloques(arr: np.ndarray, bins: int, rango: tuple[float, float],
                       block: int = 1024):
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
    npy_path = ROOT / cfg["rutas"]["interim"] / "indices" / f"{item_id}_NDWI.npy"
    nd = np.load(npy_path)

    print("NDWI shape:", nd.shape)
    print("min/max:", float(np.nanmin(nd)), float(np.nanmax(nd)))
    print("NaN:", int(np.isnan(nd).sum()))

    hist, edges = histograma_bloques(nd, bins=250, rango=(-0.25, 0.25))
    centros = 0.5 * (edges[:-1] + edges[1:])
    print("\nHistograma fino [-0.25, +0.25] (paso 0.01):")
    for k in range(0, 250, 5):
        izq, der = edges[k], edges[k + 5]
        s = int(hist[k:k + 5].sum())
        print(f"  [{izq:+.2f}, {der:+.2f}) : {s}")

    # Umbral candidato en el minimo del valle entre modas
    zona = (centros > -0.15) & (centros < 0.15)
    idx_valle = np.where(zona)[0][np.argmin(hist[zona])]
    umbral = float(centros[idx_valle])
    print(f"\nMinimo local en zona de valle: umbral = {umbral:+.3f}")

    # Area de agua con ese umbral (pixel 10 m x 10 m)
    area_pixel_m2 = 10.0 * 10.0
    mascara = nd > umbral
    n_agua = int(mascara.sum())
    area_km2 = n_agua * area_pixel_m2 / 1e6
    print(f"Pixeles agua (> {umbral:+.3f}): {n_agua}")
    print(f"Area: {area_km2:.2f} km^2 ({area_km2 * 100:.2f} ha)")

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(centros, hist, width=(edges[1] - edges[0]))
    ax.axvline(umbral, color="red", linestyle="--", label=f"umbral={umbral:+.3f}")
    ax.set_title("Histograma fino NDWI")
    ax.set_xlabel("NDWI")
    ax.set_ylabel("Frecuencia")
    ax.legend()
    out = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_NDWI_hist_fino.png"
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Figura:", out)


if __name__ == "__main__":
    main()