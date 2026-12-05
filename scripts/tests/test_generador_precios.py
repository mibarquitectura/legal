"""
Tests de scripts/generador_precios.py sin conexión: página sintética con la estructura de las
fichas del Generador de Precios (no se versiona contenido de CYPE).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))

import generador_precios as gp  # noqa: E402
import generar_mediciones as gm  # noqa: E402

HTML = (RAIZ / "scripts" / "tests" / "fixtures" / "generador_sintetico.html").read_text(encoding="utf8")
URL = "https://generadordeprecios.info/obra_nueva/Test/Grupo/XTP010_Tabique_sintetico.html"


@mock.patch.object(gp, "descargar", lambda url, refrescar=False: HTML)
class TestFicha(unittest.TestCase):
    def test_ficha(self):
        p = gp.ficha(URL)
        self.assertEqual((p["codigo"], p["ud"]), ("XTP010", "m²"))
        self.assertEqual(p["resumen"], "Tabique sintético.")
        self.assertTrue(p["descripcion"].startswith("Tabique sintético de prueba"))
        self.assertNotIn("Precio", p["descripcion"])
        self.assertIn("mayor de 3 m²", p["criterio"])
        lineas = p["descompuesto"]["lineas"]
        self.assertEqual([l["tipo"] for l in lineas], ["material", "mano de obra", "%"])
        self.assertEqual(lineas[2]["porcentaje"], 0.02)
        self.assertTrue(p["_control"]["coincide"])
        self.assertEqual(gm.precio_unitario(p), 23.63)
        self.assertIn("[VERIFICAR]", p["fuente_precio"])

    def test_costes_indirectos(self):
        p = gp.ficha(URL, ci=0.03)
        self.assertEqual(p["descompuesto"]["lineas"][-1]["codigo"], "%CI")
        self.assertEqual(p["_control"]["precio_con_ci"], 24.34)      # 23,63 + 0,71

    def test_opciones(self):
        o = gp.opciones(HTML)
        self.assertEqual([(x["opcion"], x["seleccionada"]) for x in o], [("15", True), ("18", False)])
        self.assertTrue(o[1]["url"].endswith("_c2.html"))

    def test_hijos(self):
        h = gp.hijos("https://generadordeprecios.info/obra_nueva/Test/Grupo.html")
        self.assertEqual([(x["tipo"], x["codigo"], x["ud"]) for x in h],
                         [("partida", "XTP010", "m²"), ("partida", "XTP011", "m"), ("grupo", "", "")])

    def test_completar(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "m.json"
            datos = {"capitulos": [{"codigo": "01", "titulo": "T", "partidas": [
                {"codigo": "XTP010", "url_generador": URL, "lineas": [{"uds": 1, "largo": 2, "alto": 2.5}]}]}]}
            ruta.write_text(json.dumps(datos), encoding="utf8")
            self.assertEqual(gp.completar(ruta), [])
            p = json.loads(ruta.read_text(encoding="utf8"))["capitulos"][0]["partidas"][0]
            self.assertEqual(p["ud"], "m²")
            self.assertEqual(p["precio_base"], 23.63)
            self.assertTrue((Path(tmp) / "m.json.bak").exists())
            self.assertEqual(gm.calcular(json.loads(ruta.read_text(encoding="utf8")))["pem"], 118.15)  # 5 m² × 23,63


class TestURL(unittest.TestCase):
    def test_host_no_permitido(self):
        with self.assertRaises(ValueError):
            gp.normalizar_url("https://example.com/x.html")

    def test_no_es_partida(self):
        with mock.patch.object(gp, "descargar", lambda url, refrescar=False: HTML):
            with self.assertRaises(gp.ErrorFicha):
                gp.ficha("https://generadordeprecios.info/obra_nueva/Test/Grupo.html")


if __name__ == "__main__":
    unittest.main()
