"""
Continuous visualization of NDWI and MNDWI on the Cartagena 20 m grid.

No thresholding is applied. Maps and diagnostics show the raw normalized
difference values in [-1, 1] so that turbid water (low NDWI, high MNDWI)
can be inspected directly.

Inputs (already computed in Week 2):
    data/interim/indices/<item_id>_NDWI_cartagena_20m.npy
    data/interim/indices/<item_id>_MNDWI_cartagena_20m.npy

Outputs:
    data/processed/reportes/<item_id>_indices_continuous.png
    data/processed/reportes/<item_id>_indices_scatter.png

All labels in English. Units: indices are dimensionless in [-1, 1].
"""
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ITEM_ID = "S2A_MSIL2A_20240301T153631_R068_T18PVS_20240301T221113"


def main() -> None:
    with open(ROOT / "config" / "settings.json", encoding="utf-8") as f:
        cfg = json.load(f)

    base = ROOT / cfg["rutas"]["interim"] / "indices"
    ndwi  = np.load(base / f"{ITEM_ID}_NDWI_cartagena_20m.npy")
    mndwi = np.load(base / f"{ITEM_ID}_MNDWI_cartagena_20m.npy")

    if ndwi.shape != mndwi.shape:
        raise SystemExit(f"Shape mismatch: {ndwi.shape} vs {mndwi.shape}")
    print(f"Grid: {ndwi.shape}, resolution 20 m")

    # Basic statistics (continuous, no threshold)
    print("\nContinuous statistics")
    for name, arr in [("NDWI ", ndwi), ("MNDWI", mndwi)]:
        v = arr[np.isfinite(arr)]
        print(f"  {name}: min={v.min():+.3f}  max={v.max():+.3f}  "
              f"mean={v.mean():+.3f}  median={np.median(v):+.3f}")

    # Fraction of pixels in relevant ranges, without declaring water
    print("\nDistribution summary (no threshold)")
    for name, arr in [("NDWI ", ndwi), ("MNDWI", mndwi)]:
        v = arr[np.isfinite(arr)]
        print(f"  {name}: "
              f"< -0.1: {np.mean(v < -0.1)*100:5.1f}%  "
              f"[-0.1, 0.0): {np.mean((v >= -0.1) & (v < 0))*100:5.1f}%  "
              f"[0.0, 0.1]: {np.mean((v >= 0) & (v <= 0.1))*100:5.1f}%  "
              f"> 0.1: {np.mean(v > 0.1)*100:5.1f}%")

    # Figure 1: maps + histograms
    fig, axes = plt.subplots(2, 2, figsize=(15, 13))

    im0 = axes[0, 0].imshow(ndwi, cmap="RdBu", vmin=-1, vmax=1)
    axes[0, 0].set_title("NDWI (20 m) — continuous, no threshold")
    axes[0, 0].axis("off")
    fig.colorbar(im0, ax=axes[0, 0], shrink=0.7,
                 label="NDWI (dimensionless, [-1, 1])")

    im1 = axes[0, 1].imshow(mndwi, cmap="RdBu", vmin=-1, vmax=1)
    axes[0, 1].set_title("MNDWI (20 m) — continuous, no threshold")
    axes[0, 1].axis("off")
    fig.colorbar(im1, ax=axes[0, 1], shrink=0.7,
                 label="MNDWI (dimensionless, [-1, 1])")

    edges = np.linspace(-1, 1, 201)
    axes[1, 0].hist(ndwi[np.isfinite(ndwi)], bins=edges, alpha=0.55,
                    label="NDWI", color="#2166ac", density=True)
    axes[1, 0].hist(mndwi[np.isfinite(mndwi)], bins=edges, alpha=0.55,
                    label="MNDWI", color="#b2182b", density=True)
    axes[1, 0].axvline(0.0, color="black", linestyle="--", linewidth=0.8)
    axes[1, 0].set_xlabel("Index value (dimensionless)")
    axes[1, 0].set_ylabel("Density")
    axes[1, 0].set_title("Continuous histograms")
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)

    # 2D density of (NDWI, MNDWI) using a 2D histogram (no threshold)
    hb = axes[1, 1].hist2d(
        ndwi[np.isfinite(ndwi)].ravel(),
        mndwi[np.isfinite(mndwi)].ravel(),
        bins=120, range=[[-1, 1], [-1, 1]],
        cmap="magma", norm=plt.matplotlib.colors.LogNorm()
    )
    axes[1, 1].plot([-1, 1], [-1, 1], color="cyan", linestyle=":",
                    linewidth=1, label="MNDWI = NDWI")
    axes[1, 1].set_xlabel("NDWI (dimensionless)")
    axes[1, 1].set_ylabel("MNDWI (dimensionless)")
    axes[1, 1].set_title("Joint distribution (log density)")
    axes[1, 1].legend(loc="lower right", fontsize=9)
    fig.colorbar(hb[3], ax=axes[1, 1], shrink=0.7, label="Pixel count (log)")

    fig.tight_layout()
    out1 = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{ITEM_ID}_indices_continuous.png"
    out1.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out1, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"\nFigure 1: {out1}")

    # Figure 2: scatter plot (subsampled for rendering) highlighting low-NDWI / high-MNDWI
    fig, ax = plt.subplots(figsize=(9, 8))
    step = 4
    a = ndwi[::step, ::step].ravel()
    b = mndwi[::step, ::step].ravel()
    m = np.isfinite(a) & np.isfinite(b)
    a, b = a[m], b[m]
    # Color by NDWI - MNDWI to show where the two disagree
    diff = a - b
    sc = ax.scatter(b, a, c=diff, cmap="coolwarm", s=2, alpha=0.35,
                    vmin=-0.3, vmax=0.3, rasterized=True)
    ax.axhline(0, color="black", linewidth=0.6)
    ax.axvline(0, color="black", linewidth=0.6)
    ax.plot([-1, 1], [-1, 1], color="gray", linestyle=":", linewidth=1)
    ax.set_xlabel("MNDWI (dimensionless)")
    ax.set_ylabel("NDWI (dimensionless)")
    ax.set_title("MNDWI vs NDWI (20 m grid, all pixels, no threshold)")
    ax.grid(True, alpha=0.3)
    fig.colorbar(sc, ax=ax, shrink=0.75, label="NDWI - MNDWI")
    out2 = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{ITEM_ID}_indices_scatter.png"
    fig.savefig(out2, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Figure 2: {out2}")


if __name__ == "__main__":
    main()