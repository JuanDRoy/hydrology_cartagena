"""
Pixel-area computation from a boolean water mask.

Units (SI):
    resolution_m : grid spacing in metres (20.0 for Sentinel-2 SWIR 20 m)
    area_m2      : square metres
    area_ha      : hectares (1 ha = 10 000 m^2)
    area_km2     : square kilometres (1 km^2 = 1 000 000 m^2)

Only numpy is used; no external geospatial libraries.
"""
from __future__ import annotations
import numpy as np


def contar_pixeles(mascara: np.ndarray) -> int:
    """Number of True pixels in a boolean water mask."""
    return int(np.asarray(mascara, dtype=bool).sum())


def area_m2(mascara: np.ndarray, resolucion_m: float = 20.0) -> float:
    """Water area in square metres: n_pixels * (resolucion_m)^2."""
    return contar_pixeles(mascara) * (float(resolucion_m) ** 2)


def area_ha(mascara: np.ndarray, resolucion_m: float = 20.0) -> float:
    """Water area in hectares (1 ha = 10 000 m^2)."""
    return area_m2(mascara, resolucion_m) / 1e4


def area_km2(mascara: np.ndarray, resolucion_m: float = 20.0) -> float:
    """Water area in square kilometres (1 km^2 = 1 000 000 m^2)."""
    return area_m2(mascara, resolucion_m) / 1e6