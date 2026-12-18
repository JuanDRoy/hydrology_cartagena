"""
Compara NDWI_20m y MNDWI_20m en la misma grilla y produce la figura
de control. Calcula area de agua con umbrales y con regla combinada.
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    with open(ROOT / "config" / "settings.json", encoding="utf-8") as f:
        cfg = json.load(f)

    item_id = "S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113"
    base = ROOT / cfg["rutas"]["interim"] / "indices"

    nd20 = np.load(base / f"{item_id}_NDWI_cartagena_20m.npy")
    mn20 = np.load(base / f"{item_id}_MNDWI_cartagena_20m.npy")

    if nd20.shape != mn20.shape:
        raise SystemExit(f"Formas distintas: {nd20.shape} vs {mn20.shape}")
    print("Shape comun:", nd20.shape)

    # Umbrales candidatos
    thr_ndwi = 0.07  #
    thr_mndwi = 0.10  #

    mask_ndwi = nd20 > thr_ndwi
    mask_mndwi = mn20 > thr_mndwi
    mask_and = mask_ndwi & mask_mndwi
    mask_or = mask_ndwi | mask_mndwi

    area_px = 400.0  # 20 m x 20 m
    for nombre, m in [
        (f"NDWI  > {thr_ndwi}", mask_ndwi),
        (f"MNDWI > {thr_mndwi}", mask_mndwi),
        ("AND", mask_and),
        ("OR",  mask_or),
    ]:
        n = int(m.sum())
        print(f"{nombre:15s}: {n:>8d} px  {n * area_px / 1e6:7.3f} km2")

    inter = int(mask_and.sum())
    union = int(mask_or.sum())
    iou = inter / union if union else 0.0
    print(f"IoU NDWI vs MNDWI: {iou:.3f}")

    fig, axes = plt.subplots(2, 2, figsize=(14, 14))
    im0 = axes[0, 0].imshow(nd20, cmap="RdBu", vmin=-1, vmax=1)
    axes[0, 0].set_title("NDWI 20 m")
    fig.colorbar(im0, ax=axes[0, 0], shrink=0.7)

    im1 = axes[0, 1].imshow(mn20, cmap="RdBu", vmin=-1, vmax=1)
    axes[0, 1].set_title("MNDWI 20 m")
    fig.colorbar(im1, ax=axes[0, 1], shrink=0.7)

    axes[1, 0].imshow(mask_mndwi, cmap="gray")
    axes[1, 0].set_title(f"MNDWI > {thr_mndwi}")

    axes[1, 1].imshow(mask_and, cmap="gray")
    axes[1, 1].set_title(f"AND (MNDWI>{thr_mndwi} y NDWI>{thr_ndwi})")

    for ax in axes.flat:
        ax.axis("off")

    out = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_comparativa_20m.png"
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Figura:", out)


if __name__ == "__main__":
    main()