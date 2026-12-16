"""
Tests de src.indices.difference y src.indices.water.
"""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.indices.difference import diferencia_normalizada
from src.indices.water import ndwi


class TestDiferencia(unittest.TestCase):
    def test_valores_conocidos(self):
        a = np.array([1.0, 0.5, 0.0], dtype=np.float32)
        b = np.array([0.5, 0.0, 0.0], dtype=np.float32)
        d = diferencia_normalizada(a, b)
        self.assertAlmostEqual(float(d[0]), 1.0 / 3.0, places=5)
        self.assertAlmostEqual(float(d[1]), 1.0, places=5)
        self.assertTrue(np.isnan(d[2]))

    def test_formas_incompatibles(self):
        with self.assertRaises(ValueError):
            diferencia_normalizada(np.zeros((2, 2)), np.zeros((2, 3)))


class TestNDWI(unittest.TestCase):
    def test_signo(self):
        # Agua: verde > nir -> NDWI > 0
        # Vegetacion: nir > verde -> NDWI < 0
        verde = np.array([0.20, 0.05], dtype=np.float32)
        nir = np.array([0.05, 0.40], dtype=np.float32)
        d = ndwi(verde, nir)
        self.assertGreater(float(d[0]), 0.0)
        self.assertLess(float(d[1]), 0.0)


if __name__ == "__main__":
    unittest.main()