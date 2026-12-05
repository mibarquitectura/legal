# Formato del JSON de mediciones

Entrada de `scripts/generar_mediciones.py` (Excel) y de `scripts/bc3.py exportar` (FIEBDC-3).
Lo escribe el subagente `mediciones` (`.claude/agents/mediciones.md`) en
`expedientes/<REF>/mediciones/mediciones.json`. Ejemplo completo y probado:
`scripts/tests/fixtures/mediciones_ejemplo.json`.

```jsonc
{
  "proyecto": {
    "titulo": "Reforma interior de local…",
    "emplazamiento": "C/ …, 08000 Barcelona",
    "promotor": "…",                 // si falta: "[●PROMOTOR]"
    "ref_atrio": "AT2607",
    "fase": "Mediciones y presupuesto — proyecto de ejecución",
    "fecha": "2026-12-05",           // o "[●FECHA]"
    "base_precios": "Generador de Precios CYPE, España, 2026",   // fuente de precios
    "autor": "…"                     // opcional; por defecto, el firmante de config/despacho.json
  },
  "parametros": {
    "estilo": "cype",                // cype | itec
    "idioma": "es",                  // es | ca  (itec: ca por defecto)
    "con_precios": true,             // false = solo mediciones
    "precios_en_blanco": false,      // true = columnas de precio e importe, PEM, IVA y total, con los precios vacíos para el contratista
    "gastos_generales": 0.13,        // fracciones, no porcentajes
    "beneficio_industrial": 0.06,
    "iva": 0.21,
    "incluir_gg_bi": true,           // false: PEM + IVA (p. ej. presupuesto de obra menor a particular)
    "base_bc3": "expedientes/AT2607/entrada/base.bc3"   // opcional (equivale a --base)
  },
  "criterios_medicion": ["…"],       // criterios generales (hoja Fuentes e hipótesis)
  "supuestos": ["…"],                // hipótesis generales
  "capitulos": [
    {
      "codigo": "01", "titulo": "Demoliciones y trabajos previos",
      "subcapitulos": [ { "codigo": "01.01", "titulo": "…", "partidas": [ … ] } ],
      "partidas": [
        {
          "codigo": "01.002",        // interno o el de la base
          "ref_base": "DPT020",      // opcional: código en la base .bc3 (rellena lo que falte)
          "url_generador": "https://generadordeprecios.info/rehabilitacion/…/DPT020_….html",
                                     // opcional: ficha del Generador de Precios (generador_precios.py completar)
          "precio_base": 6.47,       // lo escribe la herramienta: precio publicado, para el control
          "ud": "m²",                // m, m², m³, kg, Ud, h, PA
          "resumen": "…",
          "descripcion": "Texto largo… Incluye: … Criterio de medición de proyecto: …",
          "precio": 12.34,           // o null (celda amarilla) — incompatible con "descompuesto"
          "fuente_precio": "…",      // base/oferta de la que sale el precio
          "descompuesto": {          // opcional: precio justificado (hoja Justificación de precios)
            "lineas": [
              {"codigo": "mt12…", "ud": "m²", "tipo": "material", "descripcion": "…", "rendimiento": 2.1, "precio": 5.2},
              {"codigo": "mo015", "ud": "h", "tipo": "mano de obra", "descripcion": "…", "rendimiento": 0.42, "precio": 24.5},
              {"codigo": "%MA", "tipo": "%", "descripcion": "Medios auxiliares", "porcentaje": 0.02},
              {"codigo": "%CI", "tipo": "%", "descripcion": "Costes indirectos", "porcentaje": 0.03}
            ]
          },
          "fuente": "Plano A-05; Memoria ap. 4.2",
          "criterio": "Superficie medida… deduciendo huecos…",
          "notas": "… [VERIFICAR] …",
          "lineas": [
            {"comentario": "Eje B, despachos", "uds": 1, "largo": 6.20, "alto": 2.60},
            {"comentario": "A deducir puerta P2", "uds": -1, "largo": 0.82, "alto": 2.03},
            {"comentario": "Pilar circular", "expresion": "PI()*0.40*2.60", "nota": "comentario de celda"}
          ]
        }
      ]
    }
  ]
}
```

## Reglas

- **Línea de medición:** `uds`, `largo`, `ancho`, `alto` (los que intervengan). Parcial =
  producto de los informados. Deducciones con `uds` negativas. `expresion` para geometrías no
  rectangulares (solo números, `+ - * / ^ ( )`, `PI()`, `SQRT()`).
- **Partida alzada:** `ud: "PA"` y una línea con `uds: 1`.
- **Precio:** `precio` fijo **o** `descompuesto`, nunca ambos. Sin precio → `null` (celda
  amarilla, contada en «Partidas sin precio» del resumen).
- **Líneas porcentuales del descompuesto:** se aplican sobre la suma de las líneas anteriores
  (medios auxiliares y, después, costes indirectos), con redondeo a 2 decimales por línea,
  como en los listados de CYPE.
- **`ref_base`:** con `--base`, el generador completa `ud`, `resumen`, `descripcion`,
  `fuente_precio` y el descompuesto (o el precio) desde la base. Lo que ya trae el JSON manda.
  Si el código no existe en la base, se añade una nota `[VERIFICAR]`.
- **Marcadores:** `[●…]` y `[VERIFICAR…]` se pintan en rojo y ponen la partida en PENDIENTE.
- **Códigos de partida únicos** en todo el presupuesto.

## Libro generado

| Hoja (es / ca) | Contenido |
|---|---|
| Datos / Dades | Datos del proyecto, autor y leyenda de colores e instrucciones de edición |
| Presupuesto y mediciones (cype) | Código, Ud, Resumen + texto largo, líneas Uds × Long × Anch × Alt → Parcial, Cantidad, Precio, Importe; totales de subcapítulo y capítulo |
| Amidaments + Pressupost (itec) | Medición separada del presupuesto; el amidament del pressupost es un vínculo |
| Mediciones (`--sin-precios`) | Solo medición |
| Resumen / Resum | Capítulos, %, PEM, GG, BI, IVA, total; importe en letra con control de vigencia; partidas sin precio; firma |
| Fuentes e hipótesis | Criterios, hipótesis y, por partida, fuente, criterio, notas y estado (OK/PENDIENTE) |
| Justificación de precios | Descompuestos con fórmulas; el precio de la partida es un vínculo a su total |

Convención de colores: azul = entrada editable; negro = fórmula; verde = vínculo a otra hoja;
amarillo = pendiente; rojo = marcador. Logotipo: `config/logo_atrio.png` si existe (cabecera
de cada hoja).

El importe en letra es texto generado (Excel no tiene función nativa para ello): la fila de
control avisa si el importe cambia tras editar el libro, y entonces se regenera desde el JSON.

Los códigos de las líneas del descompuesto deben ser únicos por concepto (en el `.bc3`
exportado cada código es un concepto): usa códigos distintos para medios auxiliares y costes
indirectos (`%MA`, `%CI` o los de la base).

## Ocultar partidas, subcapítulos o capítulos

Cada partida, subcapítulo y capítulo va en un grupo de esquema de Excel. Al contraerlo con el botón `[−]` del margen
izquierdo (o al ocultar sus filas a mano) deja de imprimirse y de contar: los totales de capítulo usan `SUBTOTAL(109,…)`,
que ignora las filas ocultas, y de ahí se arrastran PEM, IVA y total. La hoja «Resumen» indica cuántas partidas están ocultas.
