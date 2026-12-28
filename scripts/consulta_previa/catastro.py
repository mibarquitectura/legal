#!/usr/bin/env python3
"""Referencia catastral (20 caracteres) de un inmueble de Barcelona a partir de su dirección.

Usa el servicio público de callejero de la Sede Electrónica del Catastro (sin certificado).

Uso:
  python3 scripts/consulta_previa/catastro.py --via "PROVENÇA" --numero 281 [--planta 3] [--puerta 3]
  python3 scripts/consulta_previa/catastro.py --buscar-via "PROVEN"
  python3 scripts/consulta_previa/catastro.py --tipo-via-municipal Passeig --via Picasso --numero 24 --planta PR --puerta 2
  python3 scripts/consulta_previa/catastro.py --parcela 1722718DF3812B

Salida: JSON con los inmuebles del número (referencia, escalera, planta, puerta, uso, superficie).
Con --planta/--puerta se marcan además los que coinciden ("coincide": true); la elección final
la hace quien opera, nunca el script: si no hay coincidencia única, hay que preguntar.
"""
import argparse
import http.client
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://ovc.catastro.meh.es/OVCServWeb/OVCWcfCallejero/COVCCallejero.svc/json/"
# El servicio rechaza (HTTP 400) las peticiones sin agente de usuario de navegador.
AGENTE = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def llamar(metodo, **params):
    url = BASE + metodo + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    for intento in range(6):                       # el servicio corta conexiones de forma esporádica
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8-sig"))
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError):
            if intento == 5:
                raise
            time.sleep(3 * (intento + 1))


def errores(res):
    return [f"{e.get('cod')}: {e.get('des')}" for e in res.get("lerr", [])]


def norm_planta(v):
    """'3', '03', 'Pis 3' -> '03'; 'bajos'/'baixos' -> 'BJ'; 'entresuelo' -> 'EN'; 'principal' -> 'PR'; 'ático' -> 'AT'."""
    if v is None:
        return None
    t = str(v).strip().upper()
    for clave, cod in (("BAJ", "BJ"), ("BAIX", "BJ"), ("ENTRES", "EN"), ("PRINC", "PR"), ("SOBRE", "SA"),
                       ("ATIC", "AT"), ("ÁTIC", "AT"), ("ÀTIC", "AT"), ("ALTILL", "AL"), ("ALTELL", "AL")):
        if t.startswith(clave):
            return cod
    num = "".join(ch for ch in t if ch.isdigit())
    if num and ("SOT" in t or "-" in t):
        return "-" + num.lstrip("0")
    return num.zfill(2) if num else t


def norm_puerta(v):
    if v is None:
        return None
    t = str(v).strip().upper()
    return t.zfill(2) if t.isdigit() else t


def inmueble(rc, loint, debi, direccion):
    return {
        "referencia": rc["pc1"] + rc["pc2"] + rc["car"] + rc["cc1"] + rc["cc2"],
        "bloque": loint.get("bq", ""), "escalera": loint.get("es", ""),
        "planta": loint.get("pt", ""), "puerta": loint.get("pu", ""),
        "uso": debi.get("luso", ""), "superficie_m2": debi.get("sfc", ""), "anyo": debi.get("ant", ""),
        "direccion": direccion,
    }


def consultar(via, numero, sigla="CL"):
    res = llamar("Consulta_DNPLOC", Provincia="BARCELONA", Municipio="BARCELONA", Sigla=sigla, Calle=via, Numero=str(numero))
    r = res["consulta_dnplocResult"]
    if errores(r):
        return {"errores": errores(r), "inmuebles": [], "numeros_proximos": [
            n.get("num", {}).get("pnp") for n in r.get("numerero", {}).get("nump", [])]}
    salida = []
    for it in r.get("lrcdnp", {}).get("rcdnp", []):          # varios inmuebles en el número
        lourb = it["dt"]["locs"]["lous"]["lourb"]
        d = lourb["dir"]
        salida.append(inmueble(it["rc"], lourb.get("loint", {}), it.get("debi", {}),
                               f"{d.get('tv')} {d.get('nv')} {d.get('pnp')}{d.get('plp', '').strip()}"))
    if "bico" in r:                                           # un único inmueble (sin división horizontal)
        bi = r["bico"]["bi"]
        lourb = bi["dt"]["locs"]["lous"]["lourb"]
        salida.append(inmueble(bi["idbi"]["rc"], lourb.get("loint", {}), bi.get("debi", {}), bi.get("ldt", "")))
    return {"errores": [], "inmuebles": salida}


