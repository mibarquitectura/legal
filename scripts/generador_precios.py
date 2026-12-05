#!/usr/bin/env python3
"""
generador_precios.py — Consulta del Generador de Precios de la Construcción de CYPE
(https://generadordeprecios.info) para redactar partidas idénticas a las de la base.

Uso:
    python3 scripts/generador_precios.py navegar  [URL]                 # árbol: capítulos → partidas
    python3 scripts/generador_precios.py buscar   "texto" --desde URL [--max-paginas 150]
    python3 scripts/generador_precios.py ficha    URL [--ci 0.03] [--json]
    python3 scripts/generador_precios.py opciones URL                   # variantes (cada una tiene su URL)
    python3 scripts/generador_precios.py completar mediciones.json [--ci 0.03]

- ficha: código, unidad, resumen, texto largo, precio, descompuesto (materiales, mano de obra,
  maquinaria y % de costes directos complementarios), criterio de medición en proyecto y
  opciones de la variante. Salida en el formato de partida de docs/FORMATO_MEDICIONES.md.
- completar: rellena en el JSON de mediciones las partidas que tengan "url_generador" y
  guarda una copia .bak del original. Lo que el JSON ya trae manda.
- --ci: añade una línea de costes indirectos (fracción) al descompuesto. El Generador publica
  costes directos; los costes indirectos no se añaden salvo que se pidan.

Los precios del Generador son de España, para las condiciones por defecto de la web (sin
ajuste de zona, que exige cuenta myCYPE): la fuente lo indica y se marca [VERIFICAR].

Peticiones: caché local en datos/generador_precios/cache/ (no versionada) y una pausa
mínima entre peticiones a la web.
"""
from __future__ import annotations

import argparse
import codecs
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "datos" / "generador_precios" / "cache"
BASE_URL = "https://generadordeprecios.info"
HOSTS = {"generadordeprecios.info", "www.generadordeprecios.info"}
PAUSA_S = 1.0
_ultima_peticion = 0.0

RE_CODIGO_URL = re.compile(r"/([0-9A-Z]{2,4}\d{3})_[^/]*\.html$")
RE_CODIGO = re.compile(r"^[0-9A-Z]{2,4}\d{3}$")
TIPOS_SECCION = {"materiales": "material", "mano de obra": "mano de obra", "maquinaria": "maquinaria",
                 "equipo y maquinaria": "maquinaria"}


# ---------------------------------------------------------------------------
# Descarga con caché
# ---------------------------------------------------------------------------
def _cp1252_fallback(e):
    return e.object[e.start:e.end].decode("cp1252", "replace"), e.end


codecs.register_error("cp1252fb", _cp1252_fallback)


def normalizar_url(url: str) -> str:
    if not url.startswith("http"):
        url = urllib.parse.urljoin(BASE_URL + "/", url.lstrip("/"))
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in HOSTS:
        raise ValueError(f"URL fuera del Generador de Precios (España): {url}")
    return url.split("#")[0]


def descargar(url: str, refrescar: bool = False) -> str:
    global _ultima_peticion
    url = normalizar_url(url)
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".html")
    if f.exists() and not refrescar:
        return f.read_bytes().decode("utf-8", "cp1252fb")
    espera = PAUSA_S - (time.time() - _ultima_peticion)
    if espera > 0:
        time.sleep(espera)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (consulta tecnica)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        bruto = r.read()
    _ultima_peticion = time.time()
    pagina = bruto.decode("utf-8", "cp1252fb")
    if "Verificación de seguridad</title>" in pagina:
        # calculaprecio.asp y otras URL dinámicas exigen captcha: no se cachea ni se interpreta.
        raise OSError(f"la web pide verificación de seguridad (captcha) para {url}; use la URL .html de la variante")
    f.write_bytes(bruto)
    return pagina


