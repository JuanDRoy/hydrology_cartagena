"""
Diferencia normalizada segura: (a - b) / (a + b).
Solo numpy. Donde el denominador es cero, el resultado es NaN.
"""
from __future__ import annotations
import numpy as np


def diferencia_normalizada(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """
    Calcula (a - b) / (a + b) elemento a elemento.

    Parametros
    ----------
    a, b : np.ndarray
        Arrays de la misma forma (idealmente reflectancias float32).

    Retorna
    -------
    np.ndarray (float32)
        Resultado; NaN donde a + b == 0.
    """
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    if a.shape != b.shape:
        raise ValueError(f"Formas incompatibles: {a.shape} vs {b.shape}")

    den = a + b
    out = a - b
    validos = den != 0
    np.divide(out, den, out=out, where=validos)
    out[~validos] = np.nan
    return out