def parcela_municipal(tipo_via, via, numero):
    """Referencia de parcela (14 caracteres) según el callejero municipal geoBCN. tipo_via en catalán: Carrer, Passeig…"""
    geo = "https://geoportal.barcelona.cat/geoBCN/serveis/territori/"

    def g(recurso, **p):
        req = urllib.request.Request(geo + recurso + "?" + urllib.parse.urlencode(p), headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8")).get("resultats", [])

    plano = lambda t: "".join(ch for ch in unicodedata.normalize("NFD", t.upper()) if not unicodedata.combining(ch))
    tipos = [t for t in g("tipusvies", nom=tipo_via) if t["nom"].lower() == tipo_via.lower()]
    if not tipos:
        return None
    # El servicio municipal distingue acentos: se busca por la palabra más larga sin acento y se compara sin acentos.
    clave = max((w for w in via.split() if plano(w) == w.upper()), key=len, default=via.split()[-1])
    vias = [v for v in g("vies", id_tipus_via=tipos[0]["codi"], nom=clave) if plano(v.get("nom27", "")) == plano(via)]
    if len(vias) != 1:
        return None
    def contiene(portal):                      # el portal municipal puede ser un rango: "7 - 13"
        cifras = [int(x) for x in re.findall(r"\d+", str(portal.get("numeracioPostal", "")))]
        n = int(re.sub(r"\D", "", str(numero)) or 0)
        return bool(cifras) and (n == cifras[0] or (len(cifras) == 2 and cifras[0] <= n <= cifras[1] and (n - cifras[0]) % 2 == 0))

    portales = [p for p in g("portals", id_via=vias[0]["codi"], numero=str(numero)) if contiene(p)]
    return portales[0].get("referenciaCadastral") if len(portales) == 1 else None


def consultar_parcela(rc14):
    """Todos los inmuebles de una parcela (referencia de 14 caracteres)."""
    r = llamar("Consulta_DNPRC", RefCat=rc14)["consulta_dnprcResult"]
    if errores(r):
        return {"errores": errores(r), "inmuebles": []}
    salida = []
    for it in r.get("lrcdnp", {}).get("rcdnp", []):
        lourb = it["dt"]["locs"]["lous"]["lourb"]
        d = lourb["dir"]
        salida.append(inmueble(it["rc"], lourb.get("loint", {}), it.get("debi", {}), f"{d.get('tv')} {d.get('nv')} {d.get('pnp')}"))
    if "bico" in r:
        bi = r["bico"]["bi"]
        salida.append(inmueble(bi["idbi"]["rc"], bi["dt"]["locs"]["lous"]["lourb"].get("loint", {}), bi.get("debi", {}), bi.get("ldt", "")))
    return {"errores": [], "inmuebles": salida}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--via", help="Nombre de la vía tal como consta en Catastro (p. ej. PROVENÇA)")
    ap.add_argument("--numero")
    ap.add_argument("--sigla", default="CL", help="Tipo de vía de Catastro: CL, AV, PS, PZ, RB, TR, GV, CM, RD… (por defecto CL)")
    ap.add_argument("--planta")
    ap.add_argument("--puerta")
    ap.add_argument("--parcela", help="Referencia de parcela (14 caracteres): lista todos sus inmuebles")
    ap.add_argument("--tipo-via-municipal", help="Ruta alternativa: tipo de vía en catalán (Carrer, Passeig…); la parcela se toma "
                    "del callejero municipal y --via es el nombre municipal (p. ej. Picasso)")
    ap.add_argument("--buscar-via", help="Lista las vías de Barcelona cuyo nombre contiene el texto")
    a = ap.parse_args()

    if a.buscar_via:
        r = llamar("ObtenerCallejero", Provincia="BARCELONA", Municipio="BARCELONA", TipoVia="", NombreVia=a.buscar_via)
        r = r["consulta_callejeroResult"]
        plano = lambda t: "".join(ch for ch in unicodedata.normalize("NFD", t.upper()) if not unicodedata.combining(ch))
        vias = [{"sigla": c["dir"]["tv"], "nombre": c["dir"]["nv"]} for c in r.get("callejero", {}).get("calle", [])
                if plano(a.buscar_via) in plano(c["dir"]["nv"])]
        print(json.dumps({"errores": errores(r), "vias": vias}, ensure_ascii=False, indent=2))
        return 0
    if a.parcela:
        out = consultar_parcela(a.parcela)
    elif a.tipo_via_municipal:
        if not a.via or not a.numero:
            ap.error("--tipo-via-municipal requiere --via y --numero")
        rc14 = parcela_municipal(a.tipo_via_municipal, a.via, a.numero)
        if not rc14:
            print(json.dumps({"errores": ["El callejero municipal no da una parcela única para esa dirección"], "inmuebles": []}, ensure_ascii=False))
            return 2
        out = consultar_parcela(rc14)
        out["parcela"] = rc14
    else:
        if not a.via or not a.numero:
            ap.error("--via y --numero son obligatorios (o --buscar-via / --parcela)")
        out = consultar(a.via, a.numero, a.sigla)
    pl, pu = norm_planta(a.planta), norm_puerta(a.puerta)
    if pl or pu:
        for i in out["inmuebles"]:
            i["coincide"] = (pl is None or norm_planta(i["planta"]) == pl) and (pu is None or norm_puerta(i["puerta"]) == pu)
        out["coincidencias"] = sum(1 for i in out["inmuebles"] if i["coincide"])
    out["total"] = len(out["inmuebles"])
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["inmuebles"] else 2


if __name__ == "__main__":
    sys.exit(main())
