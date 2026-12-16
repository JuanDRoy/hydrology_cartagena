"""
Tests de src.preprocess.metadata.

Usa XML sintetico (no depende de la red ni de archivos descargados)
para probar:
  - normalizacion de nombres de banda (B3 -> B03, B8A -> B8A)
  - parseo de BOA_QUANTIFICATION_VALUE y BOA_ADD_OFFSET por banda
  - error cuando falta BOA_QUANTIFICATION_VALUE

Ejecutar desde la raiz del proyecto:
    python -m unittest tests.test_metadata -v
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.preprocess.metadata import _normalizar_nombre, parse_mtd_msil2a


XML_SINTETICO = """<?xml version="1.0" encoding="UTF-8"?>
<n1:Level-2A_User_Product
    xmlns:n1="https://psd-14.sentinel2.eo.esa.int/PSD/User_Product_Level-2A.xsd">
  <n1:General_Info>
    <Product_Image_Characteristics>
      <QUANTIFICATION_VALUES_LIST>
        <BOA_QUANTIFICATION_VALUE>10000</BOA_QUANTIFICATION_VALUE>
      </QUANTIFICATION_VALUES_LIST>
      <BOA_ADD_OFFSET_VALUES_LIST>
        <BOA_ADD_OFFSET band_id="2">-1000</BOA_ADD_OFFSET>
        <BOA_ADD_OFFSET band_id="7">-1000</BOA_ADD_OFFSET>
        <BOA_ADD_OFFSET band_id="8">-1000</BOA_ADD_OFFSET>
        <BOA_ADD_OFFSET band_id="11">-1000</BOA_ADD_OFFSET>
      </BOA_ADD_OFFSET_VALUES_LIST>
    </Product_Image_Characteristics>
    <Spectral_Information_List>
      <Spectral_Information bandId="2" physicalBand="B3"/>
      <Spectral_Information bandId="7" physicalBand="B8"/>
      <Spectral_Information bandId="8" physicalBand="B8A"/>
      <Spectral_Information bandId="11" physicalBand="B11"/>
    </Spectral_Information_List>
  </n1:General_Info>
</n1:Level-2A_User_Product>
"""


class TestNormalizarNombre(unittest.TestCase):
    def test_sin_sufijo_pad_a_dos_digitos(self):
        self.assertEqual(_normalizar_nombre("B1"), "B01")
        self.assertEqual(_normalizar_nombre("B3"), "B03")
        self.assertEqual(_normalizar_nombre("B8"), "B08")
        self.assertEqual(_normalizar_nombre("B11"), "B11")
        self.assertEqual(_normalizar_nombre("B12"), "B12")

    def test_con_sufijo_a_sin_pad(self):
        # El asset STAC se llama B8A, no B08A.
        self.assertEqual(_normalizar_nombre("B8A"), "B8A")

    def test_no_reconocido_se_devuelve_tal_cual(self):
        self.assertEqual(_normalizar_nombre("XYZ"), "XYZ")


class TestParseMtd(unittest.TestCase):
    def test_offsets_y_cuantizacion_por_banda(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mtd.xml"
            p.write_text(XML_SINTETICO, encoding="utf-8")
            d = parse_mtd_msil2a(p)

        for banda in ("B03", "B08", "B8A", "B11"):
            self.assertIn(banda, d)
            self.assertEqual(d[banda]["offset"], -1000.0)
            self.assertEqual(d[banda]["cuantizacion"], 10000.0)

    def test_falta_cuantizacion_lanza_valueerror(self):
        xml_malo = XML_SINTETICO.replace(
            "<BOA_QUANTIFICATION_VALUE>10000</BOA_QUANTIFICATION_VALUE>",
            "",
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mtd.xml"
            p.write_text(xml_malo, encoding="utf-8")
            with self.assertRaises(ValueError):
                parse_mtd_msil2a(p)


if __name__ == "__main__":
    unittest.main()