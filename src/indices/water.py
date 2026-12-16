"""
Indices de agua.

NDWI  = (Verde - NIR)   / (Verde + NIR)     McFeeters (1996)
MNDWI = (Verde - SWIR1) / (Verde + SWIR1)   Xu (2006)

Ambos requieren reflectancias BOA (no DN).
"""
from __future__ import annotations
import numpy as np
from .difference import diferencia_normalizada


def ndwi(verde: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """NDWI. verde y nir en reflectancia."""
    return diferencia_normalizada(verde, nir)


def mndwi(verde: np.ndarray, swir1: np.ndarray) -> np.ndarray:
    """
    MNDWI. verde y swir1 en reflectancia.
    Nota: en Sentinel-2, B03 es 10 m y B11 es 20 m. Alinear antes de llamar.
    """
    return diferencia_normalizada(verde, swir1)