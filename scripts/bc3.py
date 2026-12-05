#!/usr/bin/env python3
"""
bc3.py — Lectura y escritura de ficheros FIEBDC-3 (.bc3), formato de intercambio de bases de
precios y presupuestos que exportan e importan CYPE (Generador de Precios, Arquímedes) y
ITEC (BEDEC, TCQ).

Uso:
    python3 scripts/bc3.py info   <base.bc3>
    python3 scripts/bc3.py buscar <base.bc3> "tabique placa yeso" [--max 20] [--json]
    python3 scripts/bc3.py partida <base.bc3> <CODIGO> [--json]
    python3 scripts/bc3.py exportar <mediciones.json> -o <salida.bc3>

Registros leídos: ~V (cabecera, juego de caracteres), ~C (concepto: código, unidad, resumen,
precio, fecha, tipo), ~T (texto largo), ~D (descomposición: hijo\\factor\\rendimiento).
Registros escritos en la exportación: ~V, ~K, ~C, ~T, ~D y ~M (líneas de medición).

Limitación declarada: la exportación sigue la estructura FIEBDC-3; antes de usarla en un
expediente real, validar con una importación de prueba en Arquímedes o TCQ [VERIFICAR].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

CODIFICACIONES = {"ANSI": "cp1252", "850": "cp850", "437": "cp437", "UTF-8": "utf-8", "UTF8": "utf-8"}
BS = "\\"
TIPOS = {"0": "sin clasificar", "1": "mano de obra", "2": "maquinaria", "3": "material",
         "4": "residuo", "5": "residuo"}


def _leer_texto(ruta: Path) -> str:
    bruto = ruta.read_bytes()
    cab = bruto[:400].decode("latin-1", errors="replace")
    m = re.search(r"~V\|[^~]*", cab)
    cod = "cp1252"
    if m:
        campos = m.group(0).split("|")
        if len(campos) > 5 and campos[5].strip().upper() in CODIFICACIONES:
            cod = CODIFICACIONES[campos[5].strip().upper()]
    return bruto.decode(cod, errors="replace")


def _limpiar_codigo(c: str) -> str:
    return c.strip().split("\\")[0]


def _num(s: str) -> float | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


class Base:
    """Base de precios o presupuesto FIEBDC-3 en memoria."""

    def __init__(self, ruta: Path):
        self.ruta = Path(ruta)
        self.cabecera: dict = {}
        self.conceptos: dict[str, dict] = {}
        self.textos: dict[str, str] = {}
        self.descomp: dict[str, list[dict]] = {}
        self._parse(_leer_texto(self.ruta))

    def _parse(self, texto: str) -> None:
        for reg in texto.split("~")[1:]:
            reg = reg.rstrip("\r\n")
            if not reg:
                continue
            campos = reg.split("|")
            tipo = campos[0].strip().upper()
            if tipo == "V":
                self.cabecera = {"propiedad": campos[1] if len(campos) > 1 else "",
                                 "version": campos[2] if len(campos) > 2 else "",
                                 "programa": campos[3] if len(campos) > 3 else "",
                                 "nombre": campos[4] if len(campos) > 4 else ""}
            elif tipo == "C" and len(campos) > 1:
                cod = _limpiar_codigo(campos[1])
                precios = (campos[4] if len(campos) > 4 else "").split("\\")
                self.conceptos[cod] = {
                    "codigo": cod,
                    "ud": campos[2].strip() if len(campos) > 2 else "",
                    "resumen": campos[3].strip() if len(campos) > 3 else "",
                    "precio": _num(precios[0]) if precios else None,
                    "fecha": campos[5].strip() if len(campos) > 5 else "",
                    "tipo": campos[6].strip() if len(campos) > 6 else "",
                    "capitulo": campos[1].strip().endswith("#"),
                }
            elif tipo == "T" and len(campos) > 2:
                self.textos[_limpiar_codigo(campos[1])] = campos[2].strip()
            elif tipo == "D" and len(campos) > 2:
                padre = _limpiar_codigo(campos[1].replace("#", ""))
                sub = campos[2].split("\\")
                hijos = []
                for i in range(0, len(sub) - 2, 3):
                    h = sub[i].strip()
                    if not h:
                        continue
                    hijos.append({"codigo": h, "factor": _num(sub[i + 1]) or 1.0,
                                  "rendimiento": _num(sub[i + 2]) or 0.0})
                self.descomp[padre] = hijos

    # --------------------------------------------------------------
    def es_partida(self, cod: str) -> bool:
        c = self.conceptos.get(cod)
        return bool(c and not c["capitulo"] and cod in self.descomp and not cod.startswith("%"))

    def partida(self, cod: str) -> dict | None:
        """Partida en el formato del JSON de mediciones (docs/FORMATO_MEDICIONES.md)."""
        c = self.conceptos.get(cod)
        if not c:
            return None
        lineas = []
        for h in self.descomp.get(cod, []):
            hc = self.conceptos.get(h["codigo"], {})
            ud = hc.get("ud", "")
            es_pct = h["codigo"].startswith("%") or ud.strip() == "%"
            linea = {"codigo": h["codigo"], "ud": ud, "descripcion": hc.get("resumen", ""),
                     "tipo": "%" if es_pct else TIPOS.get(str(hc.get("tipo", "")), "")}
            if es_pct:
                # FIEBDC-3: el rendimiento de un concepto porcentual expresa el porcentaje (p. ej. 2 = 2 %)
                linea["porcentaje"] = round(h["rendimiento"] * h["factor"] / 100, 6)
            else:
                linea["rendimiento"] = round(h["rendimiento"] * h["factor"], 6)
                linea["precio"] = hc.get("precio")
            lineas.append(linea)
        nombre = self.cabecera.get("nombre") or self.ruta.name
        return {
            "codigo": cod, "ud": c["ud"], "resumen": c["resumen"],
            "descripcion": self.textos.get(cod, ""), "precio": c["precio"],
            "fuente_precio": f"{nombre} ({self.ruta.name}), concepto {cod}, fecha {c['fecha'] or 's/f'}",
            "descompuesto": {"lineas": lineas} if lineas else None,
        }

    def buscar(self, consulta: str, maximo: int = 20) -> list[dict]:
        terminos = [_norm(t) for t in consulta.split() if t.strip()]
        res = []
        for cod, c in self.conceptos.items():
            if not self.es_partida(cod):
                continue
            pajar = _norm(" ".join([cod, c["resumen"], self.textos.get(cod, "")]))
            if all(t in pajar for t in terminos):
                puntos = sum(_norm(c["resumen"]).count(t) * 3 + pajar.count(t) for t in terminos)
                res.append((puntos, {"codigo": cod, "ud": c["ud"], "resumen": c["resumen"], "precio": c["precio"]}))
        res.sort(key=lambda x: (-x[0], x[1]["codigo"]))
        return [r for _, r in res[:maximo]]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


# ---------------------------------------------------------------------------
# Completar el JSON de mediciones con partidas de una base
# ---------------------------------------------------------------------------
def completar_desde_base(datos: dict, base: Base) -> list[str]:
    """Rellena las partidas con 'ref_base' a partir de la base. Lo que el JSON ya trae manda.
    Devuelve avisos (referencias no encontradas)."""
    avisos = []

    def rec(cap):
        for s in cap.get("subcapitulos", []):
            rec(s)
        for p in cap.get("partidas", []):
            ref = p.get("ref_base")
            if not ref:
                continue
            b = base.partida(ref)
            if not b:
                avisos.append(f"{p.get('codigo', ref)}: concepto {ref} no encontrado en {base.ruta.name}")
                p.setdefault("notas", "")
                p["notas"] = (p["notas"] + f" [VERIFICAR] ref_base {ref} no encontrada en la base.").strip()
                continue
            p.setdefault("codigo", ref)
            for k in ("ud", "resumen", "descripcion", "fuente_precio"):
                if not p.get(k) and b.get(k):
                    p[k] = b[k]
            if p.get("precio") is None and not p.get("descompuesto"):
                if b.get("descompuesto"):
                    p["descompuesto"] = b["descompuesto"]
                    p["precio_base"] = b["precio"]
                else:
                    p["precio"] = b["precio"]

    for c in datos.get("capitulos", []):
        rec(c)
    return avisos


# ---------------------------------------------------------------------------
# Exportación FIEBDC-3 desde el JSON de mediciones
# ---------------------------------------------------------------------------
def _txt(s) -> str:
    return str(s or "").replace("|", "/").replace("~", "-").replace("\\", "/").replace("\r", "").replace("\n", " ")


def _f(x, dec=3) -> str:
    return "" if x is None else f"{x:.{dec}f}".rstrip("0").rstrip(".") if dec else str(x)


def exportar(datos: dict, salida: Path, precio_partida=None) -> Path:
    """Escribe un .bc3 con capítulos, partidas, textos, descompuestos y líneas de medición.
    precio_partida: función opcional codigo → precio unitario (p. ej. calculado del descompuesto)."""
    proyecto = datos.get("proyecto", {})
    regs = []
    regs.append("~V|ATRIO PROJECT, S.L.|FIEBDC-3/2020|generar_mediciones.py|"
                f"{_txt(proyecto.get('titulo'))}|ANSI||2|||")
    regs.append("~K|\\2\\2\\3\\2\\2\\2\\2\\EUR\\|0|")
    raiz = (_txt(proyecto.get("ref_atrio")) or "OBRA").replace(" ", "_") + "##"
    hijos_raiz = []
    emitidos = set()

    def precio_de(p):
        if precio_partida:
            return precio_partida(p["codigo"])
        return p.get("precio")

    def rec(cap, padre_cod):
        cod = _txt(cap["codigo"]) + "#"
        regs.append(f"~C|{cod}||{_txt(cap['titulo'])}|||0|")
        hijos = []
        for s in cap.get("subcapitulos", []):
            hijos.append(rec(s, cod))
        for p in cap.get("partidas", []):
            pc = _txt(p["codigo"])
            hijos.append(pc)
            if pc not in emitidos:
                emitidos.add(pc)
                pr = precio_de(p)
                regs.append(f"~C|{pc}|{_txt(p['ud'])}|{_txt(p['resumen'])}|{_f(pr, 2)}||0|")
                if p.get("descripcion"):
                    regs.append(f"~T|{pc}|{_txt(p['descripcion'])}|")
                desc = (p.get("descompuesto") or {}).get("lineas") or []
                if desc:
                    partes = []
                    for d in desc:
                        dc = _txt(d.get("codigo") or "")
                        if not dc:
                            continue
                        if d.get("tipo") == "%" or "porcentaje" in d:
                            dc = dc if dc.startswith("%") else "%" + dc
                            if dc not in emitidos:
                                emitidos.add(dc)
                                regs.append(f"~C|{dc}|%|{_txt(d.get('descripcion'))}|||0|")
                            partes.append(f"{dc}\\1\\{_f((d.get('porcentaje') or 0) * 100, 4)}")
                        else:
                            if dc not in emitidos:
                                emitidos.add(dc)
                                tipo = {"mano de obra": "1", "maquinaria": "2", "material": "3"}.get(d.get("tipo", ""), "0")
                                regs.append(f"~C|{dc}|{_txt(d.get('ud'))}|{_txt(d.get('descripcion'))}|{_f(d.get('precio'), 4)}||{tipo}|")
                            partes.append(f"{dc}\\1\\{_f(d.get('rendimiento'), 6)}")
                    regs.append("~D|" + pc + "|" + BS.join(partes) + BS + "|")
            lineas = []
            total = 0.0
            for l in p.get("lineas", []):
                vals = [l.get(k) for k in ("uds", "largo", "ancho", "alto")]
                if l.get("expresion"):
                    from generar_mediciones import evaluar_expresion  # import diferido
                    parcial = evaluar_expresion(str(l["expresion"]))
                    vals = [parcial, None, None, None]
                else:
                    nn = [v for v in vals if v is not None]
                    parcial = 1.0
                    for v in nn:
                        parcial *= v
                    parcial = parcial if nn else 0.0
                total += parcial
                lineas.append("\\" + _txt(l.get("comentario")) + "\\" + "\\".join(_f(v, 3) for v in vals))
            regs.append("~M|" + cod + BS + pc + "||" + _f(round(total, 2), 2) + "|" + BS.join(lineas) + BS + "|")
        regs.append("~D|" + cod + "|" + "".join(h + BS + "1" + BS + "1" + BS for h in hijos) + "|")
        return cod

    for c in datos["capitulos"]:
        hijos_raiz.append(rec(c, raiz))
    regs.insert(2, f"~C|{raiz}||{_txt(proyecto.get('titulo')) or 'Presupuesto'}|||0|")
    regs.insert(3, "~D|" + raiz + "|" + "".join(h + BS + "1" + BS + "1" + BS for h in hijos_raiz) + "|")
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_bytes(("\r\n".join(regs) + "\r\n").encode("cp1252", errors="replace"))
    return salida


# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Lectura / exportación FIEBDC-3 (.bc3) para CYPE y TCQ-ITEC.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("info"); a.add_argument("base", type=Path)
    b = sp.add_parser("buscar"); b.add_argument("base", type=Path); b.add_argument("consulta")
    b.add_argument("--max", type=int, default=20); b.add_argument("--json", action="store_true")
    c = sp.add_parser("partida"); c.add_argument("base", type=Path); c.add_argument("codigo")
    c.add_argument("--json", action="store_true")
    e = sp.add_parser("exportar"); e.add_argument("mediciones", type=Path); e.add_argument("-o", "--salida", type=Path)
    e.add_argument("--base", type=Path, help="Base .bc3 para completar partidas con ref_base")
    a = ap.parse_args(argv)

    if a.cmd == "exportar":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from generar_mediciones import precio_unitario  # noqa: E402
        datos = json.loads(a.mediciones.read_text(encoding="utf8"))
        if a.base:
            for av in completar_desde_base(datos, Base(a.base)):
                print("AVISO:", av, file=sys.stderr)
        idx = {}

        def rec(cap):
            for s in cap.get("subcapitulos", []):
                rec(s)
            for p in cap.get("partidas", []):
                idx[p["codigo"]] = p
        for cap in datos["capitulos"]:
            rec(cap)
        ruta = exportar(datos, a.salida or a.mediciones.with_suffix(".bc3"), lambda cod: precio_unitario(idx[cod]))
        print(f"Exportado: {ruta}")
        return 0

    base = Base(a.base)
    if a.cmd == "info":
        n_part = sum(1 for k in base.conceptos if base.es_partida(k))
        print(json.dumps({"fichero": str(a.base), **base.cabecera, "conceptos": len(base.conceptos),
                          "partidas_descompuestas": n_part, "textos": len(base.textos)}, ensure_ascii=False, indent=2))
    elif a.cmd == "buscar":
        res = base.buscar(a.consulta, a.max)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            for r in res:
                pr = "" if r["precio"] is None else f"{r['precio']:.2f} €"
                print(f"{r['codigo']:<14} {r['ud']:<5} {pr:>12}  {r['resumen']}")
            if not res:
                print("Sin resultados.")
    elif a.cmd == "partida":
        p = base.partida(a.codigo)
        if not p:
            print(f"No existe el concepto {a.codigo}", file=sys.stderr)
            return 1
        print(json.dumps(p, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
