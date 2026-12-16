import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.preprocess.alineacion import agregar_2x2


class TestAgregar2x2(unittest.TestCase):
    def test_valores_conocidos(self):
        a = np.array([
            [1, 2, 3, 4],
            [5, 6, 7, 8],
            [9, 10, 11, 12],
            [13, 14, 15, 16],
        ], dtype=np.float32)
        r = agregar_2x2(a)
        esperado = np.array([
            [(1 + 2 + 5 + 6) / 4, (3 + 4 + 7 + 8) / 4],
            [(9 + 10 + 13 + 14) / 4, (11 + 12 + 15 + 16) / 4],
        ], dtype=np.float32)
        np.testing.assert_allclose(r, esperado, rtol=1e-6)

    def test_dimensiones_impares_recorta(self):
        a = np.arange(3 * 5, dtype=np.float32).reshape(3, 5)
        r = agregar_2x2(a)
        self.assertEqual(r.shape, (1, 2))

    def test_constante(self):
        a = np.full((6, 4), 0.25, dtype=np.float32)
        r = agregar_2x2(a)
        self.assertEqual(r.shape, (3, 2))
        np.testing.assert_allclose(r, 0.25)


if __name__ == "__main__":
    unittest.main()