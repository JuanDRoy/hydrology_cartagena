"""
Generate the Cartagena binary water mask from MNDWI > 0.10 on the
canonical 20 m grid and report water area in SI units.

Outputs
-------
data/interim/indices/<item_id>_mascara_agua_20m.npy   bool array
data/processed/reportes/<item_id>_mascara_agua_20m.png  figure
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.vectorize.area_por_pixeles import (
    contar_pixeles, area_m2, area_ha, area_km2,
)

ITEM_ID = "S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113"
UMBRAL = 0.10
RESOLUCION_M = 20.0


def main() -> None:
    with open(ROOT / "config" / "settings.json", encoding="utf-8") as f:
        cfg = json.load(f)

    base = ROOT / cfg["rutas"]["interim"] / "indices"
    mndwi_path = base / f"{ITEM_ID}_MNDWI_cartagena_20m.npy"
    mnd = np.load(mndwi_path)
    print(f"MNDWI array: shape={mnd.shape}, dtype={mnd.dtype}")

    # Water = finite and strictly above threshold
    mask = np.isfinite(mnd) & (mnd > UMBRAL)

    n_px = contar_pixeles(mask)
    a_m2 = area_m2(mask, RESOLUCION_M)
    a_ha = area_ha(mask, RESOLUCION_M)
    a_km2 = area_km2(mask, RESOLUCION_M)

    print(f"Rule: MNDWI > {UMBRAL:.2f}")
    print(f"Grid resolution: {RESOLUCION_M:.1f} m ({RESOLUCION_M**2:.0f} m^2/pixel)")
    print(f"Water pixels: {n_px}")
    print(f"Water area: {a_m2:,.0f} m^2 = {a_ha:,.1f} ha = {a_km2:.3f} km^2")

    out_mask = base / f"{ITEM_ID}_mascara_agua_20m.npy"
    np.save(out_mask, mask)
    print(f"Saved mask: {out_mask}")

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.imshow(mask, cmap="Blues", interpolation="nearest")
    ax.set_title(
        f"Cartagena Water Mask — MNDWI > {UMBRAL:.2f} (20 m grid)\n"
        f"Water area = {a_km2:.2f} km$^2$ ({a_ha:,.0f} ha)"
    )
    # Small legend
    ax.plot([], [], color="#08306b", linewidth=8, label="Water")
    ax.plot([], [], color="white", linewidth=8, label="Non-water")
    ax.legend(loc="lower right", frameon=True, fontsize=9)
    ax.axis("off")

    out_fig = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{ITEM_ID}_mascara_agua_20m.png"
    fig.savefig(out_fig, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Figure: {out_fig}")


if __name__ == "__main__":
    main()