# ---------------------------------------------------------------------------
# Utilidades de texto
# ---------------------------------------------------------------------------
def texto(fragmento: str) -> str:
    t = re.sub(r"<br\s*/?>", " ", fragmento, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def num(s: str) -> float | None:
    s = (s or "").strip().replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def lineas_texto(pagina: str) -> list[str]:
    s = re.sub(r"<script.*?</script>|<style.*?</style>", "", pagina, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", s)).replace("\xa0", " ")
    return [re.sub(r"\s+", " ", l).strip() for l in t.split("\n") if l.strip()]


# ---------------------------------------------------------------------------
# Ficha de partida
# ---------------------------------------------------------------------------
class ErrorFicha(ValueError):
    pass


def _descompuesto(pagina: str) -> list[dict]:
    i = pagina.find('id="decomposedPrice"')
    if i < 0:
        return []
    j = pagina.find('id="termsConditions"', i)
    bloque = pagina[i:j if j > 0 else None]
    lineas, tipo = [], ""
    for fila in re.findall(r"<tr[^>]*>(.*?)</tr>", bloque, flags=re.S | re.I):
        celdas = [texto(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, flags=re.S | re.I)]
        no_vacias = [c for c in celdas if c]
        if len(no_vacias) == 2 and no_vacias[0].isdigit():            # «1 Materiales»
            tipo = TIPOS_SECCION.get(no_vacias[1].lower(), no_vacias[1].lower())
            continue
        if len(celdas) != 6:
            continue
        cod, ud, desc, rend, precio, imp = celdas
        if num(rend) is None or num(imp) is None or not desc:
            continue
        if ud == "%" or cod == "%":
            lineas.append({"codigo": cod or "%", "tipo": "%", "descripcion": desc,
                           "porcentaje": round(num(rend) / 100, 6), "_importe_web": num(imp)})
        else:
            lineas.append({"codigo": cod, "ud": ud, "tipo": tipo, "descripcion": desc,
                           "rendimiento": num(rend), "precio": num(precio), "_importe_web": num(imp)})
    return lineas


def _seccion_pliego(pagina: str, titulo: str) -> str:
    m = re.search(r"<b>\s*" + re.escape(titulo) + r"\s*</b>.*?</p>\s*<p[^>]*>(.*?)</p>", pagina, flags=re.S | re.I)
    return texto(m.group(1)) if m else ""


def opciones(pagina: str) -> list[dict]:
    """Grupos de opciones de la variante: cada opción no seleccionada lleva su URL."""
    res = []
    for leyenda, cuerpo in re.findall(r"<legend[^>]*>(.*?)</legend>(.*?)</fieldset>", pagina, flags=re.S | re.I):
        grupo = texto(leyenda)
        for bloque in re.findall(r'<div class="form-check[^"]*"[^>]*>(.*?)</label>', cuerpo, flags=re.S | re.I):
            etiqueta = texto(bloque)
            url = re.search(r"selector_abre_url\('([^']+)'\)", bloque)
            res.append({"grupo": grupo, "opcion": etiqueta, "seleccionada": " checked" in bloque.split(">")[0] or "checked " in bloque.split(">")[0],
                        "url": url.group(1) if url else None})
    return res


def ficha(url: str, ci: float | None = None, refrescar: bool = False, codigo_esperado: str | None = None) -> dict:
    url = normalizar_url(url)
    pagina = descargar(url, refrescar)
    m = RE_CODIGO_URL.search(url)
    lineas = lineas_texto(pagina)
    if m:
        codigo = m.group(1)
    elif codigo_esperado or re.search(r"(_\d+){2,}\.html$", url):
        # Variantes (…_0_1_0_0.html) y variante por defecto (URL del grupo, con el código indicado):
        # el código no figura en la URL, sí en la cabecera de la ficha.
        cand = [l for i, l in enumerate(lineas) if RE_CODIGO.match(l) and "Precio" in lineas[i + 1:i + 12]
                and (not codigo_esperado or l == codigo_esperado.split("-")[0])]
        if not cand:
            raise ErrorFicha(f"la URL no es la de una partida (código XXX000 en el nombre ni en la ficha): {url}")
        codigo = cand[0]
    else:
        raise ErrorFicha(f"la URL no es la de una partida (código XXX000 en el nombre): {url}")
    try:
        # bloque de cabecera de la ficha: «CÓDIGO / resumen / descripción / Precio / 70,62€ / m²»
        i_cod = next(i for i, l in enumerate(lineas)
                     if l == codigo and "Precio" in lineas[i + 1:i + 12])
        i_precio = lineas.index("Precio", i_cod)
    except (StopIteration, ValueError) as e:
        raise ErrorFicha(f"estructura de página no reconocida en {url}") from e
    cuerpo = lineas[i_cod + 1:i_precio]
    if len(cuerpo) < 2:
        raise ErrorFicha(f"no se encuentran resumen y descripción en {url}")
    resumen, descripcion = cuerpo[0], " ".join(cuerpo[1:])
    mp = re.search(r"<h4[^>]*>\s*([\d.,]+)\s*€\s*</h4>\s*<span[^>]*>\s*([^<]+?)\s*</span>", pagina)
    if not mp:
        raise ErrorFicha(f"no se encuentra el precio en {url}")
    precio_web, ud = num(mp.group(1)), mp.group(2).strip()
    desc = _descompuesto(pagina)
    if ci:
        desc.append({"codigo": "%CI", "tipo": "%", "descripcion": "Costes indirectos", "porcentaje": ci})
    rama = "rehabilitación" if "/rehabilitacion/" in url else "espacios urbanos" if "/espacios_urbanos/" in url else "obra nueva"
    hoy = dt.date.today().isoformat()
    partida = {
        "codigo": codigo,
        "ud": ud,
        "resumen": resumen.rstrip(".") + ".",
        "descripcion": descripcion,
        "criterio": _seccion_pliego(pagina, "CRITERIO DE MEDICIÓN EN PROYECTO"),
        "descompuesto": {"lineas": [{k: v for k, v in l.items() if not k.startswith("_")} for l in desc]} if desc else None,
        "precio_base": precio_web,
        "fuente_precio": (f"Generador de Precios de la Construcción, CYPE Ingenieros, España ({rama}), "
                          f"partida {codigo}, consultado el {hoy}: precio de costes directos en las condiciones "
                          f"por defecto de la web, sin ajuste de zona [VERIFICAR]{' + costes indirectos ' + format(ci, '.0%') if ci else ''}. {url}"),
        "url_generador": url,
    }
    if not desc:
        partida["precio"] = precio_web
        partida.pop("descompuesto")
    partida["_control"] = _control(desc, precio_web, ci)
    partida["_opciones"] = opciones(pagina)
    return partida


def _control(desc: list[dict], precio_web: float, ci: float | None) -> dict:
    """Reproduce el precio con el redondeo del generador de Excel y lo coteja con la web."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from generar_mediciones import precio_unitario  # noqa: E402
    if not desc:
        return {"precio_web": precio_web, "precio_calculado": precio_web, "coincide": True}
    sin_ci = [l for l in desc if l.get("codigo") != "%CI"] if ci else desc
    calc = precio_unitario({"descompuesto": {"lineas": sin_ci}})
    return {"precio_web": precio_web, "precio_calculado": calc,
            "coincide": calc is not None and abs(calc - precio_web) < 0.006,
            "precio_con_ci": precio_unitario({"descompuesto": {"lineas": desc}}) if ci else None}


# ---------------------------------------------------------------------------
# Navegación y búsqueda
# ---------------------------------------------------------------------------
def hijos(url: str | None = None) -> list[dict]:
    """Enlaces del árbol que cuelgan de la página dada (o capítulos raíz)."""
    url = normalizar_url(url or BASE_URL + "/obra_nueva")
    pagina = descargar(url)
    base = re.sub(r"\.html$", "", url.rstrip("/"))
    vistos, res = set(), []
    for m in re.finditer(r'<a href="(https://(?:www\.)?generadordeprecios\.info/[^"]+\.html)"[^>]*>(.*?)</a>', pagina, flags=re.S):
        href, interior = m.group(1), m.group(2)
        if href in vistos or not href.startswith(base + "/"):
            continue
        resto = href[len(base) + 1:]
        if "/" in resto:      # solo el nivel inmediato
            continue
        vistos.add(href)
        icono = re.search(r'nav-link-icon">\s*([^<]*?)\s*</span>', interior)
        cod = RE_CODIGO_URL.search(href)
        res.append({"tipo": "partida" if cod else "grupo", "codigo": cod.group(1) if cod else "",
                    "ud": icono.group(1) if icono and cod else "", "titulo": texto(interior.split("</span>")[-1]) or resto,
                    "url": href})
    return res


def buscar(consulta: str, desde: str, max_paginas: int = 150) -> list[dict]:
    terminos = [_norm(t) for t in consulta.split() if t.strip()]
    pendientes, visitadas, encontradas = [normalizar_url(desde)], set(), {}
    while pendientes and len(visitadas) < max_paginas:
        u = pendientes.pop(0)
        if u in visitadas:
            continue
        visitadas.add(u)
        try:
            for h in hijos(u):
                if h["tipo"] == "partida":
                    if all(t in _norm(h["codigo"] + " " + h["titulo"]) for t in terminos):
                        encontradas[h["url"]] = h
                else:
                    pendientes.append(h["url"])
        except Exception as e:  # noqa: BLE001 — se informa y se sigue
            print(f"AVISO: {u}: {e}", file=sys.stderr)
    if pendientes:
        print(f"AVISO: búsqueda cortada a {max_paginas} páginas; acote --desde o suba --max-paginas", file=sys.stderr)
    return list(encontradas.values())


# ---------------------------------------------------------------------------
# Completar el JSON de mediciones
# ---------------------------------------------------------------------------
def completar(ruta: Path, ci: float | None = None) -> list[str]:
    datos = json.loads(ruta.read_text(encoding="utf8"))
    avisos = []

    def rec(cap):
        for s in cap.get("subcapitulos", []):
            rec(s)
        for p in cap.get("partidas", []):
            if not p.get("url_generador"):
                continue
            try:
                f = ficha(p["url_generador"], ci, codigo_esperado=p.get("codigo"))
            except Exception as e:  # noqa: BLE001
                avisos.append(f"{p.get('codigo')}: {e}")
                p["notas"] = (p.get("notas", "") + f" [VERIFICAR] no se pudo leer {p['url_generador']}").strip()
                continue
            if not f["_control"]["coincide"]:
                avisos.append(f"{f['codigo']}: el descompuesto no reproduce el precio de la web "
                              f"({f['_control']['precio_calculado']} frente a {f['_control']['precio_web']})")
            p.setdefault("codigo", f["codigo"])
            for k in ("ud", "resumen", "descripcion", "criterio", "fuente_precio"):
                if not p.get(k):
                    p[k] = f[k]
            if p.get("precio") is None and not p.get("descompuesto"):
                if f.get("descompuesto"):
                    p["descompuesto"] = f["descompuesto"]
                    p["precio_base"] = f["precio_base"]
                else:
                    p["precio"] = f.get("precio")

    for c in datos.get("capitulos", []):
        rec(c)
    shutil.copy2(ruta, ruta.with_suffix(ruta.suffix + ".bak"))
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return avisos


# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Consulta del Generador de Precios de CYPE (España).")
    sp = ap.add_subparsers(dest="cmd", required=True)
    n = sp.add_parser("navegar"); n.add_argument("url", nargs="?")
    b = sp.add_parser("buscar"); b.add_argument("consulta"); b.add_argument("--desde", required=True)
    b.add_argument("--max-paginas", type=int, default=150)
    f = sp.add_parser("ficha"); f.add_argument("url"); f.add_argument("--ci", type=float)
    f.add_argument("--json", action="store_true"); f.add_argument("--refrescar", action="store_true")
    f.add_argument("--codigo", help="código esperado cuando la URL es la del grupo (variante por defecto)")
    o = sp.add_parser("opciones"); o.add_argument("url")
    c = sp.add_parser("completar"); c.add_argument("mediciones", type=Path); c.add_argument("--ci", type=float)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "navegar":
            for h in hijos(a.url):
                print(f"{h['codigo']:<8} {h['ud']:<4} {h['titulo'][:90]:<90} {h['url']}" if h["tipo"] == "partida"
                      else f"[+] {h['titulo'][:100]:<100} {h['url']}")
        elif a.cmd == "buscar":
            res = buscar(a.consulta, a.desde, a.max_paginas)
            for h in res:
                print(f"{h['codigo']:<8} {h['ud']:<4} {h['titulo'][:90]:<90} {h['url']}")
            if not res:
                print("Sin resultados.")
        elif a.cmd == "ficha":
            p = ficha(a.url, a.ci, a.refrescar, a.codigo)
            if a.json:
                print(json.dumps(p, ensure_ascii=False, indent=2))
            else:
                print(f"{p['codigo']}  {p['ud']}  {p['resumen']}\n\n{p['descripcion']}\n")
                for l in (p.get("descompuesto") or {}).get("lineas", []):
                    if l["tipo"] == "%":
                        print(f"  {l['codigo']:<14} {'%':<4} {l['descripcion'][:60]:<60} {l['porcentaje']:.2%}")
                    else:
                        print(f"  {l['codigo']:<14} {l['ud']:<4} {l['descripcion'][:60]:<60} {l['rendimiento']:>8.3f} × {l['precio']:>8.2f}")
                ctl = p["_control"]
                print(f"\nPrecio web: {ctl['precio_web']:.2f} €/{p['ud']} · calculado: {ctl['precio_calculado']} · "
                      f"{'COINCIDE' if ctl['coincide'] else 'NO COINCIDE'}"
                      + (f" · con CI: {ctl['precio_con_ci']:.2f}" if ctl.get("precio_con_ci") else ""))
                print(f"Criterio de medición: {p['criterio']}")
        elif a.cmd == "opciones":
            grupo = None
            for o in opciones(descargar(a.url)):
                if o["grupo"] != grupo:
                    grupo = o["grupo"]
                    print(f"\n{grupo}")
                print(f"  {'(•)' if o['seleccionada'] else '( )'} {o['opcion'][:70]:<70} {o['url'] or ''}")
        elif a.cmd == "completar":
            for av in completar(a.mediciones, a.ci):
                print("AVISO:", av, file=sys.stderr)
            print(f"Completado: {a.mediciones} (copia en {a.mediciones}.bak)")
    except (ValueError, OSError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
