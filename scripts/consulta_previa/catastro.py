#!/usr/bin/env python3
"""Referencia catastral (20 caracteres) de un inmueble de Barcelona a partir de su dirección.

Usa el servicio público de callejero de la Sede Electrónica del Catastro (sin certificado).

Uso:
  python3 scripts/consulta_previa/catastro.py --via "PROVENÇA" --numero 281 [--planta 3] [--puerta 3]
  python3 scripts/consulta_previa/catastro.py --buscar-via "PROVEN"

Salida: JSON con los inmuebles del número (referencia, escalera, planta, puerta, uso, superficie).
Con --planta/--puerta se marcan además los que coinciden ("coincide": true); la elección final
la hace quien opera, nunca el script: si no hay coincidencia única, hay que preguntar.
"""
import argparse
import http.client
import json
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
    for intento in range(4):                       # el servicio corta conexiones de forma esporádica
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8-sig"))
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError):
            if intento == 3:
                raise
            time.sleep(2 * (intento + 1))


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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--via", help="Nombre de la vía tal como consta en Catastro (p. ej. PROVENÇA)")
    ap.add_argument("--numero")
    ap.add_argument("--sigla", default="CL", help="Tipo de vía de Catastro: CL, AV, PS, PZ, RB, TR, GV, CM, RD… (por defecto CL)")
    ap.add_argument("--planta")
    ap.add_argument("--puerta")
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
    if not a.via or not a.numero:
        ap.error("--via y --numero son obligatorios (o --buscar-via)")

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
