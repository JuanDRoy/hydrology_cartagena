"""
Correccion radiometrica Sentinel-2 L2A.
Formula ESA (processing baseline >= 04.00):
    L2A_BOA_i = (DN_i + BOA_ADD_OFFSET_i) / BOA_QUANTIFICATION_VALUE_i

Nota fisica:
    La correccion atmosferica y el offset pueden producir reflectancias
    ligeramente negativas en pixeles oscuros (agua profunda, sombras).
    La reflectancia fisica es no negativa; para indices normalizados se
    trunca a 0 para evitar el polo en (a+b)=0 y valores fuera de [-1,1].
    Si ambas bandas quedan en 0, diferencia_normalizada devuelve NaN.
"""
from __future__ import annotations
import numpy as np


def dn_a_reflectancia(
    dn: np.ndarray,
    offset: float,
    cuantizacion: float,
    clip_negativos: bool = True,
) -> np.ndarray:
    """Aplica la correccion radiometrica a un array de DN."""
    refl = (dn.astype(np.float32, copy=False) + np.float32(offset)) / np.float32(cuantizacion)
    if clip_negativos:
        np.clip(refl, 0.0, None, out=refl)
    return refl