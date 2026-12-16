"""
Alineacion de bandas Sentinel-2 con distinta resolucion espacial.
Solo numpy: sin remuestreo por librerias externas.
"""
from __future__ import annotations
import numpy as np


def agregar_2x2(arr: np.ndarray) -> np.ndarray:
    """
    Reduce un array 2D promediando bloques 2x2 (10 m -> 20 m).

    Si las dimensiones son impares, recorta la ultima fila/columna
    para mantener correspondencia exacta con la malla de 20 m.
    """
    arr = np.asarray(arr, dtype=np.float32)
    h, w = arr.shape
    h_par = h - (h % 2)
    w_par = w - (w % 2)
    if h_par == 0 or w_par == 0:
        raise ValueError(f"Dimensiones demasiado pequenas: {arr.shape}")
    recorte = arr[:h_par, :w_par]
    return recorte.reshape(h_par // 2, 2, w_par // 2, 2).mean(axis=(1, 3), dtype=np.float32)