"""
Reading local GeoTIFF/COG files using tifffile.
Returns an untransformed numpy.ndarray.
"""

from __future__ import annotations
import numpy as np
import tifffile

def leer_banda(ruta: str) -> np.array:
    """Reads the first page of a TIFF file and returns a 2D array."""
    arr = tifffile.imread(ruta)
    if arr.ndim == 3 and arr.shape[0] == 1:
        arr = arr[0]
    return arr.astype(np.float32, copy=False)

def leer_todas_las_paginas(ruta: str) -> np.ndarray:
    """Read all the pages stored in a 3D array (bands, rows, columns)"""
    return tifffile.imread(ruta).astype(np.float32, copy= False)