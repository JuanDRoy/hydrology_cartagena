"""
Manual parsing of GeoTIFF tags using tifffile.
Extracts ModelTiepoint (33922) and ModelPixelScale (33550) without Rasterio or GDAL.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import tifffile

TAG_MODEL_TIEPOINT = 33922
TAG_MODEL_PIXEL_SCALE = 33550
TAG_MODEL_TRANSFORMATION = 34264

@dataclass
class GeoTrasform:
    """Affine transformation: x = x₀ + col × dx; y = y₀ + row × dy (dy is negative)."""
    x0: float
    y0: float
    dx: float
    dy: float

    def pixel_a_coord(self, col: int, row: int) -> tuple[float, float]:
        return self.x0 + col * self.dx, self.y0 + row * self.dy

def leer_geotransform(ruta: str) -> GeoTrasform:
    """
    Reconstructs the affine transformation from the GeoTIFF tags.

    If a ModelTransformation (34264) exists, it is used directly.
    If not, ModelTiepoint (33922) and ModelPixelScale (33550) are combined.
    """
    with tifffile.TiffFile(ruta) as tif:
        tags= tif.pages[0].tags

        if TAG_MODEL_TRANSFORMATION in tags:
            m = np.array(tags[TAG_MODEL_TRANSFORMATION].value, dtype=float)
            # 4×4 matrix in row-major order: [m00 m01 m02 m03; ...]
            x0, y0 = m[3], m[7]
            dx, dy = m[0], m[5]
            return GeoTrasform(x0=x0, y0=y0, dx=dx, dy=dy)
        if TAG_MODEL_TIEPOINT not in tags or TAG_MODEL_PIXEL_SCALE not in tags:
            raise ValueError(

                "TIFF does not have ModelTiepoint/ModelPixelScale or \n ModelTransformation; no se puede reconstruir la georreferencia."
            )

        tie = np.array(tags[TAG_MODEL_TIEPOINT].value, dtype=float).reshape((-1, 6))
        scale = np.array(tags[TAG_MODEL_PIXEL_SCALE].value, dtype=float)
        # Tiepoint: (i, j, k, x, y, z). The first one is used.
        i, j , _k, x, y, _z = tie[0]
        dx = float(scale[0])
        dy = -float(scale[1]) # and decreases as you move down the rows (north at the top)
        # x0 and y0 are the coordinates of the pixel (0,0)
        x0 = x -i * dx
        y0 = y -j * dy
        return GeoTrasform(x0=x0, y0=y0, dx=dx, dy=dy)

    