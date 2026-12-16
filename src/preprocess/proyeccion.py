"""
Proyeccion directa WGS84 -> UTM zona 18N (EPSG:32618).
Formulas de Transverse Mercator (Snyder, 1987, USGS Professional Paper 1395).
Solo math/numpy: sin pyproj ni GDAL.
"""
from __future__ import annotations
import math

A = 6378137.0                     # semieje mayor WGS84 (m)
F = 1.0 / 298.257223563           # aplanamiento WGS84
E2 = F * (2.0 - F)                # primera excentricidad al cuadrado
K0 = 0.9996                       # factor de escala UTM
FALSE_EASTING = 500000.0
FALSE_NORTHING = 0.0              # hemisferio norte
LON0_DEG = -75.0                  # meridiano central zona 18


def wgs84_a_utm18n(lon_deg: float, lat_deg: float) -> tuple[float, float]:
    """
    Convierte (lon, lat) en grados WGS84 a (x, y) en metros UTM 18N.
    """
    lon0 = math.radians(LON0_DEG)
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)

    e2 = E2
    ep2 = e2 / (1.0 - e2)

    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    tan_lat = math.tan(lat)

    N = A / math.sqrt(1.0 - e2 * sin_lat * sin_lat)
    T = tan_lat * tan_lat
    C = ep2 * cos_lat * cos_lat
    A_ = cos_lat * (lon - lon0)

    M = A * (
        (1.0 - e2 / 4.0 - 3.0 * e2**2 / 64.0 - 5.0 * e2**3 / 256.0) * lat
        - (3.0 * e2 / 8.0 + 3.0 * e2**2 / 32.0 + 45.0 * e2**3 / 1024.0) * math.sin(2.0 * lat)
        + (15.0 * e2**2 / 256.0 + 45.0 * e2**3 / 1024.0) * math.sin(4.0 * lat)
        - (35.0 * e2**3 / 3072.0) * math.sin(6.0 * lat)
    )

    x = K0 * N * (
        A_
        + (1.0 - T + C) * A_**3 / 6.0
        + (5.0 - 18.0 * T + T * T + 72.0 * C - 58.0 * ep2) * A_**5 / 120.0
    ) + FALSE_EASTING

    y = K0 * (
        M
        + N * tan_lat * (
            A_**2 / 2.0
            + (5.0 - T + 9.0 * C + 4.0 * C * C) * A_**4 / 24.0
            + (61.0 - 58.0 * T + T * T + 600.0 * C - 330.0 * ep2) * A_**6 / 720.0
        )
    ) + FALSE_NORTHING

    return x, y


def ventana_utm(gt, bbox: list[float], res_m: float) -> tuple[int, int, int, int]:
    """
    Ventana de pixeles (r0, r1, c0, c1) que cubre el bbox WGS84
    alineada a la malla de resolucion res_m (metros).

    gt debe tener atributos x0, y0 (esquina NW del tile en UTM).
    """
    w, s, e, n = bbox
    pts = [wgs84_a_utm18n(lon, lat)
           for lon, lat in [(w, s), (w, n), (e, s), (e, n)]]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)

    c0 = int(math.floor((x_min - gt.x0) / res_m))
    c1 = int(math.ceil((x_max - gt.x0) / res_m))
    r0 = int(math.floor((y_max - gt.y0) / (-res_m)))
    r1 = int(math.ceil((y_min - gt.y0) / (-res_m)))
    return r0, r1, c0, c1