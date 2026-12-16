"""
Calcula NDWI para la primera escena del rango configurado.

Pasos:
  - busqueda STAC (limit=1)
  - parseo MTD_MSIL2A.xml
  - descarga B08 si falta
  - correccion radiometrica de B03 y B08
  - NDWI con src.indices.water
  - guarda array en data/interim/indices/<id>_NDWI.npy
  - imprime estadisticas
  - histograma por bloques (numpy, sin copias grandes)
  - figura (hist + mapa submuestreado x10) con matplotlib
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
from src.preprocess.metadata import parse_mtd_msil2a
from src.preprocess.radiometria import dn_a_reflectancia
from src.indices.water import ndwi


def histograma_por_bloques(arr: np.ndarray, bins: int = 200,
                           rango: tuple[float, float] = (-1.0, 1.0),
                           block: int = 512):
    """Histograma de valores validos procesando filas en bloques."""
    edges = np.linspace(rango[0], rango[1], bins + 1)
    hist = np.zeros(bins, dtype=np.int64)
    n = arr.shape[0]
    for i in range(0, n, block):
        bloque = arr[i:i + block]
        validos = bloque[~np.isnan(bloque)]
        if validos.size:
            h, _ = np.histogram(validos, bins=edges)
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
    print("Item:", item_id)

    xml_path = ROOT / cfg["rutas"]["metadatos"] / f"{item_id}_MTD_MSIL2A.xml"
    meta = parse_mtd_msil2a(xml_path)

    raw_s2 = ROOT / cfg["rutas"]["raw"] / "sentinel2"

    def cargar_reflectancia(banda: str) -> np.ndarray:
        tif = raw_s2 / f"{item_id}_{banda}.tif"
        if not tif.exists():
            print(f"Descargando {banda} ...")
            descargar_asset(feat["assets"][banda]["href"], tif)
        dn = leer_banda(str(tif))
        return dn_a_reflectancia(dn, meta[banda]["offset"], meta[banda]["cuantizacion"])

    verde = cargar_reflectancia("B03")
    nir = cargar_reflectancia("B08")
    print("B03:", verde.shape, verde.dtype)
    print("B08:", nir.shape, nir.dtype)

    nd = ndwi(verde, nir)
    del verde, nir  # liberar memoria antes de histogramas

    print("NDWI shape:", nd.shape, "dtype:", nd.dtype)
    print("NDWI min/max:", float(np.nanmin(nd)), float(np.nanmax(nd)))
    print("NDWI media:", float(np.nanmean(nd)))
    print("NDWI NaN:", int(np.isnan(nd).sum()))

    out_dir = ROOT / cfg["rutas"]["interim"] / "indices"
    out_dir.mkdir(parents=True, exist_ok=True)
    npy_path = out_dir / f"{item_id}_NDWI.npy"
    np.save(npy_path, nd)
    print("Guardado:", npy_path)

    hist, edges = histograma_por_bloques(nd, bins=200, rango=(-1.0, 1.0))
    print("\nHistograma (bins de 0.05):")
    paso = 10
    for k in range(0, 200, paso):
        izq, der = edges[k], edges[k + paso]
        suma = int(hist[k:k + paso].sum())
        print(f"  [{izq:+.2f}, {der:+.2f}) : {suma}")

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    centros = 0.5 * (edges[:-1] + edges[1:])
    axes[0].bar(centros, hist, width=(edges[1] - edges[0]))
    axes[0].set_yscale("log")
    axes[0].set_title("Histograma NDWI")
    axes[0].set_xlabel("NDWI")
    axes[0].set_ylabel("Frecuencia (log)")

    sub = nd[::10, ::10]
    im = axes[1].imshow(sub, cmap="RdBu", vmin=-1, vmax=1)
    axes[1].set_title("NDWI (submuestreado x10)")
    axes[1].axis("off")
    fig.colorbar(im, ax=axes[1], shrink=0.7, label="NDWI")

    fig_path = ROOT / cfg["rutas"]["processed"] / "reportes" / f"{item_id}_NDWI.png"
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print("Figura:", fig_path)


if __name__ == "__main__":
    main()