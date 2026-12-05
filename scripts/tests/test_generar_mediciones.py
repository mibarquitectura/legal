"""
Tests de scripts/generar_mediciones.py y scripts/bc3.py: estructura del libro, fórmulas,
cálculo de control, importe en letra, validación, base FIEBDC-3 (lectura, completado de
partidas con ref_base) y exportación .bc3.
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))

import bc3  # noqa: E402
import generar_mediciones as gm  # noqa: E402

FIX = RAIZ / "scripts" / "tests" / "fixtures"
EJEMPLO = json.loads((FIX / "mediciones_ejemplo.json").read_text(encoding="utf8"))
BASE = FIX / "base_sintetica.bc3"


def datos():
    return copy.deepcopy(EJEMPLO)


class TestControl(unittest.TestCase):
    def test_totales(self):
        c = gm.calcular(datos())
        cant = {p["codigo"]: p["cantidad"] for p in c["partidas"]}
        self.assertEqual(cant["01.01.001"], 17.97)          # 8,97 + 10,66 − 1,6646
        self.assertEqual(cant["02.001"], 22.80)
        self.assertEqual(cant["02.002"], 55.53)             # 52,26 + π·0,40·2,60
        precio = {p["codigo"]: p["precio"] for p in c["partidas"]}
        self.assertEqual(precio["02.001"], 39.21)           # descompuesto con 2 % + 3 %
        self.assertIsNone(precio["02.002"])
        self.assertEqual(c["pem"], 1557.79)
        self.assertEqual(c["gg"], 202.51)
        self.assertEqual(c["bi"], 93.47)
        self.assertEqual(c["total"], 2243.06)
        self.assertEqual(c["sin_precio"], ["02.002"])

    def test_sin_gg_bi(self):
        d = datos()
        d["parametros"]["incluir_gg_bi"] = False
        c = gm.calcular(d)
        self.assertEqual(c["gg"], 0)
        self.assertEqual(c["total"], gm.r2(c["pem"] * 1.21))

    def test_redondeo_mitad_arriba(self):
        self.assertEqual(gm.r2(2.675), 2.68)
        self.assertEqual(gm.r2(-1.005), -1.01)


class TestLetra(unittest.TestCase):
    def test_es(self):
        self.assertEqual(gm.importe_en_letra(21, "es"), "VEINTIÚN EUROS")
        self.assertEqual(gm.importe_en_letra(100, "es"), "CIEN EUROS")
        self.assertEqual(gm.importe_en_letra(101.01, "es"), "CIENTO UN EUROS CON UN CÉNTIMO")
        self.assertEqual(gm.importe_en_letra(1, "es"), "UN EURO")
        self.assertEqual(gm.importe_en_letra(21000, "es"), "VEINTIÚN MIL EUROS")
        self.assertEqual(gm.importe_en_letra(1_000_000, "es"), "UN MILLÓN EUROS")
        self.assertEqual(gm.importe_en_letra(1557.79, "es"), "MIL QUINIENTOS CINCUENTA Y SIETE EUROS CON SETENTA Y NUEVE CÉNTIMOS")

    def test_ca(self):
        self.assertEqual(gm.importe_en_letra(21, "ca"), "VINT-I-UN EUROS")
        self.assertEqual(gm.importe_en_letra(500, "ca"), "CINC-CENTS EUROS")
        self.assertEqual(gm.importe_en_letra(1.01, "ca"), "UN EURO AMB UN CÈNTIM")
        self.assertEqual(gm.importe_en_letra(2243.06, "ca"), "DOS MIL DOS-CENTS QUARANTA-TRES EUROS AMB SIS CÈNTIMS")


class TestValidacion(unittest.TestCase):
    def test_precio_y_descompuesto(self):
        d = datos()
        d["capitulos"][1]["partidas"][0]["precio"] = 10
        with self.assertRaises(gm.ErrorDatos):
            gm.validar(d)

    def test_porcentaje_como_entero(self):
        d = datos()
        d["parametros"]["iva"] = 21
        with self.assertRaises(gm.ErrorDatos):
            gm.validar(d)

    def test_codigo_repetido(self):
        d = datos()
        d["capitulos"][2]["partidas"][0]["codigo"] = "02.001"
        with self.assertRaises(gm.ErrorDatos):
            gm.validar(d)

    def test_expresion_no_admitida(self):
        d = datos()
        d["capitulos"][2]["partidas"][0]["lineas"][0] = {"expresion": "__import__('os')"}
        with self.assertRaises(ValueError):
            gm.validar(d)

    def test_sin_lineas(self):
        d = datos()
        d["capitulos"][2]["partidas"][0]["lineas"] = []
        with self.assertRaises(gm.ErrorDatos):
            gm.validar(d)


class TestLibro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        cls.c_cype = gm.generar(datos(), t / "cype.xlsx", "cype", "es", exportar_bc3=True)
        gm.generar(datos(), t / "itec.xlsx", "itec", "ca")
        gm.generar(datos(), t / "med.xlsx", "cype", "es", con_precios=False)
        cls.cype = load_workbook(t / "cype.xlsx")
        cls.itec = load_workbook(t / "itec.xlsx")
        cls.med = load_workbook(t / "med.xlsx")
        cls.dir = t

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_hojas(self):
        self.assertEqual(self.cype.sheetnames, ["Datos", "Presupuesto y mediciones", "Resumen",
                                                "Fuentes e hipótesis", "Justificación de precios"])
        self.assertEqual(self.itec.sheetnames, ["Dades", "Amidaments", "Pressupost", "Resum",
                                                "Fonts i hipòtesis", "Justificació de preus"])
        self.assertEqual(self.med.sheetnames, ["Datos", "Mediciones", "Fuentes e hipótesis"])

    def _buscar(self, ws, col, texto):
        for fila in range(1, ws.max_row + 1):
            v = ws.cell(row=fila, column=col).value
            if isinstance(v, str) and v.startswith(texto):
                return fila
        self.fail(f"no encontrado {texto!r}")

    def test_formulas_cype(self):
        ws = self.cype["Presupuesto y mediciones"]
        f = self._buscar(ws, 3, "Tabique despacho 1")
        self.assertEqual(ws.cell(row=f, column=8).value, f"=IF(COUNT(D{f}:G{f})=0,0,PRODUCT(D{f}:G{f}))")
        self.assertEqual(ws.cell(row=f, column=4).font.color.rgb, "001F4E9E")      # entrada en azul
        tot = self._buscar(ws, 3, "Total m² 01.01.001")
        self.assertEqual(ws.cell(row=tot, column=9).value, f"=ROUND(SUM(H{f}:H{tot - 1}),2)")
        self.assertEqual(ws.cell(row=tot, column=11).value, f"=ROUND(I{tot}*J{tot},2)")
        cap = self._buscar(ws, 3, "Total capítulo 01")
        self.assertTrue(ws.cell(row=cap, column=11).value.startswith("=SUBTOTAL(109,K"))
        pil = self._buscar(ws, 3, "Pilar circular")
        self.assertEqual(ws.cell(row=pil, column=8).value, "=PI()*0.40*2.60")

    def test_precio_descompuesto_vinculado(self):
        ws = self.cype["Presupuesto y mediciones"]
        f = self._buscar(ws, 1, "02.001")
        tot = next(r for r in range(f, f + 10) if ws.cell(row=r, column=9).value)
        self.assertTrue(ws.cell(row=tot, column=10).value.startswith("='Justificación de precios'!$F$"))
        wj = self.cype["Justificación de precios"]
        pct = self._buscar(wj, 3, "Medios auxiliares")
        self.assertTrue(wj.cell(row=pct, column=5).value.startswith("=SUM(F"))

    def test_sin_precio_amarillo(self):
        ws = self.cype["Presupuesto y mediciones"]
        f = self._buscar(ws, 1, "02.002")
        tot = next(r for r in range(f, f + 10) if ws.cell(row=r, column=9).value)
        self.assertIsNone(ws.cell(row=tot, column=10).value)
        self.assertEqual(ws.cell(row=tot, column=10).fill.start_color.rgb, "00FFFF00")

    def test_resumen(self):
        ws = self.cype["Resumen"]
        self.assertEqual(ws["C7"].value[:27], "='Presupuesto y mediciones'")
        pem = self._buscar(ws, 2, "PRESUPUESTO DE EJECUCIÓN MATERIAL")
        self.assertEqual(ws.cell(row=pem, column=3).value, "=SUM(C7:C9)")
        letra = self._buscar(ws, 1, "Asciende el presupuesto de ejecución material")
        self.assertIn("MIL QUINIENTOS CINCUENTA Y SIETE EUROS", ws.cell(row=letra, column=1).value)
        sp = self._buscar(ws, 2, "Partidas sin precio")
        self.assertIn("$I$7", ws.cell(row=sp, column=3).value)

    def test_itec_vinculo_amidament(self):
        ws = self.itec["Pressupost"]
        f = self._buscar(ws, 2, "02.002")
        self.assertTrue(ws.cell(row=f, column=6).value.startswith("='Amidaments'!I"))
        self.assertEqual(ws.cell(row=f, column=7).value, f"=ROUND(E{f}*F{f},2)")
        ws = self.itec["Resum"]
        # cabecera: logotipo (config/logo_atrio.png) o, si no existe, la razón social
        self.assertTrue(ws._images or ws["A1"].value == "ATRIO PROJECT, S.L.")

    def test_fuentes_pendiente(self):
        ws = self.cype["Fuentes e hipótesis"]
        f = self._buscar(ws, 1, "02.001")
        self.assertEqual(ws.cell(row=f, column=8).value, "PENDIENTE")   # notas con [VERIFICAR]
        f = self._buscar(ws, 1, "01.002")
        self.assertEqual(ws.cell(row=f, column=8).value, "OK")

    def test_impresion(self):
        ws = self.cype["Presupuesto y mediciones"]
        self.assertEqual(ws.print_title_rows, "$6:$6")
        self.assertEqual(ws.page_setup.orientation, "landscape")
        self.assertEqual(ws.freeze_panes, "A7")

    def test_bc3_exportado_relegible(self):
        b = bc3.Base(Path(self.c_cype["bc3"]))
        p = b.partida("02.001")
        self.assertEqual(p["precio"], 39.21)
        self.assertEqual(len(p["descompuesto"]["lineas"]), 7)
        pcts = [l["porcentaje"] for l in p["descompuesto"]["lineas"] if l["tipo"] == "%"]
        self.assertEqual(pcts, [0.02, 0.03])
        self.assertEqual(gm.precio_unitario(p), 39.21)
        self.assertIn("Demolición", b.partida("01.01.001")["resumen"])


class TestBC3(unittest.TestCase):
    def test_lectura(self):
        b = bc3.Base(BASE)
        self.assertEqual(b.cabecera["nombre"], "Base sintética de test")   # ANSI → cp1252
        self.assertEqual([r["codigo"] for r in b.buscar("tabique yeso")], ["XTP010"])
        self.assertEqual(b.buscar("TABIQUE sintetico")[0]["codigo"], "XTP010")  # sin acentos ni mayúsculas
        p = b.partida("XTP010")
        self.assertEqual(p["ud"], "m²")
        self.assertIn("Incluye:", p["descripcion"])
        self.assertEqual(gm.precio_unitario(p), p["precio"])               # 23,63 = descompuesto

    def test_completar_desde_base(self):
        d = datos()
        part = d["capitulos"][1]["partidas"][1]          # 02.002, sin precio
        part["ref_base"] = "XPT020"
        d["capitulos"][2]["partidas"][0]["ref_base"] = "NOEXISTE"
        avisos = bc3.completar_desde_base(d, bc3.Base(BASE))
        self.assertEqual(part["resumen"], "Pintura plástica lisa mate sobre paramentos interiores de placa de yeso.")  # manda el JSON
        self.assertEqual(gm.precio_unitario(part), 6.86)
        self.assertEqual(len(avisos), 1)
        self.assertIn("[VERIFICAR]", d["capitulos"][2]["partidas"][0]["notas"])
        c = gm.calcular(d)
        self.assertEqual(c["sin_precio"], [])
        self.assertEqual(c["difiere_de_base"], [])


class TestLogo(unittest.TestCase):
    def test_logo_si_existe(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "config").mkdir()
            Image.new("RGB", (400, 68), "white").save(raiz / "config" / "logo_atrio.png")
            original = gm.RAIZ
            gm.RAIZ = raiz
            try:
                gm.generar(datos(), raiz / "l.xlsx")
            finally:
                gm.RAIZ = original
            wb = load_workbook(raiz / "l.xlsx")
            ws = wb["Presupuesto y mediciones"]
            self.assertEqual(len(ws._images), 1)
            self.assertIsNone(ws["A1"].value)

    def test_precios_en_blanco(self):
        """Oferta de contratista: columnas de precio e importe y resumen, con los precios vacíos."""
        with tempfile.TemporaryDirectory() as tmp:
            c = gm.generar(datos(), Path(tmp) / "b.xlsx", precios_en_blanco=True)
            self.assertTrue(c["precios_en_blanco"])
            wb = load_workbook(Path(tmp) / "b.xlsx")
            self.assertNotIn("Justificación de precios", " ".join(wb.sheetnames))
            ws = wb["Presupuesto y mediciones"]
            totales = [r for r in range(gm.F_DAT, ws.max_row + 1)
                       if str(ws.cell(row=r, column=11).value or "").startswith("=ROUND(I")]
            self.assertTrue(totales)
            for r in totales:
                self.assertIsNone(ws.cell(row=r, column=10).value)
                self.assertEqual(ws.cell(row=r, column=10).border.left.style, "thin")
            res = wb["Resumen"]
            textos = [str(res.cell(row=r, column=2).value or "") for r in range(1, res.max_row + 1)]
            self.assertTrue(any(x.startswith("PRESUPUESTO DE EJECUCIÓN MATERIAL") for x in textos))
            self.assertFalse(any("Gastos generales" in x for x in textos))
            self.assertTrue(any("IVA" in x for x in textos))
            self.assertFalse(any("Asciende" in str(res.cell(row=r, column=1).value or "") for r in range(1, res.max_row + 1)))

    def test_esquema_para_ocultar(self):
        """Capítulos y partidas van en grupos de esquema; los totales ignoran las filas ocultas."""
        with tempfile.TemporaryDirectory() as tmp:
            gm.generar(datos(), Path(tmp) / "e.xlsx")
            wb = load_workbook(Path(tmp) / "e.xlsx")
        ws = wb["Presupuesto y mediciones"]

        def buscar(hoja, col, txt):
            return next(r for r in range(1, hoja.max_row + 1) if str(hoja.cell(row=r, column=col).value or "").startswith(txt))
        self.assertEqual(ws.row_dimensions[buscar(ws, 1, "01")].outlineLevel, 1)
        self.assertEqual(ws.row_dimensions[buscar(ws, 1, "02.002")].outlineLevel, 2)
        res = wb["Resumen"]
        self.assertIn("SUBTOTAL(103,", res.cell(row=buscar(res, 2, "Partidas ocultas"), column=3).value)


if __name__ == "__main__":
    unittest.main()
