import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.preprocess.proyeccion import wgs84_a_utm18n, ventana_utm


class TestProyeccion(unittest.TestCase):
    def test_meridiano_central(self):
        x, y = wgs84_a_utm18n(-75.0, 0.0)
        self.assertAlmostEqual(x, 500000.0, places=3)
        self.assertAlmostEqual(y, 0.0, places=3)

    def test_cartagena_orden(self):
        x, y = wgs84_a_utm18n(-75.5, 10.4)
        self.assertLess(x, 500000.0)
        self.assertGreater(y, 1_100_000.0)
        self.assertLess(y, 1_200_000.0)

    def test_bbox_orden(self):
        x_sw, y_sw = wgs84_a_utm18n(-75.55, 10.30)
        x_ne, y_ne = wgs84_a_utm18n(-75.40, 10.45)
        self.assertLess(x_sw, x_ne)
        self.assertLess(y_sw, y_ne)

from types import SimpleNamespace


class TestVentanaUtm(unittest.TestCase):
    def setUp(self):
        self.gt = SimpleNamespace(x0=399960.0, y0=1200000.0)
        self.bbox = [-75.55, 10.30, -75.40, 10.45]

    def test_ventana_20m_cartagena(self):
        r0, r1, c0, c1 = ventana_utm(self.gt, self.bbox, 20)
        self.assertEqual((r0, c0), (2239, 1990))
        self.assertEqual((r1, c1), (3070, 2814))

    def test_ventana_10m_al_multiplicar_por_2_es_par(self):
        r0_20, r1_20, c0_20, c1_20 = ventana_utm(self.gt, self.bbox, 20)
        r0_10, r1_10 = r0_20 * 2, r1_20 * 2
        c0_10, c1_10 = c0_20 * 2, c1_20 * 2
        self.assertEqual((r1_10 - r0_10) % 2, 0)
        self.assertEqual((c1_10 - c0_10) % 2, 0)




if __name__ == "__main__":
    unittest.main()