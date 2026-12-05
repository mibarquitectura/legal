#!/usr/bin/env python3
"""
generar_mediciones.py — Mediciones y presupuesto de obra: JSON estructurado → .xlsx editable.

Uso:
    python3 scripts/generar_mediciones.py <mediciones.json> [-o salida.xlsx]
                                          [--estilo cype|itec] [--idioma es|ca]
                                          [--sin-precios] [--base base.bc3] [--bc3] [--json]

Formato del JSON de entrada: docs/FORMATO_MEDICIONES.md.

Estilos:
  cype  Hoja única «Presupuesto y mediciones» (código, ud, resumen, descripción, líneas de
        medición Uds × Longitud × Anchura × Altura → Parcial, Cantidad, Precio, Importe),
        al modo del listado de CYPE Arquímedes.
  itec  Hojas separadas «Amidaments» (líneas de medición) y «Pressupost» (Núm, Codi, Ut,
        Descripció, Preu, Amidament, Import), al modo de TCQ/ITEC. El amidament del
        pressupost es un vínculo a la hoja de amidaments.

El libro es totalmente editable: parciales, cantidades, importes, totales de capítulo,
resumen, GG, BI e IVA son fórmulas de Excel. Celdas de entrada en azul; pendientes en
amarillo; marcadores [●…] y [VERIFICAR] en rojo (convención del repositorio).

Partidas de base: con --base <fichero.bc3> (Generador de Precios de CYPE, BEDEC de ITEC u
otro banco en FIEBDC-3), las partidas con "ref_base" toman código, unidad, resumen, texto
largo y descompuesto de la base (scripts/bc3.py). Con --bc3 se exporta además un .bc3 para
importar en Arquímedes / TCQ.

Salida por consola: resumen calculado en Python (mismo redondeo que las fórmulas) para
cotejar con el Excel y para el informe del agente. Con --json, en JSON.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import math
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.comments import Comment
from openpyxl.drawing.image import Image as XLImage
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.utils.units import pixels_to_EMU
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
CONFIG = RAIZ / "config" / "despacho.json"

# ---------------------------------------------------------------------------
# Textos por idioma
# ---------------------------------------------------------------------------
TXT = {
    "es": {
        "h_datos": "Datos", "h_med_pres": "Presupuesto y mediciones", "h_med": "Mediciones",
        "h_pres": "Presupuesto", "h_res": "Resumen", "h_fuentes": "Fuentes e hipótesis",
        "tit_med_pres": "PRESUPUESTO Y MEDICIONES", "tit_med": "MEDICIONES",
        "tit_pres": "PRESUPUESTO", "tit_res": "RESUMEN DE PRESUPUESTO",
        "tit_fuentes": "FUENTES, CRITERIOS DE MEDICIÓN E HIPÓTESIS",
        "codigo": "Código", "ud": "Ud", "resumen": "Resumen", "uds": "Uds.", "largo": "Longitud",
        "ancho": "Anchura", "alto": "Altura", "parcial": "Parcial", "cantidad": "Cantidad",
        "precio": "Precio", "importe": "Importe", "num": "Nº", "descripcion": "Descripción",
        "capitulo": "Capítulo", "subcapitulo": "Subcapítulo",
        "total_partida": "Total", "total_cap": "Total capítulo", "total_sub": "Total subcapítulo",
        "pem": "PRESUPUESTO DE EJECUCIÓN MATERIAL (PEM)", "gg": "Gastos generales",
        "bi": "Beneficio industrial", "suma": "Suma (PEM + GG + BI)",
        "pbl_sin_iva": "PRESUPUESTO DE EJECUCIÓN POR CONTRATA (sin IVA)", "iva": "IVA",
        "total": "PRESUPUESTO TOTAL (IVA incluido)", "pct": "%",
        "asciende_pem": "Asciende el presupuesto de ejecución material a la expresada cantidad de",
        "asciende_total": "Asciende el presupuesto total, IVA incluido, a la expresada cantidad de",
        "control_letra": "Control del importe en letra",
        "letra_ok": "Coincide con el importe calculado",
        "letra_ko": "El importe ha cambiado: regenerar el texto en letra",
        "sin_precio": "Partidas sin precio asignado",
        "ocultas": "Partidas ocultas (no cuentan en el presupuesto)",
        "ley_ocultar": "Para excluir una partida, un subcapítulo o un capítulo: pulse el botón [−] del margen izquierdo (o oculte sus filas). Lo oculto no se imprime ni cuenta en importes, PEM, IVA y total. Con [+] vuelve a contar. Los botones 1·2·3 de la esquina superior contraen o despliegan todo a la vez.",
        "proyecto": "Proyecto", "emplazamiento": "Emplazamiento", "promotor": "Promotor / cliente",
        "ref": "Ref. interna", "fase": "Fase / documento", "fecha": "Fecha", "autor": "Autor",
        "fuente_precios": "Base de precios", "moneda": "Moneda",
        "leyenda": "LEYENDA E INSTRUCCIONES DE EDICIÓN",
        "ley_azul": "Texto azul: dato de entrada (dimensión, precio, porcentaje). Editable.",
        "ley_negro": "Texto negro: fórmula. No sobrescribir.",
        "ley_verde": "Texto verde: vínculo a otra hoja del libro.",
        "ley_amarillo": "Relleno amarillo: dato pendiente o a verificar (p. ej. partida sin precio).",
        "ley_rojo": "Texto rojo: marcador [●…] o [VERIFICAR] — dato que no consta en la documentación.",
        "ley_filas": "Para añadir una línea de medición, inserte una fila ENTRE las líneas existentes de la partida (no debajo del total) y copie la fórmula del Parcial de la fila superior.",
        "ley_deduc": "Las deducciones (huecos, etc.) se introducen con Uds. negativas.",
        "ley_ejemplo": "Ejemplo de línea: «Tabique cocina» · Uds. 1 · Longitud 3,45 · Altura 2,60 → Parcial 8,97.",
        "supuestos": "Hipótesis generales", "criterios": "Criterios de medición",
        "fuente": "Fuente (plano / memoria / dato)", "criterio": "Criterio de medición",
        "notas": "Notas / hipótesis", "estado": "Estado", "pendiente": "PENDIENTE", "ok": "OK",
        "firma_lugar": "Barcelona", "firma_cargo": "El técnico redactor",
        "cliente": "Cliente", "tit_oferta": "MEDICIONES Y PRESUPUESTO", "contratista": "Empresa contratista", "nif": "NIF",
        "fecha_firma": "Fecha, firma y sello", "ley_oferta": "Casilla recuadrada: precio unitario a cumplimentar por el contratista. Importes, PEM, IVA y total se calculan solos.",
        "base_blanco": "Precios unitarios a cumplimentar por el contratista.",
        "euros": "EUROS", "con": "CON", "centimos": "CÉNTIMOS",
        "pagina": "Página &P de &N",
        "h_just": "Justificación de precios", "tit_just": "JUSTIFICACIÓN DE PRECIOS (DESCOMPUESTOS)",
        "rend": "Rendimiento", "precio_total": "Precio total por", "base_pct": "s/ suma anterior",
        "precio_base": "Precio en la base de origen",
    },
    "ca": {
        "h_datos": "Dades", "h_med_pres": "Pressupost i amidaments", "h_med": "Amidaments",
        "h_pres": "Pressupost", "h_res": "Resum", "h_fuentes": "Fonts i hipòtesis",
        "tit_med_pres": "PRESSUPOST I AMIDAMENTS", "tit_med": "AMIDAMENTS",
        "tit_pres": "PRESSUPOST", "tit_res": "RESUM DE PRESSUPOST",
        "tit_fuentes": "FONTS, CRITERIS D'AMIDAMENT I HIPÒTESIS",
        "codigo": "Codi", "ud": "Ut", "resumen": "Descripció", "uds": "Unitats", "largo": "Llargada",
        "ancho": "Amplada", "alto": "Alçada", "parcial": "Parcial", "cantidad": "Amidament",
        "precio": "Preu", "importe": "Import", "num": "Núm.", "descripcion": "Descripció",
        "capitulo": "Capítol", "subcapitulo": "Subcapítol",
        "total_partida": "Total", "total_cap": "Total capítol", "total_sub": "Total subcapítol",
        "pem": "PRESSUPOST D'EXECUCIÓ MATERIAL (PEM)", "gg": "Despeses generals",
        "bi": "Benefici industrial", "suma": "Suma (PEM + DG + BI)",
        "pbl_sin_iva": "PRESSUPOST D'EXECUCIÓ PER CONTRACTE (sense IVA)", "iva": "IVA",
        "total": "PRESSUPOST TOTAL (IVA inclòs)", "pct": "%",
        "asciende_pem": "Puja el pressupost d'execució material a l'esmentada quantitat de",
        "asciende_total": "Puja el pressupost total, IVA inclòs, a l'esmentada quantitat de",
        "control_letra": "Control de l'import en lletra",
        "letra_ok": "Coincideix amb l'import calculat",
        "letra_ko": "L'import ha canviat: cal regenerar el text en lletra",
        "sin_precio": "Partides sense preu assignat",
        "ocultas": "Partides ocultes (no compten al pressupost)",
        "ley_ocultar": "Per excloure una partida, un subcapítol o un capítol: premeu el botó [−] del marge esquerre (o amagueu-ne les files). El que s'amaga no s'imprimeix ni compta en imports, PEM, IVA i total. Amb [+] torna a comptar. Els botons 1·2·3 de la cantonada superior contrauen o despleguen tot alhora.",
        "proyecto": "Projecte", "emplazamiento": "Emplaçament", "promotor": "Promotor / client",
        "ref": "Ref. interna", "fase": "Fase / document", "fecha": "Data", "autor": "Autor",
        "fuente_precios": "Base de preus", "moneda": "Moneda",
        "leyenda": "LLEGENDA I INSTRUCCIONS D'EDICIÓ",
        "ley_azul": "Text blau: dada d'entrada (dimensió, preu, percentatge). Editable.",
        "ley_negro": "Text negre: fórmula. No sobreescriure.",
        "ley_verde": "Text verd: vincle a un altre full del llibre.",
        "ley_amarillo": "Fons groc: dada pendent o per verificar (p. ex. partida sense preu).",
        "ley_rojo": "Text vermell: marcador [●…] o [VERIFICAR] — dada que no consta a la documentació.",
        "ley_filas": "Per afegir una línia d'amidament, inseriu una fila ENTRE les línies existents de la partida (no sota el total) i copieu la fórmula del Parcial de la fila superior.",
        "ley_deduc": "Les deduccions (obertures, etc.) s'introdueixen amb Unitats negatives.",
        "ley_ejemplo": "Exemple de línia: «Envà cuina» · Unitats 1 · Llargada 3,45 · Alçada 2,60 → Parcial 8,97.",
        "supuestos": "Hipòtesis generals", "criterios": "Criteris d'amidament",
        "fuente": "Font (plànol / memòria / dada)", "criterio": "Criteri d'amidament",
        "notas": "Notes / hipòtesis", "estado": "Estat", "pendiente": "PENDENT", "ok": "OK",
        "firma_lugar": "Barcelona", "firma_cargo": "El tècnic redactor",
        "cliente": "Client", "tit_oferta": "AMIDAMENTS I PRESSUPOST", "contratista": "Empresa contractista", "nif": "NIF",
        "fecha_firma": "Data, signatura i segell", "ley_oferta": "Casella requadrada: preu unitari a emplenar pel contractista. Imports, PEM, IVA i total es calculen sols.",
        "base_blanco": "Preus unitaris a emplenar pel contractista.",
        "euros": "EUROS", "con": "AMB", "centimos": "CÈNTIMS",
        "pagina": "Pàgina &P de &N",
        "h_just": "Justificació de preus", "tit_just": "JUSTIFICACIÓ DE PREUS (DESCOMPOSTOS)",
        "rend": "Rendiment", "precio_total": "Preu total per", "base_pct": "s/ suma anterior",
        "precio_base": "Preu a la base d'origen",
    },
}

# ---------------------------------------------------------------------------
# Estilo gráfico
# ---------------------------------------------------------------------------
FUENTE = "Arial"
AZUL, NEGRO, VERDE, ROJO, BLANCO = "1F4E9E", "1F1F1F", "2E7D32", "C62828", "FFFFFF"
C_CAP = "1F1F1F"       # franja de capítulo (tinta del logotipo)
C_SUB = "D9D9D9"       # franja de subcapítulo (gris medio)
C_PART = "EDEDED"      # franja de partida (gris claro)
C_CAB = "404040"       # cabecera de columnas (grafito)
C_CEBRA = "F7F7F7"     # franja alterna de líneas de medición
C_TOT = "F2F2F2"       # franja de total de partida
C_ACENTO = "7F7F7F"    # filete de acento (gris neutro)
C_GRIS = "595959"      # texto secundario
C_OK_F, C_OK_T = "E3EFDD", "2E5E2A"          # estado OK
C_PEND_F, C_PEND_T = "FBE7C2", "8A5200"      # estado PENDIENTE
C_AMAR = "FFFF00"
F_CAB, F_DAT = 6, 7      # fila de la cabecera de columnas y primera fila de datos
FMT_DIM = '#,##0.00;-#,##0.00;""'
FMT_NUM = "#,##0.00"
FMT_EUR = '#,##0.00 "€"'
FMT_PCT = "0.00%"

fino = Side(style="thin", color="808080")
pelo = Side(style="hair", color="BFBFBF")
acento = Side(style="medium", color=C_ACENTO)
B_PELO = Border(bottom=pelo)
B_CAJA = Border(left=fino, right=fino, top=fino, bottom=fino)   # casilla a cumplimentar
B_TOT = Border(top=fino, bottom=fino)
B_PART = Border(top=fino)
B_ACENTO = Border(bottom=acento)
medio = Side(style="medium", color="1F1F1F")
B_TOP = Border(top=fino)
B_TOP_M = Border(top=medio)
B_BOT = Border(bottom=medio)

RE_MARCADOR = re.compile(r"\[●[^\]]*\]|\[VERIFICAR[^\]]*\]")


def f(bold=False, color=NEGRO, size=9, italic=False):
    return Font(name=FUENTE, size=size, bold=bold, color=color, italic=italic)


def relleno(color):
    return PatternFill("solid", start_color=color, end_color=color)


def color_texto(texto: str, defecto=NEGRO) -> str:
    return ROJO if texto and RE_MARCADOR.search(str(texto)) else defecto


def alto_fila(texto: str, ancho_col: float, pt_linea: float = 12.0) -> float:
    """Estimación de altura para texto con ajuste (Arial 9)."""
    if not texto:
        return pt_linea
    car_linea = max(10, int(ancho_col * 1.1))
    lineas = 0
    for parrafo in str(texto).split("\n"):
        lineas += max(1, math.ceil(len(parrafo) / car_linea))
    return max(pt_linea, lineas * pt_linea + 2)


# ---------------------------------------------------------------------------
# Redondeo y cálculo de control (idéntico a las fórmulas)
# ---------------------------------------------------------------------------
def r2(x: float) -> float:
    return float(Decimal(repr(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


RE_EXPR_OK = re.compile(r"^[0-9.,+\-*/^()\sA-Z]*$")
FUNCIONES_EXPR = {"PI": "math.pi", "SQRT": "math.sqrt", "RAIZ": "math.sqrt"}


def validar_expresion(expr: str) -> str:
    e = expr.strip().lstrip("=")
    if not RE_EXPR_OK.match(e.upper()):
        raise ValueError(f"expresión no admitida: {expr!r}")
    for nombre in re.findall(r"[A-Za-z]+", e):
        if nombre.upper() not in FUNCIONES_EXPR:
            raise ValueError(f"función no admitida en expresión {expr!r}: {nombre} (solo PI(), SQRT())")
    return e.replace(",", ".")


def evaluar_expresion(expr: str) -> float:
    e = validar_expresion(expr)
    py = e.replace("^", "**")
    py = re.sub(r"PI\(\)", "math.pi", py, flags=re.I)
    py = re.sub(r"(SQRT|RAIZ)\(", "math.sqrt(", py, flags=re.I)
    return float(eval(py, {"__builtins__": {}, "math": math}))  # noqa: S307 — expresión validada


def expresion_excel(expr: str) -> str:
    e = validar_expresion(expr)
    return "=" + re.sub(r"RAIZ\(", "SQRT(", e, flags=re.I)


def parcial_linea(l: dict) -> float:
    if l.get("expresion"):
        return evaluar_expresion(l["expresion"])
    vals = [l.get(k) for k in ("uds", "largo", "ancho", "alto") if l.get(k) is not None]
    return math.prod(vals) if vals else 0.0


def es_linea_pct(d: dict) -> bool:
    return d.get("tipo") == "%" or "porcentaje" in d


def precio_unitario(p: dict) -> float | None:
    """Precio de la partida: el del descompuesto si lo tiene (mismo redondeo que el Excel:
    importe de cada línea a 2 decimales; líneas % sobre la suma de las anteriores)."""
    desc = (p.get("descompuesto") or {}).get("lineas")
    if not desc:
        return p.get("precio")
    importes = []
    for d in desc:
        if es_linea_pct(d):
            importes.append(r2((d.get("porcentaje") or 0) * sum(importes)))
        else:
            if d.get("precio") is None or d.get("rendimiento") is None:
                return None
            importes.append(r2(d["rendimiento"] * d["precio"]))
    return r2(sum(importes))


# ---------------------------------------------------------------------------
# Importe en letra (es / ca)
# ---------------------------------------------------------------------------
_ES_U = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez",
         "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho",
         "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés", "veinticuatro",
         "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
_ES_D = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
_ES_C = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos",
         6: "seiscientos", 7: "setecientos", 8: "ochocientos", 9: "novecientos"}


def _es_0_999(n: int) -> str:
    if n == 100:
        return "cien"
    c, resto = divmod(n, 100)
    partes = [_ES_C[c]] if c else []
    if resto:
        if resto < 30:
            partes.append(_ES_U[resto])
        else:
            d, u = divmod(resto, 10)
            partes.append(_ES_D[d] + (f" y {_ES_U[u]}" if u else ""))
    return " ".join(partes)


def _apocope_es(t: str) -> str:
    if t.endswith("veintiuno"):
        return t[:-9] + "veintiún"
    if t.endswith("uno"):
        return t[:-3] + "un"
    return t


def _es_entero(n: int) -> str:
    if n == 0:
        return "cero"
    mill, resto = divmod(n, 1_000_000)
    miles, unid = divmod(resto, 1000)
    partes = []
    if mill:
        partes.append("un millón" if mill == 1 else _apocope_es(_es_entero(mill)) + " millones")
    if miles:
        partes.append("mil" if miles == 1 else _apocope_es(_es_0_999(miles)) + " mil")
    if unid:
        partes.append(_es_0_999(unid))
    return " ".join(partes)


_CA_U = ["zero", "un", "dos", "tres", "quatre", "cinc", "sis", "set", "vuit", "nou", "deu", "onze",
         "dotze", "tretze", "catorze", "quinze", "setze", "disset", "divuit", "dinou"]
_CA_D = {2: "vint", 3: "trenta", 4: "quaranta", 5: "cinquanta", 6: "seixanta", 7: "setanta", 8: "vuitanta", 9: "noranta"}


def _ca_0_999(n: int) -> str:
    c, resto = divmod(n, 100)
    partes = []
    if c:
        partes.append("cent" if c == 1 else f"{_CA_U[c]}-cents")
    if resto:
        if resto < 20:
            partes.append(_CA_U[resto])
        else:
            d, u = divmod(resto, 10)
            if not u:
                partes.append(_CA_D[d])
            else:
                partes.append(_CA_D[d] + ("-i-" if d == 2 else "-") + _CA_U[u])
    return " ".join(partes)


def _ca_entero(n: int) -> str:
    if n == 0:
        return "zero"
    mill, resto = divmod(n, 1_000_000)
    miles, unid = divmod(resto, 1000)
    partes = []
    if mill:
        partes.append("un milió" if mill == 1 else _ca_entero(mill) + " milions")
    if miles:
        partes.append("mil" if miles == 1 else _ca_0_999(miles) + " mil")
    if unid:
        partes.append(_ca_0_999(unid))
    return " ".join(partes)


def importe_en_letra(x: float, idioma: str) -> str:
    cent_total = int(Decimal(repr(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)
    euros, cent = divmod(cent_total, 100)
    t = TXT[idioma]
    ent = _ca_entero if idioma == "ca" else (lambda n: _apocope_es(_es_entero(n)))
    u_eur = t["euros"] if euros != 1 else t["euros"][:-1]          # EURO / EUROS
    txt = f"{ent(euros)} {u_eur}"
    if cent:
        u_cent = t["centimos"] if cent != 1 else t["centimos"][:-1]  # CÉNTIMO / CÈNTIM
        txt += f" {t['con']} {ent(cent)} {u_cent}"
    return txt.upper()


# ---------------------------------------------------------------------------
# Validación del JSON
# ---------------------------------------------------------------------------
class ErrorDatos(ValueError):
    pass


def _num(v, donde):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ErrorDatos(f"{donde}: se esperaba número, hay {v!r}")
    return float(v)


def validar(datos: dict) -> None:
    if not isinstance(datos.get("capitulos"), list) or not datos["capitulos"]:
        raise ErrorDatos("falta la lista 'capitulos' (no vacía)")
    codigos = set()

    def rec(cap, ruta):
        if not cap.get("codigo") or not cap.get("titulo"):
            raise ErrorDatos(f"{ruta}: capítulo sin 'codigo' o 'titulo'")
        if not cap.get("partidas") and not cap.get("subcapitulos"):
            raise ErrorDatos(f"{ruta} ({cap['codigo']}): capítulo sin partidas ni subcapítulos")
        for i, s in enumerate(cap.get("subcapitulos", [])):
            rec(s, f"{ruta}.subcapitulos[{i}]")
        for j, p in enumerate(cap.get("partidas", [])):
            d = f"{ruta} partida {p.get('codigo', j)}"
            for campo in ("codigo", "ud", "resumen"):
                if not p.get(campo):
                    raise ErrorDatos(f"{d}: falta '{campo}'")
            if p["codigo"] in codigos:
                raise ErrorDatos(f"{d}: código de partida repetido")
            codigos.add(p["codigo"])
            _num(p.get("precio"), f"{d}.precio")
            desc = p.get("descompuesto")
            if desc is not None:
                if not isinstance(desc, dict) or not desc.get("lineas"):
                    raise ErrorDatos(f"{d}.descompuesto: se espera {{'lineas': [...]}} no vacío")
                if p.get("precio") is not None:
                    raise ErrorDatos(f"{d}: tiene 'precio' y 'descompuesto' a la vez; el precio sale del descompuesto")
                for k, x in enumerate(desc["lineas"]):
                    if not x.get("descripcion") and not x.get("codigo"):
                        raise ErrorDatos(f"{d}.descompuesto.lineas[{k}]: falta 'codigo' o 'descripcion'")
                    if es_linea_pct(x):
                        v = _num(x.get("porcentaje"), f"{d}.descompuesto.lineas[{k}].porcentaje")
                        if v is None or v > 1:
                            raise ErrorDatos(f"{d}.descompuesto.lineas[{k}].porcentaje: fracción (0.02 = 2 %)")
                    else:
                        _num(x.get("rendimiento"), f"{d}.descompuesto.lineas[{k}].rendimiento")
                        _num(x.get("precio"), f"{d}.descompuesto.lineas[{k}].precio")
            if not p.get("lineas"):
                raise ErrorDatos(f"{d}: sin líneas de medición (para una partida alzada: una línea con uds 1)")
            for k, l in enumerate(p["lineas"]):
                for campo in ("uds", "largo", "ancho", "alto"):
                    _num(l.get(campo), f"{d}.lineas[{k}].{campo}")
                if l.get("expresion"):
                    validar_expresion(str(l["expresion"]))

    for i, c in enumerate(datos["capitulos"]):
        rec(c, f"capitulos[{i}]")
    par = datos.get("parametros", {})
    for k in ("gastos_generales", "beneficio_industrial", "iva"):
        v = _num(par.get(k), f"parametros.{k}")
        if v is not None and v > 1:
            raise ErrorDatos(f"parametros.{k} = {v}: expresar como fracción (0.13, no 13)")


# ---------------------------------------------------------------------------
# Escritura de hojas
# ---------------------------------------------------------------------------
def cfg_despacho() -> dict:
    try:
        return json.loads(CONFIG.read_text(encoding="utf8"))
    except (OSError, json.JSONDecodeError):
        return {}


def ruta_logo(despacho: dict) -> Path | None:
    """Logotipo para el Excel: config/logo_atrio.png (ruta de config/despacho.json). En los
    listados de mediciones se inserta siempre que exista el fichero; el interruptor
    'logotipo.activo' de la configuración rige solo para los escritos .docx."""
    ruta = despacho.get("formato_documentos", {}).get("logotipo", {}).get("ruta", "config/logo_atrio.png")
    p = RAIZ / ruta
    return p if p.is_file() else None


def preparar_hoja(ws, anchos: list[float], titulo_doc: str, proyecto: dict, t: dict, despacho: dict, horizontal=False):
    for i, w in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ultima = get_column_letter(len(anchos))
    razon = despacho.get("despacho", {}).get("razon_social", "ATRIO PROJECT, S.L.")
    n = len(anchos)
    # Filas 1-2: membrete (logotipo a la izquierda; documento y referencia a la derecha),
    # cerrado por un filete grueso. Filas 3-4: banda gris con obra y emplazamiento.
    for fila, alto in ((1, 26), (2, 15), (3, 22), (4, 16), (5, 17)):
        ws.row_dimensions[fila].height = alto
    logo = ruta_logo(despacho)
    if logo:
        img = XLImage(str(logo))
        alto_px = 26
        ancho_px = int(img.width * alto_px / img.height)
        img.width, img.height = ancho_px, alto_px
        img.anchor = OneCellAnchor(_from=AnchorMarker(col=0, colOff=pixels_to_EMU(6), row=0, rowOff=pixels_to_EMU(14)),
                                   ext=XDRPositiveSize2D(pixels_to_EMU(ancho_px), pixels_to_EMU(alto_px)))
        ws.add_image(img)
    else:
        ws["A1"] = razon
        ws["A1"].font = f(bold=True, size=13, color=C_CAP)
        ws["A1"].alignment = Alignment(vertical="bottom", indent=1)
    c = ws[f"{ultima}1"]
    c.value = titulo_doc
    c.font = f(bold=True, size=16, color=C_CAP)
    c.alignment = Alignment(horizontal="right", vertical="bottom")
    ref = proyecto.get("ref_atrio")
    fecha = proyecto.get("fecha") or "[●FECHA]"
    sub = "   ·   ".join(x for x in (f"{t['ref']} {ref}" if ref else None, f"{t['fecha']}: {fecha}") if x)
    c = ws[f"{ultima}2"]
    c.value = sub
    c.font = f(size=9, color=color_texto(sub, C_GRIS))
    c.alignment = Alignment(horizontal="right", vertical="top")
    for col in range(1, n + 1):
        ws.cell(row=2, column=col).border = Border(bottom=Side(style="thick", color=C_CAP))
    tit = proyecto.get("titulo") or "[●TÍTULO DEL PROYECTO]"
    cliente = proyecto.get("promotor") or "[●CLIENTE]"
    empl = proyecto.get("emplazamiento") or "[●EMPLAZAMIENTO]"

    def etiquetado(etiqueta, valor, negrita):
        return CellRichText(
            TextBlock(InlineFont(rFont=FUENTE, sz=8, color=C_GRIS), f"{etiqueta.upper()}   "),
            TextBlock(InlineFont(rFont=FUENTE, sz=9, b=negrita, color=color_texto(valor, C_CAP if negrita else C_GRIS)), valor))

    for fila, txt, fuente, vert in ((3, tit, f(bold=True, size=11, color=color_texto(tit)), "bottom"),
                                    (4, etiquetado(t["cliente"], cliente, True), None, "center"),
                                    (5, etiquetado(t["emplazamiento"], empl, False), None, "center")):
        for col in range(1, n + 1):
            ws.cell(row=fila, column=col).fill = relleno(C_PART)
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=n)
        c = ws.cell(row=fila, column=1, value=txt)
        if fuente:
            c.font = fuente
        c.alignment = Alignment(vertical=vert, indent=1, shrink_to_fit=True)
    for col in range(1, n + 1):  # separación blanca entre la banda y la cabecera de columnas
        ws.cell(row=5, column=col).border = Border(bottom=Side(style="thick", color=BLANCO))
    ws.sheet_properties.tabColor = C_CAP
    # Configuración de impresión
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = "landscape" if horizontal else "portrait"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = ws.page_margins.right = 0.5
    ws.page_margins.top = 0.7
    ws.page_margins.bottom = 0.7
    ws.oddFooter.left.text = f"{razon} — {proyecto.get('ref_atrio', '')}".rstrip(" —")
    ws.oddFooter.left.size = 8
    ws.oddFooter.left.font = FUENTE
    ws.oddFooter.right.text = t["pagina"]
    ws.oddFooter.right.size = 8
    ws.oddFooter.right.font = FUENTE
    ws.oddHeader.right.text = titulo_doc
    ws.oddHeader.right.size = 8
    ws.oddHeader.right.font = FUENTE
    ws.sheet_view.showGridLines = False


def cabecera_columnas(ws, fila: int, textos: list[str], alin_der_desde: int):
    for i, txt in enumerate(textos, start=1):
        c = ws.cell(row=fila, column=i, value=txt)
        c.font = f(bold=True, color=BLANCO)
        c.fill = relleno(C_CAB)
        c.alignment = Alignment(horizontal="right" if i >= alin_der_desde else "left", vertical="center",
                                indent=0 if i >= alin_der_desde else 1)
        c.border = B_ACENTO
    ws.row_dimensions[fila].height = 20
    ws.print_title_rows = f"{fila}:{fila}"
    ws.freeze_panes = ws.cell(row=fila + 1, column=1)


def fila_capitulo(ws, fila, ncols, codigo, titulo, nivel):
    ws.cell(row=fila, column=1, value=codigo)
    ws.cell(row=fila, column=3 if ncols > 7 or nivel >= 0 else 2, value=titulo)
    for col in range(1, ncols + 1):
        c = ws.cell(row=fila, column=col)
        if nivel == 0:
            c.fill = relleno(C_CAP)
            c.font = f(bold=True, color=BLANCO, size=10)
        else:
            c.fill = relleno(C_SUB)
            c.font = f(bold=True, color=C_CAP)
        c.alignment = Alignment(vertical="center", indent=1 if col == 1 else 0)
    ws.row_dimensions[fila].height = 20 if nivel == 0 else 17


def agrupar(ws, desde: int, hasta: int, nivel: int):
    """Esquema de Excel (botones [−]/[+] del margen): al contraer el grupo, sus filas se ocultan y,
    como los totales usan SUBTOTAL(109), dejan de contar en el presupuesto."""
    for fila in range(desde, hasta + 1):
        d = ws.row_dimensions[fila]
        d.outlineLevel = max(d.outlineLevel or 0, min(nivel, 7))


class Escritor:
    """Escribe el bloque de mediciones (y opcionalmente precios) recorriendo capítulos."""

    def __init__(self, ws, t, con_precios: bool, ref_precio: dict | None = None, en_blanco: bool = False):
        self.en_blanco = en_blanco              # precios a rellenar por el contratista
        self.ref_precio = ref_precio or {}      # código partida → "'Hoja'!F12" (descompuesto)
        self.ws = ws
        self.t = t
        self.con_precios = con_precios
        self.fila = F_DAT
        self.ncols = 11 if con_precios else 9
        self.ref_cantidad: dict[str, str] = {}   # código partida → celda de cantidad
        self.ref_importe: dict[str, str] = {}
        self.ref_cap: dict[str, str] = {}        # código capítulo → celda total (solo con precios)
        self.filas_partida: list[int] = []

    def capitulo(self, cap: dict, nivel: int = 0):
        ws, t = self.ws, self.t
        fila_cap = self.fila
        fila_capitulo(ws, fila_cap, self.ncols, cap["codigo"], cap["titulo"].upper() if nivel == 0 else cap["titulo"], nivel)
        self.fila += 1
        inicio = self.fila
        for sub in cap.get("subcapitulos", []):
            self.capitulo(sub, nivel + 1)
        for p in cap.get("partidas", []):
            self.partida(p, nivel + 2)
        fin = self.fila - 1
        agrupar(ws, fila_cap, self.fila if self.con_precios else self.fila - 2, nivel + 1)
        if self.con_precios:
            etiqueta = f"{t['total_cap'] if nivel == 0 else t['total_sub']} {cap['codigo']} {cap['titulo']}"
            c = ws.cell(row=self.fila, column=3, value=etiqueta)
            c.font = f(bold=True, color=C_CAP)
            c.alignment = Alignment(horizontal="right", wrap_text=True)
            ws.row_dimensions[self.fila].height = alto_fila(etiqueta, 48)
            tot = ws.cell(row=self.fila, column=11, value=f"=SUBTOTAL(109,K{inicio}:K{fin})")
            tot.font = f(bold=True, color=C_CAP)
            tot.number_format = FMT_EUR
            for col in range(1, 12):
                ws.cell(row=self.fila, column=col).border = Border(top=medio, bottom=acento if nivel == 0 else None)
                if nivel == 0:
                    ws.cell(row=self.fila, column=col).fill = relleno(C_SUB)
            ws.row_dimensions[self.fila].height = max(18, ws.row_dimensions[self.fila].height or 18)
            c.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)
            tot.alignment = Alignment(vertical="center")
            self.ref_cap[cap["codigo"]] = f"K{self.fila}"
            self.fila += 2
        else:
            self.fila += 1

    def partida(self, p: dict, nivel_esquema: int = 2):
        ws, t = self.ws, self.t
        r = self.fila
        self.filas_partida.append(r)
        ws.cell(row=r, column=1, value=p["codigo"]).font = f(bold=True)
        ws.cell(row=r, column=2, value=p["ud"]).font = f(bold=True)
        c = ws.cell(row=r, column=3, value=p["resumen"])
        c.font = f(bold=True, color=color_texto(p["resumen"]))
        c.alignment = Alignment(wrap_text=True, vertical="top")
        for col in range(1, self.ncols + 1):
            ws.cell(row=r, column=col).fill = relleno(C_PART)
            ws.cell(row=r, column=col).border = B_PART
            ws.cell(row=r, column=col).alignment = Alignment(wrap_text=(col == 3), vertical="center",
                                                             indent=1 if col == 1 else 0)
        ws.row_dimensions[r].height = alto_fila(p["resumen"], 44) + 4
        self.fila += 1
        if p.get("descripcion"):
            d = ws.cell(row=self.fila, column=3, value=p["descripcion"])
            d.font = f(color=color_texto(p["descripcion"], C_GRIS), size=8)
            d.alignment = Alignment(wrap_text=True, vertical="center", horizontal="justify")
            ws.row_dimensions[self.fila].height = alto_fila(p["descripcion"], 62, 10.5) + 8
            self.fila += 1
        primera = self.fila
        for n_linea, l in enumerate(p["lineas"]):
            fl = self.fila
            for col in range(3, 9):       # franja alterna y filete fino bajo cada línea de medición
                celda = ws.cell(row=fl, column=col)
                celda.border = B_PELO
                if n_linea % 2 == 0:
                    celda.fill = relleno(C_CEBRA)
            com = l.get("comentario", "")
            cc = ws.cell(row=fl, column=3, value=com)
            cc.font = f(italic=False, color=color_texto(com, "404040"))
            cc.alignment = Alignment(indent=1, wrap_text=True, vertical="center")
            ws.row_dimensions[fl].height = max(14, alto_fila(com, 44) + 2 if len(com) > 50 else 14)
            for col, k in zip(range(4, 8), ("uds", "largo", "ancho", "alto")):
                v = l.get(k)
                cel = ws.cell(row=fl, column=col, value=v)
                cel.font = f(color=AZUL)
                cel.number_format = FMT_DIM
                cel.alignment = Alignment(vertical="center")
            if l.get("expresion"):
                h = ws.cell(row=fl, column=8, value=expresion_excel(str(l["expresion"])))
                h.font = f(color=AZUL)
                h.comment = Comment(f"Expresión de medición: {l['expresion']}", "ATRIO")
            else:
                h = ws.cell(row=fl, column=8, value=f"=IF(COUNT(D{fl}:G{fl})=0,0,PRODUCT(D{fl}:G{fl}))")
                h.font = f()
            h.number_format = FMT_NUM
            h.alignment = Alignment(vertical="center")
            if l.get("nota"):
                cc.comment = Comment(str(l["nota"]), "ATRIO")
            self.fila += 1
        ultima = self.fila - 1
        ft = self.fila
        for col in range(3, self.ncols + 1):      # franja de total de partida
            ws.cell(row=ft, column=col).fill = relleno(C_TOT)
            ws.cell(row=ft, column=col).border = B_TOT
        ws.row_dimensions[ft].height = 16
        et = ws.cell(row=ft, column=3, value=f"{t['total_partida']} {p['ud']} {p['codigo']}")
        et.alignment = Alignment(horizontal="right", vertical="center")
        et.font = f(bold=True, color=C_GRIS, size=8)
        q = ws.cell(row=ft, column=9, value=f"=ROUND(SUM(H{primera}:H{ultima}),2)")
        q.font = f(bold=True, size=10)
        q.number_format = FMT_NUM
        q.alignment = Alignment(vertical="center")
        self.ref_cantidad[p["codigo"]] = f"I{ft}"
        if self.con_precios:
            precio = p.get("precio")
            if p["codigo"] in self.ref_precio:
                pc = ws.cell(row=ft, column=10, value="=" + self.ref_precio[p["codigo"]])
                pc.font = f(bold=True, color=VERDE)
            else:
                pc = ws.cell(row=ft, column=10, value=precio)
                pc.font = f(bold=True, color=AZUL)
            pc.number_format = FMT_EUR
            if p["codigo"] in self.ref_precio:
                pass
            elif self.en_blanco:
                pc.fill = relleno(BLANCO)
                pc.border = B_CAJA
            elif precio is None:
                pc.fill = relleno(C_AMAR)
                pc.comment = Comment("[●PRECIO] Sin precio en la documentación de partida.", "ATRIO")
            elif p.get("fuente_precio"):
                pc.comment = Comment(f"Fuente del precio: {p['fuente_precio']}", "ATRIO")
            im = ws.cell(row=ft, column=11, value=f"=ROUND(I{ft}*J{ft},2)")
            im.font = f(bold=True)
            im.number_format = FMT_EUR
            self.ref_importe[p["codigo"]] = f"K{ft}"
        agrupar(ws, r, ft, nivel_esquema)
        self.fila += 2  # línea en blanco entre partidas (lleva el botón [−] del grupo)


class EscritorPresupuestoITEC:
    """Hoja «Pressupost» al modo TCQ: Núm | Codi | Ut | Descripció | Preu | Amidament | Import."""

    def __init__(self, ws, t, hoja_med: str, ref_cantidad: dict, ref_precio: dict | None = None, en_blanco: bool = False):
        self.en_blanco = en_blanco
        self.ref_precio = ref_precio or {}
        self.ws, self.t = ws, t
        self.hoja_med = hoja_med
        self.ref_cantidad = ref_cantidad
        self.fila = F_DAT
        self.ncols = 7
        self.ref_cap: dict[str, str] = {}
        self.ref_importe: dict[str, str] = {}

    def capitulo(self, cap: dict, nivel: int = 0):
        ws, t = self.ws, self.t
        fila_cap = self.fila
        fila_capitulo(ws, self.fila, self.ncols, cap["codigo"], cap["titulo"].upper() if nivel == 0 else cap["titulo"], nivel)
        # en esta hoja la descripción va en la columna D
        val = ws.cell(row=self.fila, column=3).value
        ws.cell(row=self.fila, column=3).value = None
        ws.cell(row=self.fila, column=4).value = val
        self.fila += 1
        inicio = self.fila
        for sub in cap.get("subcapitulos", []):
            self.capitulo(sub, nivel + 1)
        for n, p in enumerate(cap.get("partidas", []), start=1):
            self.partida(n, p)
        fin = self.fila - 1
        etiqueta = f"{t['total_cap'] if nivel == 0 else t['total_sub']} {cap['codigo']} {cap['titulo']}"
        c = ws.cell(row=self.fila, column=4, value=etiqueta)
        c.font = f(bold=True, color=C_CAP)
        c.alignment = Alignment(horizontal="right", wrap_text=True)
        ws.row_dimensions[self.fila].height = alto_fila(etiqueta, 55)
        tot = ws.cell(row=self.fila, column=7, value=f"=SUBTOTAL(109,G{inicio}:G{fin})")
        tot.font = f(bold=True, color=C_CAP)
        tot.number_format = FMT_EUR
        for col in range(1, 8):
            ws.cell(row=self.fila, column=col).border = Border(top=medio, bottom=acento if nivel == 0 else None)
            if nivel == 0:
                ws.cell(row=self.fila, column=col).fill = relleno(C_SUB)
        self.ref_cap[cap["codigo"]] = f"G{self.fila}"
        agrupar(ws, fila_cap, self.fila, nivel + 1)
        self.fila += 2

    def partida(self, n: int, p: dict):
        ws = self.ws
        r = self.fila
        ws.cell(row=r, column=1, value=n).font = f()
        ws.cell(row=r, column=2, value=p["codigo"]).font = f(bold=True)
        ws.cell(row=r, column=3, value=p["ud"]).font = f()
        texto = p["resumen"] + (f"\n{p['descripcion']}" if p.get("descripcion") else "")
        d = ws.cell(row=r, column=4, value=texto)
        d.font = f(color=color_texto(texto))
        d.alignment = Alignment(wrap_text=True, vertical="top", horizontal="justify")
        ws.row_dimensions[r].height = alto_fila(texto, 55)
        precio = p.get("precio")
        if p["codigo"] in self.ref_precio:
            pc = ws.cell(row=r, column=5, value="=" + self.ref_precio[p["codigo"]])
            pc.font = f(color=VERDE)
        else:
            pc = ws.cell(row=r, column=5, value=precio)
            pc.font = f(color=AZUL)
        pc.number_format = FMT_EUR
        if p["codigo"] in self.ref_precio:
            pass
        elif self.en_blanco:
            pc.border = B_CAJA
        elif precio is None:
            pc.fill = relleno(C_AMAR)
            pc.comment = Comment("[●PREU] Sense preu a la documentació de partida.", "ATRIO")
        elif p.get("fuente_precio"):
            pc.comment = Comment(f"Font del preu: {p['fuente_precio']}", "ATRIO")
        q = ws.cell(row=r, column=6, value=f"='{self.hoja_med}'!{self.ref_cantidad[p['codigo']]}")
        q.font = f(color=VERDE)
        q.number_format = FMT_NUM
        im = ws.cell(row=r, column=7, value=f"=ROUND(E{r}*F{r},2)")
        im.font = f(bold=True)
        im.number_format = FMT_EUR
        for col in (1, 2, 3, 5, 6, 7):
            ws.cell(row=r, column=col).alignment = Alignment(vertical="top", horizontal="right" if col >= 5 else "left")
        for col in range(1, 8):
            ws.cell(row=r, column=col).border = B_PELO
            if n % 2 == 1:
                ws.cell(row=r, column=col).fill = relleno(C_CEBRA)
        if precio is None and p["codigo"] not in self.ref_precio:
            pc.fill = relleno(C_AMAR)
        self.ref_importe[p["codigo"]] = f"G{r}"
        self.fila += 1


# ---------------------------------------------------------------------------
# Cálculo de control
# ---------------------------------------------------------------------------
def calcular(datos: dict) -> dict:
    par = datos.get("parametros", {})
    gg = par.get("gastos_generales", 0.13)
    bi = par.get("beneficio_industrial", 0.06)
    iva = par.get("iva", 0.21)
    partidas, capitulos = [], []

    def rec(cap):
        total = 0.0
        for s in cap.get("subcapitulos", []):
            total += rec(s)
        for p in cap.get("partidas", []):
            cant = r2(sum(parcial_linea(l) for l in p["lineas"]))
            pu = precio_unitario(p)
            imp = r2(cant * pu) if pu is not None else 0.0
            partidas.append({"codigo": p["codigo"], "ud": p["ud"], "resumen": p["resumen"],
                             "cantidad": cant, "precio": pu, "importe": imp,
                             "descompuesto": bool((p.get("descompuesto") or {}).get("lineas")),
                             "precio_base": p.get("precio_base")})
            total += imp
        return total

    for c in datos["capitulos"]:
        capitulos.append({"codigo": c["codigo"], "titulo": c["titulo"], "importe": r2(rec(c))})
    pem = r2(sum(c["importe"] for c in capitulos))
    incluir_gg_bi = par.get("incluir_gg_bi", True)
    v_gg = r2(pem * gg) if incluir_gg_bi else 0.0
    v_bi = r2(pem * bi) if incluir_gg_bi else 0.0
    base = r2(pem + v_gg + v_bi)
    v_iva = r2(base * iva)
    return {"partidas": partidas, "capitulos": capitulos, "pem": pem, "gg": v_gg, "bi": v_bi,
            "base_iva": base, "iva": v_iva, "total": r2(base + v_iva),
            "sin_precio": [p["codigo"] for p in partidas if p["precio"] is None],
            "difiere_de_base": [p["codigo"] for p in partidas
                                if p["precio_base"] is not None and p["precio"] is not None
                                and abs(p["precio"] - p["precio_base"]) > 0.011]}


# ---------------------------------------------------------------------------
# Hojas auxiliares
# ---------------------------------------------------------------------------
def hoja_datos(wb, datos, t, despacho, estilo, idioma, con_precios=True, en_blanco=False):
    ws = wb.active
    ws.title = t["h_datos"]
    proyecto = datos.get("proyecto", {})
    titulo = t["tit_med"] if not con_precios else t["tit_med_pres"] if estilo == "cype" else t["tit_pres"]
    preparar_hoja(ws, [28, 90], titulo, proyecto, t, despacho)
    firmante = despacho.get("firmante", {})
    autor = proyecto.get("autor") or ", ".join(x for x in [
        firmante.get("nombre_completo"),
        firmante.get("titulacion" if idioma == "ca" else "titulacion_es"),
        f"col. {firmante.get('numero_colegiado')} {firmante.get('colegio')}" if firmante.get("numero_colegiado") else None,
    ] if x)
    filas = [
        (t["proyecto"], proyecto.get("titulo") or "[●TÍTULO DEL PROYECTO]"),
        (t["emplazamiento"], proyecto.get("emplazamiento") or "[●EMPLAZAMIENTO]"),
        (t["promotor"], proyecto.get("promotor") or "[●PROMOTOR]"),
        (t["ref"], proyecto.get("ref_atrio") or "[●REF]"),
        (t["fase"], proyecto.get("fase") or "[●FASE]"),
        (t["fecha"], proyecto.get("fecha") or "[●FECHA]"),
        (t["autor"], autor or "[●AUTOR]"),
        (t["fuente_precios"], t["base_blanco"] if en_blanco else proyecto.get("base_precios") or "[●BASE DE PRECIOS]"),
        (t["moneda"], "EUR (€)"),
    ]
    r = F_CAB
    for k, v in filas:
        e = ws.cell(row=r, column=1, value=k)
        e.font = f(bold=True, color=C_GRIS)
        e.fill = relleno(C_PART)
        e.alignment = Alignment(vertical="center", indent=1)
        c = ws.cell(row=r, column=2, value=v)
        c.font = f(color=color_texto(v), size=10)
        c.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
        e.border = c.border = B_PELO
        ws.row_dimensions[r].height = max(18, alto_fila(v, 80) + 6)
        r += 1
    r += 1
    for col in (1, 2):
        ws.cell(row=r, column=col).fill = relleno(C_CAP)
    ws.cell(row=r, column=1, value=t["leyenda"]).font = f(bold=True, color=BLANCO, size=9)
    ws.cell(row=r, column=1).alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[r].height = 18
    r += 1
    muestras = [("123,45", AZUL, None, t["ley_azul"]), ("Σ 456,78", NEGRO, None, t["ley_negro"]),
                ("→ 456,78", VERDE, None, t["ley_verde"]), ("", NEGRO, C_AMAR, t["ley_amarillo"]),
                ("[●DATO]", ROJO, None, t["ley_rojo"])] + ([("□", NEGRO, None, t["ley_oferta"])] if en_blanco else []) + [
                ("[−] / [+]", NEGRO, None, t["ley_ocultar"]),
                ("", NEGRO, None, t["ley_filas"]),
                ("", NEGRO, None, t["ley_deduc"]), ("", NEGRO, None, t["ley_ejemplo"])]
    for muestra, col, fill, texto in muestras:
        m = ws.cell(row=r, column=1, value=muestra or None)
        m.font = f(color=col)
        if fill:
            m.fill = relleno(fill)
        m.alignment = Alignment(horizontal="center", vertical="center")
        c = ws.cell(row=r, column=2, value=texto)
        c.font = f(color=C_GRIS)
        c.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
        m.border = c.border = B_PELO
        ws.row_dimensions[r].height = alto_fila(texto, 85) + 5
        r += 1


def hoja_resumen(wb, datos, t, despacho, hoja_pres, ref_cap, ref_precio_col, idioma, control, en_blanco=False):
    ws = wb.create_sheet(t["h_res"])
    proyecto = datos.get("proyecto", {})
    par = datos.get("parametros", {})
    preparar_hoja(ws, [10, 62, 18, 10], t["tit_res"], proyecto, t, despacho)
    cabecera_columnas(ws, F_CAB, [t["capitulo"], t["resumen"], t["importe"], t["pct"]], 3)
    r = F_DAT
    primera = r
    n_cap = len(datos["capitulos"])
    fila_pem = primera + n_cap + 1
    for cap in datos["capitulos"]:
        for col in range(1, 5):
            ws.cell(row=r, column=col).border = B_PELO
            if (r - primera) % 2 == 0:
                ws.cell(row=r, column=col).fill = relleno(C_CEBRA)
        ws.row_dimensions[r].height = max(16, alto_fila(cap["titulo"].upper(), 56) + 4)
        ws.cell(row=r, column=1, value=cap["codigo"]).font = f()
        ws.cell(row=r, column=2, value=cap["titulo"].upper()).font = f()
        ws.cell(row=r, column=2).alignment = Alignment(wrap_text=True, vertical="center")
        ws.cell(row=r, column=1).alignment = Alignment(vertical="center")
        c = ws.cell(row=r, column=3, value=f"='{hoja_pres}'!{ref_cap[cap['codigo']]}")
        c.font = f(color=VERDE)
        c.number_format = FMT_EUR
        p = ws.cell(row=r, column=4, value=f"=IF($C${fila_pem}=0,0,C{r}/$C${fila_pem})")
        p.font = f()
        p.number_format = FMT_PCT
        r += 1
    ultima = r - 1
    r += 1  # = fila_pem
    ws.cell(row=r, column=2, value=t["pem"]).font = f(bold=True)
    c = ws.cell(row=r, column=3, value=f"=SUM(C{primera}:C{ultima})")
    c.font = f(bold=True)
    c.number_format = FMT_EUR
    for col in range(1, 5):
        ws.cell(row=r, column=col).border = Border(top=medio, bottom=acento)
        ws.cell(row=r, column=col).fill = relleno(C_SUB)
    ws.row_dimensions[r].height = 20
    pc = ws.cell(row=r, column=4, value=f"=SUM(D{primera}:D{ultima})")
    pc.font = f(bold=True)
    pc.number_format = FMT_PCT
    pem = f"C{r}"
    r += 2
    incluir = par.get("incluir_gg_bi", not en_blanco)   # oferta de contratista: PEM + IVA salvo indicación
    filas_suma = [pem]
    if incluir:
        for clave, valor in (("gg", par.get("gastos_generales", 0.13)), ("bi", par.get("beneficio_industrial", 0.06))):
            ws.cell(row=r, column=2, value=t[clave]).font = f()
            pct = ws.cell(row=r, column=4, value=valor)
            pct.font = f(color=AZUL)
            pct.number_format = FMT_PCT
            pct.fill = relleno(C_AMAR) if clave + "_verificar" in par else PatternFill()
            v = ws.cell(row=r, column=3, value=f"=ROUND({pem}*D{r},2)")
            v.font = f()
            v.number_format = FMT_EUR
            filas_suma.append(f"C{r}")
            r += 1
        ws.cell(row=r, column=2, value=t["pbl_sin_iva"]).font = f(bold=True)
        s = ws.cell(row=r, column=3, value="=" + "+".join(filas_suma))
        s.font = f(bold=True)
        s.number_format = FMT_EUR
        for col in range(2, 4):
            ws.cell(row=r, column=col).border = B_TOP
        base = f"C{r}"
        r += 1
    else:
        base = pem
    ws.cell(row=r, column=2, value=t["iva"]).font = f()
    pi = ws.cell(row=r, column=4, value=par.get("iva", 0.21))
    pi.font = f(color=AZUL)
    pi.number_format = FMT_PCT
    vi = ws.cell(row=r, column=3, value=f"=ROUND({base}*D{r},2)")
    vi.font = f()
    vi.number_format = FMT_EUR
    iva_ref = f"C{r}"
    r += 1
    ws.cell(row=r, column=2, value=t["total"]).font = f(bold=True, size=10, color=BLANCO)
    tt = ws.cell(row=r, column=3, value=f"={base}+{iva_ref}")
    tt.font = f(bold=True, size=11, color=BLANCO)
    tt.number_format = FMT_EUR
    for col in range(1, 5):
        ws.cell(row=r, column=col).fill = relleno(C_CAP)
        ws.cell(row=r, column=col).alignment = Alignment(vertical="center")
    ws.row_dimensions[r].height = 22
    total = f"C{r}"
    r += 2
    # Importe en letra (texto generado) + control de vigencia
    for etiqueta, ref, valor in () if en_blanco else ((t["asciende_pem"], pem, control["pem"]), (t["asciende_total"], total, control["total"])):
        texto = f"{etiqueta} {importe_en_letra(valor, idioma)}."
        c = ws.cell(row=r, column=1, value=texto)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
        c.font = f(bold=True)
        c.alignment = Alignment(wrap_text=True, vertical="top", horizontal="justify")
        ws.row_dimensions[r].height = alto_fila(texto, 95)
        r += 1
        ws.cell(row=r, column=2, value=t["control_letra"]).font = f(italic=True, size=8, color="808080")
        k = ws.cell(row=r, column=3, value=f'=IF(ROUND({ref},2)={valor:.2f},"{t["letra_ok"]}","{t["letra_ko"]}")')
        k.font = f(italic=True, size=8, color="808080")
        r += 2
    ws.cell(row=r, column=2, value=t["sin_precio"]).font = f(italic=True, size=8, color="808080")
    rng_ud, rng_pr = ref_precio_col
    s = ws.cell(row=r, column=3, value=f"=SUMPRODUCT((LEN({rng_ud})>0)*(LEN({rng_pr})=0))")
    s.font = f(italic=True, size=8, color="808080")
    r += 1
    ws.cell(row=r, column=2, value=t["ocultas"]).font = f(italic=True, size=8, color=ROJO)
    o = ws.cell(row=r, column=3, value=f"=COUNTA({rng_ud})-SUBTOTAL(103,{rng_ud})")
    o.font = f(italic=True, size=8, color=ROJO)
    r += 3
    if en_blanco:   # datos y firma del contratista que oferta, a cumplimentar
        for etiqueta in (t["contratista"], t["nif"], t["fecha_firma"]):
            ws.cell(row=r, column=1, value=etiqueta).font = f(bold=True, color=C_GRIS)
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
            ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=4)
            for col in range(1, 5):
                ws.cell(row=r, column=col).border = B_PELO
            ws.cell(row=r, column=1).alignment = Alignment(vertical="center", indent=1)
            ws.row_dimensions[r].height = 60 if etiqueta == t["fecha_firma"] else 22
            r += 1
        return ws
    firmante = despacho.get("firmante", {})
    fecha = proyecto.get("fecha") or "[●FECHA]"
    lf = ws.cell(row=r, column=2, value=f"{t['firma_lugar']}, {fecha}")
    lf.font = f(color=color_texto(fecha))
    r += 1
    ws.cell(row=r, column=2, value=t["firma_cargo"]).font = f()
    r += 4
    ws.cell(row=r, column=2, value=firmante.get("nombre_completo", "[●FIRMANTE]")).font = f(bold=True)
    r += 1
    tit = firmante.get("titulacion" if idioma == "ca" else "titulacion_es", "")
    col_txt = f"{tit} — col. {firmante.get('numero_colegiado', '[●]')} {firmante.get('colegio', '')}".strip()
    ws.cell(row=r, column=2, value=col_txt).font = f()
    return ws


def hoja_fuentes(wb, datos, t, despacho, hoja_med, ref_cantidad, sin_precio, con_precios):
    ws = wb.create_sheet(t["h_fuentes"])
    proyecto = datos.get("proyecto", {})
    preparar_hoja(ws, [13, 6, 40, 11, 34, 30, 40, 11], t["tit_fuentes"], proyecto, t, despacho, horizontal=True)
    r = F_CAB
    for clave, lista in ((t["criterios"], datos.get("criterios_medicion", [])), (t["supuestos"], datos.get("supuestos", []))):
        if not lista:
            continue
        for col in range(1, 9):
            ws.cell(row=r, column=col).fill = relleno(C_SUB)
        ws.cell(row=r, column=1, value=clave).font = f(bold=True, color=C_CAP, size=10)
        ws.cell(row=r, column=1).alignment = Alignment(vertical="center", indent=1)
        ws.row_dimensions[r].height = 18
        r += 1
        for item in lista:
            c = ws.cell(row=r, column=1, value=f"• {item}")
            c.font = f(color=color_texto(item))
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
            c.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
            c.border = B_PELO
            ws.row_dimensions[r].height = alto_fila(item, 165) + 4
            r += 1
        r += 1
    cab = r
    for i, txt in enumerate([t["codigo"], t["ud"], t["resumen"], t["cantidad"], t["fuente"], t["criterio"], t["notas"], t["estado"]], start=1):
        c = ws.cell(row=cab, column=i, value=txt)
        c.font = f(bold=True, color=BLANCO)
        c.fill = relleno(C_CAB)
        c.border = B_ACENTO
        c.alignment = Alignment(wrap_text=True, vertical="center", indent=1 if i == 1 else 0)
    ws.row_dimensions[cab].height = 22
    ws.print_title_rows = f"{cab}:{cab}"
    ws.freeze_panes = ws.cell(row=cab + 1, column=1)
    r = cab + 1

    def rec(cap):
        nonlocal r
        for s in cap.get("subcapitulos", []):
            rec(s)
        for p in cap.get("partidas", []):
            notas = p.get("notas", "")
            pendiente = bool(RE_MARCADOR.search(" ".join(str(x) for x in (notas, p.get("fuente", ""), p["resumen"], p.get("descripcion", ""))))
                             or not p.get("fuente") or (con_precios and p["codigo"] in sin_precio))
            vals = [p["codigo"], p["ud"], p["resumen"], f"='{hoja_med}'!{ref_cantidad[p['codigo']]}",
                    p.get("fuente") or "[●FUENTE]", p.get("criterio", ""), notas,
                    t["pendiente"] if pendiente else t["ok"]]
            alto = 12
            for i, v in enumerate(vals, start=1):
                c = ws.cell(row=r, column=i, value=v)
                c.alignment = Alignment(wrap_text=True, vertical="top")
                c.font = f(color=VERDE if i == 4 else color_texto(str(v)))
                if i == 4:
                    c.number_format = FMT_NUM
                if i in (3, 5, 6, 7):
                    alto = max(alto, alto_fila(str(v), [0, 13, 6, 40, 11, 34, 30, 40][i - 1]))
            for i in range(1, 9):
                celda = ws.cell(row=r, column=i)
                celda.border = B_PELO
                if (r - cab) % 2 == 0:
                    celda.fill = relleno(C_CEBRA)
            ws.cell(row=r, column=1).font = f(bold=True)
            est = ws.cell(row=r, column=8)
            est.font = f(bold=True, size=8, color=C_PEND_T if pendiente else C_OK_T)
            est.fill = relleno(C_PEND_F if pendiente else C_OK_F)
            est.alignment = Alignment(horizontal="center", vertical="center")
            ws.row_dimensions[r].height = alto + 4
            r += 1

    for cap in datos["capitulos"]:
        rec(cap)


def hoja_justificacion(wb, datos, t, despacho) -> dict:
    """Hoja de precios descompuestos. Devuelve código partida → referencia de su precio total."""
    partidas = []

    def rec(cap):
        for s in cap.get("subcapitulos", []):
            rec(s)
        partidas.extend(p for p in cap.get("partidas", []) if (p.get("descompuesto") or {}).get("lineas"))

    for c in datos["capitulos"]:
        rec(c)
    if not partidas:
        return {}
    ws = wb.create_sheet(t["h_just"])
    nombre = t["h_just"]
    preparar_hoja(ws, [13, 6, 56, 11, 11, 13], t["tit_just"], datos.get("proyecto", {}), t, despacho)
    cabecera_columnas(ws, F_CAB, [t["codigo"], t["ud"], t["descripcion"], t["rend"], t["precio"], t["importe"]], 4)
    refs = {}
    r = F_DAT
    for p in partidas:
        for col in range(1, 7):
            ws.cell(row=r, column=col).fill = relleno(C_PART)
        ws.cell(row=r, column=1, value=p["codigo"]).font = f(bold=True)
        ws.cell(row=r, column=2, value=p["ud"]).font = f(bold=True)
        c = ws.cell(row=r, column=3, value=p["resumen"])
        c.font = f(bold=True, color=color_texto(p["resumen"]))
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = alto_fila(p["resumen"], 56)
        r += 1
        primera = r
        for d in p["descompuesto"]["lineas"]:
            ws.cell(row=r, column=1, value=d.get("codigo")).font = f()
            ws.cell(row=r, column=2, value="%" if es_linea_pct(d) else d.get("ud")).font = f()
            desc = d.get("descripcion", "")
            dc = ws.cell(row=r, column=3, value=desc)
            dc.font = f(color=color_texto(desc))
            dc.alignment = Alignment(wrap_text=True, vertical="top")
            if len(desc) > 60:
                ws.row_dimensions[r].height = alto_fila(desc, 56)
            if es_linea_pct(d):
                rc = ws.cell(row=r, column=4, value=d.get("porcentaje"))
                rc.number_format = FMT_PCT
                bc = ws.cell(row=r, column=5, value=f"=SUM(F{primera}:F{r - 1})" if r > primera else 0)
                bc.font = f()
                bc.comment = Comment(t["base_pct"], "ATRIO")
            else:
                rc = ws.cell(row=r, column=4, value=d.get("rendimiento"))
                rc.number_format = "#,##0.000"
                bc = ws.cell(row=r, column=5, value=d.get("precio"))
                bc.font = f(color=AZUL)
                if d.get("precio") is None:
                    bc.fill = relleno(C_AMAR)
            rc.font = f(color=AZUL)
            bc.number_format = FMT_EUR
            im = ws.cell(row=r, column=6, value=f"=ROUND(D{r}*E{r},2)")
            im.font = f()
            im.number_format = FMT_EUR
            for col in range(1, 7):
                celda = ws.cell(row=r, column=col)
                celda.border = B_PELO
                if (r - primera) % 2 == 0 and not (col == 5 and celda.fill.start_color.rgb == "00" + C_AMAR):
                    celda.fill = relleno(C_CEBRA)
            r += 1
        etiqueta = f"{t['precio_total']} {p['ud']}"
        ws.cell(row=r, column=3, value=etiqueta).font = f(bold=True)
        ws.cell(row=r, column=3).alignment = Alignment(horizontal="right")
        tot = ws.cell(row=r, column=6, value=f"=ROUND(SUM(F{primera}:F{r - 1}),2)")
        tot.font = f(bold=True)
        tot.number_format = FMT_EUR
        for col in range(3, 7):
            ws.cell(row=r, column=col).fill = relleno(C_TOT)
            ws.cell(row=r, column=col).border = B_TOT
        notas = [x for x in (p.get("fuente_precio") and f"{p['fuente_precio']}",
                             p.get("precio_base") is not None and f"{t['precio_base']}: {p['precio_base']:.2f} €") if x]
        if notas:
            tot.comment = Comment("\n".join(notas), "ATRIO")
        refs[p["codigo"]] = f"'{nombre}'!$F${r}"
        r += 2
    return refs


# ---------------------------------------------------------------------------
# Generación principal
# ---------------------------------------------------------------------------
def generar(datos: dict, salida: Path, estilo: str = "cype", idioma: str = "es", con_precios: bool | None = None,
            base: Path | None = None, exportar_bc3: bool = False, precios_en_blanco: bool | None = None) -> dict:
    avisos = []
    if base:
        from bc3 import Base, completar_desde_base
        avisos = completar_desde_base(datos, Base(base))
    validar(datos)
    if precios_en_blanco is None:
        precios_en_blanco = bool(datos.get("parametros", {}).get("precios_en_blanco", False)) and con_precios is not False
    en_blanco = precios_en_blanco
    if en_blanco:   # casillas de precio vacías para que el contratista oferte; importes y totales con fórmula
        datos = copy.deepcopy(datos)
        con_precios = True

        def vaciar(cap):
            for sub in cap.get("subcapitulos", []):
                vaciar(sub)
            for p in cap.get("partidas", []):
                for k in ("precio", "descompuesto", "fuente_precio", "precio_base"):
                    p.pop(k, None)
        for cap in datos["capitulos"]:
            vaciar(cap)
    if con_precios is None:
        con_precios = datos.get("parametros", {}).get("con_precios", True)
    t = TXT[idioma]
    despacho = cfg_despacho()
    proyecto = datos.get("proyecto", {})
    control = calcular(datos)
    wb = Workbook()
    hoja_datos(wb, datos, t, despacho, estilo, idioma, con_precios, en_blanco)
    ref_precio = hoja_justificacion(wb, datos, t, despacho) if con_precios else {}

    anchos_med = [12, 6, 48, 8, 9, 9, 9, 11, 11]
    if estilo == "cype" and con_precios:
        nombre_med = t["h_med_pres"]
        ws = wb.create_sheet(nombre_med)
        preparar_hoja(ws, anchos_med + [11, 14], t["tit_med_pres"], proyecto, t, despacho, horizontal=True)
        cabecera_columnas(ws, F_CAB, [t["codigo"], t["ud"], t["resumen"], t["uds"], t["largo"], t["ancho"], t["alto"],
                                  t["parcial"], t["cantidad"], t["precio"], t["importe"]], 4)
        esc = Escritor(ws, t, con_precios=True, ref_precio=ref_precio, en_blanco=en_blanco)
        for cap in datos["capitulos"]:
            esc.capitulo(cap)
        hoja_pres, ref_cap = nombre_med, esc.ref_cap
        # en CYPE el precio está en la fila de total de la partida, la única con Cantidad (col. I)
        rng = (f"'{nombre_med}'!$I${F_DAT}:$I${esc.fila}", f"'{nombre_med}'!$J${F_DAT}:$J${esc.fila}")
    else:
        nombre_med = t["h_med"]
        ws = wb.create_sheet(nombre_med)
        preparar_hoja(ws, anchos_med, t["tit_med"], proyecto, t, despacho, horizontal=False)
        cabecera_columnas(ws, F_CAB, [t["codigo"], t["ud"], t["resumen"], t["uds"], t["largo"], t["ancho"], t["alto"],
                                  t["parcial"], t["cantidad"]], 4)
        esc = Escritor(ws, t, con_precios=False)
        for cap in datos["capitulos"]:
            esc.capitulo(cap)
        hoja_pres, ref_cap, rng = None, None, None
        if con_precios:  # estilo itec
            hoja_pres = t["h_pres"]
            wp = wb.create_sheet(hoja_pres)
            preparar_hoja(wp, [6, 13, 6, 58, 11, 11, 14], t["tit_pres"], proyecto, t, despacho)
            cabecera_columnas(wp, F_CAB, [t["num"], t["codigo"], t["ud"], t["descripcion"], t["precio"], t["cantidad"], t["importe"]], 5)
            ep = EscritorPresupuestoITEC(wp, t, nombre_med, esc.ref_cantidad, ref_precio, en_blanco)
            for cap in datos["capitulos"]:
                ep.capitulo(cap)
            ref_cap = ep.ref_cap
            rng = (f"'{hoja_pres}'!$C${F_DAT}:$C${ep.fila}", f"'{hoja_pres}'!$E${F_DAT}:$E${ep.fila}")

    if con_precios:
        hoja_resumen(wb, datos, t, despacho, hoja_pres, ref_cap, rng, idioma, control, en_blanco)
    hoja_fuentes(wb, datos, t, despacho, nombre_med, esc.ref_cantidad, [] if en_blanco else control["sin_precio"], con_precios)

    if ref_precio:  # la justificación de precios, al final (tras el resumen y las fuentes)
        wj = wb[t["h_just"]]
        wb._sheets.remove(wj)
        wb._sheets.append(wj)
    wb.properties.creator = despacho.get("despacho", {}).get("razon_social", "ATRIO PROJECT, S.L.")
    wb.properties.title = proyecto.get("titulo", "")
    wb.active = 1
    salida.parent.mkdir(parents=True, exist_ok=True)
    if en_blanco:   # importes y totales en blanco (no «0,00 €») hasta que el contratista introduzca precios
        for hoja in wb.worksheets:
            for fila in hoja.iter_rows():
                for c in fila:
                    if c.number_format == FMT_EUR:
                        c.number_format = FMT_EUR + ';-' + FMT_EUR + ';""'
                    elif c.number_format == FMT_PCT and str(c.value).startswith("="):
                        c.number_format = FMT_PCT + ';-' + FMT_PCT + ';""'
    wb.save(salida)
    control["salida"] = str(salida)
    control["con_precios"] = con_precios
    control["precios_en_blanco"] = en_blanco
    control["avisos"] = avisos
    if exportar_bc3:
        from bc3 import exportar
        idx = {}

        def rec(cap):
            for s in cap.get("subcapitulos", []):
                rec(s)
            for p in cap.get("partidas", []):
                idx[p["codigo"]] = p
        for cap in datos["capitulos"]:
            rec(cap)
        control["bc3"] = str(exportar(datos, salida.with_suffix(".bc3"), lambda c: precio_unitario(idx[c])))
    return control


def informe_texto(c: dict) -> str:
    def eur(x):
        return f"{x:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
    lineas = [f"Generado: {c['salida']}", "", "Partidas:"]
    for p in c["partidas"]:
        pr = "SIN PRECIO" if p["precio"] is None else eur(p["precio"])
        cant = eur(p["cantidad"])[:-2]
        if c.get("precios_en_blanco"):
            lineas.append(f"  {p['codigo']:<14} {cant:>12} {p['ud']:<4}")
        else:
            lineas.append(f"  {p['codigo']:<14} {cant:>12} {p['ud']:<4} × {pr:>14} = {eur(p['importe']):>14}")
    if c.get("precios_en_blanco"):
        lineas += ["", "Precios en blanco: casillas de precio vacías a cumplimentar por el contratista."]
    elif c["con_precios"]:
        lineas += ["", "Capítulos:"]
        lineas += [f"  {k['codigo']:<6} {k['titulo'][:50]:<50} {eur(k['importe']):>16}" for k in c["capitulos"]]
        lineas += ["", f"  PEM            {eur(c['pem']):>16}", f"  GG             {eur(c['gg']):>16}",
                   f"  BI             {eur(c['bi']):>16}", f"  Base IVA       {eur(c['base_iva']):>16}",
                   f"  IVA            {eur(c['iva']):>16}", f"  TOTAL          {eur(c['total']):>16}"]
        if c["sin_precio"]:
            lineas += ["", f"AVISO: {len(c['sin_precio'])} partida(s) sin precio: {', '.join(c['sin_precio'])}"]
        if c.get("difiere_de_base"):
            lineas += [f"AVISO: precio del descompuesto distinto del precio de la base en: {', '.join(c['difiere_de_base'])} (revisar redondeos o modificaciones)"]
    for av in c.get("avisos", []):
        lineas.append(f"AVISO base: {av}")
    if c.get("bc3"):
        lineas.append(f"Exportado FIEBDC-3: {c['bc3']}")
    return "\n".join(lineas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mediciones y presupuesto de obra (JSON → .xlsx editable, formato CYPE / ITEC).")
    ap.add_argument("entrada", type=Path, help="JSON de mediciones (docs/FORMATO_MEDICIONES.md)")
    ap.add_argument("-o", "--salida", type=Path, help="Fichero .xlsx (por defecto, junto al JSON)")
    ap.add_argument("--estilo", choices=["cype", "itec"], help="Formato de listado (por defecto: parametros.estilo o cype)")
    ap.add_argument("--idioma", choices=["es", "ca"], help="Idioma (por defecto: parametros.idioma o es)")
    ap.add_argument("--sin-precios", action="store_true", help="Solo mediciones, sin precios ni resumen económico")
    ap.add_argument("--precios-en-blanco", action="store_true",
                    help="Con columnas de precio e importe, PEM, IVA y total, pero precios vacíos para que los rellene el contratista")
    ap.add_argument("--base", type=Path, help="Base de precios .bc3 (CYPE / BEDEC) para las partidas con ref_base")
    ap.add_argument("--bc3", action="store_true", help="Exportar también .bc3 (FIEBDC-3) para Arquímedes / TCQ")
    ap.add_argument("--json", action="store_true", help="Informe de control en JSON")
    a = ap.parse_args(argv)
    try:
        datos = json.loads(a.entrada.read_text(encoding="utf8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR leyendo {a.entrada}: {e}", file=sys.stderr)
        return 2
    par = datos.get("parametros", {})
    estilo = a.estilo or par.get("estilo", "cype")
    idioma = a.idioma or par.get("idioma", "ca" if estilo == "itec" else "es")
    salida = a.salida or a.entrada.with_suffix(".xlsx")
    try:
        ctrl = generar(datos, salida, estilo, idioma, False if a.sin_precios else None,
                       base=a.base or (RAIZ / par["base_bc3"] if par.get("base_bc3") else None), exportar_bc3=a.bc3,
                       precios_en_blanco=True if a.precios_en_blanco else None)
    except ErrorDatos as e:
        print(f"ERROR en los datos: {e}", file=sys.stderr)
        return 1
    print(json.dumps(ctrl, ensure_ascii=False, indent=2) if a.json else informe_texto(ctrl))
    return 0


if __name__ == "__main__":
    sys.exit(main())
