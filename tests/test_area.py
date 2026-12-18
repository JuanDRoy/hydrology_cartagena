"""
Tests for src.vectorize.area_por_pixeles.

Uses synthetic boolean masks with known pixel counts; no network or files.
"""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.vectorize.area_por_pixeles import (
    contar_pixeles, area_m2, area_ha, area_km2,
)


class TestAreaPorPixeles(unittest.TestCase):
    def test_contar_ceros_y_unos(self):
        m = np.array([[False, True], [True, True]])
        self.assertEqual(contar_pixeles(m), 3)

    def test_area_20m(self):
        # 100 pixels at 20 m: 100 * 400 m^2 = 40 000 m^2 = 4 ha = 0.04 km^2
        m = np.ones((10, 10), dtype=bool)
        self.assertEqual(area_m2(m, 20.0), 40_000.0)
        self.assertAlmostEqual(area_ha(m, 20.0), 4.0)
        self.assertAlmostEqual(area_km2(m, 20.0), 0.04)

    def test_mascara_vacia(self):
        m = np.zeros((5, 5), dtype=bool)
        self.assertEqual(contar_pixeles(m), 0)
        self.assertEqual(area_m2(m, 20.0), 0.0)
        self.assertEqual(area_ha(m, 20.0), 0.0)
        self.assertEqual(area_km2(m, 20.0), 0.0)

    def test_resolucion_10m(self):
        # 2500 pixels at 10 m: 2500 * 100 = 250 000 m^2 = 25 ha = 0.25 km^2
        m = np.ones((50, 50), dtype=bool)
        self.assertEqual(area_m2(m, 10.0), 250_000.0)
        self.assertAlmostEqual(area_ha(m, 10.0), 25.0)
        self.assertAlmostEqual(area_km2(m, 10.0), 0.25)


if __name__ == "__main__":
    unittest.main()