# Consulta prèvia d'obres — Ajuntament de Barcelona

Automatiza el trámite [20140001178](https://seuelectronica.ajuntament.barcelona.cat/oficinavirtual/ca/tramit/20140001178) («Consulta prèvia per a la tramitació d'expedients d'obres o d'instal·lacions de radiocomunicació», formulario T136). El trámite es gratuito, **no exige certificado digital** y su resultado indica el régimen de intervención de la ORPIMO (assabentat, comunicat immediat, comunicat diferit o llicència), la protección patrimonial del emplazamiento y los informes previos exigibles.

Comando: `/consulta-previa <tipo de obra> | <dirección> | <actuaciones> [| REF]`

## Qué produce

| Fase | Qué hace | Datos que necesita | Resultado |
|---|---|---|---|
| **A. Consulta informativa** (automática) | Descripción → emplazamiento → referencia catastral → piso/puerta → actuaciones → pantalla de resultado | Título, dirección con piso y puerta, actuaciones | PDF «Consulta inicial prèvia» (`T136_pdfResum.pdf`) + `resultado.json`. Es informativo: no lleva número de consulta. |
| **B. Registro de la consulta** (solo con orden expresa) | «Pas 2» y «Pas 3» del formulario | Titular (persona física/jurídica, nombre, NIF, teléfono, correo, domicilio), representante, si el titular es propietario, PEM, bonificación ICIO, si es legalización | Comprobante con **número de consulta** (validez 6 meses) y **Full de Ruta** con la documentación a presentar. |

La fase B envía datos personales del titular al Ajuntament y deja una consulta registrada: no se ejecuta sin que el usuario facilite esos datos para el caso concreto y confirme. El último botón de la fase B se marca en la orden con `"emite": true`; sin `--emitir` la herramienta se detiene antes de pulsarlo (`LISTA_PARA_EMITIR`).

## Flujo

1. **Orden.** Título de la obra, dirección completa y actuaciones. Lo que falte se pregunta.
2. **Referencia catastral** (20 caracteres, obligatoria en el formulario):
   ```bash
   python3 scripts/consulta_previa/catastro.py --via "PROVENÇA" --numero 281 --planta 3 --puerta 3
   python3 scripts/consulta_previa/catastro.py --buscar-via "provenc"     # nombre exacto de la vía en Catastro
   ```
   Si Catastro corta la conexión en la búsqueda por nombre de vía (ocurre de forma esporádica), usar la ruta alternativa, que toma la parcela del callejero municipal y lista sus inmuebles:
   ```bash
   python3 scripts/consulta_previa/catastro.py --tipo-via-municipal Passeig --via Picasso --numero 24 --planta PR --puerta 2
   ```
   - La planta que dice el cliente puede no existir con ese nombre en Catastro ni en el Ajuntament (p. ej. «entresuelo» donde consta «principal»): enseñar las plantas existentes y decir cuál se ha tomado. La tabla «Domicili de la obra» del formulario muestra el piso/puerta municipal de la referencia introducida y sirve de contraste.
   - Una coincidencia (`"coincide": true`) → esa referencia.
   - Un único inmueble con escalera/planta/puerta `T/OD/OS` → edificio sin división horizontal: la referencia es la del edificio entero y el piso/puerta se elige después en la lista del Ajuntament.
   - Varias o ninguna → enseñar candidatos (uso y superficie ayudan) y preguntar.
3. **Actuaciones → códigos.** Catálogo literal en `datos/consulta_previa/catalogo_actuaciones.json` (66 actuaciones en 10 epígrafes). Correspondencias frecuentes:

   | Lo que dice el cliente | Código |
   |---|---|
   | Reforma interior de local sin tocar estructura (con cambio de distribución) | O-3b2 |
   | Reforma interior de local sin modificar distribución, estructura ni fachada (acabados, instalaciones) | O-4a2 |
   | Reforma interior de local afectando puntualmente la estructura | O-3a2 |
   | Local para actividad con limitación de Plan de usos | O-2f |
   | Reforma interior de vivienda sin estructura / con estructura puntual / sin distribución | O-3b1 / O-3a1 / O-4a1 |
   | Reforma interior en dos o más viviendas | O-2g |
   | Actuación en fachada / medianera / cubierta / patio | O-3f1 / O-3f2 / O-3f3 / O-3f4 |
   | Rótulo, toldo, elementos identificadores | O-3g |
   | Marquesina | O-2i |
   | División de local en planta baja / cambio de nº de entidades no vivienda | O-2h / O-3d |
   | Creación de nuevas viviendas | O-1f |
   | Bajantes, chimeneas (extracción de humos), instalaciones comunes | O-3i1 |
   | Ascensor interior / exterior | O-2d / O-1h |
   | Andamio ajustado / no ajustado a condiciones generales | O-3m1 / O-3m3 |

   La elección entre O-3b2, O-4a2 y O-2f cambia el régimen: si la descripción no lo aclara, se pregunta.
4. **Fichero de orden** (`orden.json`):
   ```json
   {
     "titulo": "Reforma de local comercial",
     "descripcion": "Reforma interior de local sense afectar estructura, actuació en façana i rètol",
     "tipologia": "obres",
     "emplazamiento": { "tipo_via": "Carrer", "nombre": "Provença", "nombre_busqueda": "Proven", "numero": "281" },
     "referencia_catastral": "0133116DF3803C0001RZ",
     "pasos": [
       { "marcar": ["Carrer Provença 0281 Pis 3 3"], "boton": "continuar" },
       { "marcar": ["T136_modalitatA"], "boton": "continuar" },
       { "marcar": ["O-3b2", "O-3f1", "O-3g"], "boton": "continuar" }
     ]
   }
   ```
   - `emplazamiento`: nombres del **callejero municipal** en catalán (`Carrer`, `Avinguda`, `Passeig`, `Plaça`, `Rambla`, `Travessera`, `Gran Via`…). `nombre` debe coincidir exactamente con una opción del desplegable; `nombre_busqueda` (opcional) es lo que se teclea, sin caracteres especiales.
   - `numero`: el número pedido; si el portal municipal es un rango (p. ej. «7 - 13») la herramienta lo elige sola cuando contiene ese número.
   - Varios locales o referencias: la referencia principal va en `referencia_catastral`; el cambio de número de entidades no destinadas a vivienda es O-3d.
   - `pasos`: uno por pantalla. `marcar`/`desmarcar` (radios y casillas, por id, valor o texto de la fila), `rellenar` y `seleccionar` (por id o etiqueta) y `boton`.
   - Paso 1: fila de la tabla «Domicili de la obra» (zona común o piso/puerta). Paso 2: `T136_modalitatA` = «Llistat d'actuacions» (`T136_modalitatP` = «Preguntes guiades»). Paso 3: códigos.
5. **Ejecución**:
   ```bash
   node scripts/consulta_previa/consulta_previa.cjs --orden <orden.json> --salida <carpeta>
   ```
   | Estado | Significado | Qué hacer |
   |---|---|---|
   | `RESULTADO_DESCARGADO` | Pantalla de resultado alcanzada y PDF guardado | Entregar |
   | `PENDIENTE_RESPUESTA` | Pantalla sin paso en la orden | Leer `pantalla` (texto, controles, botones), añadir el paso y relanzar |
   | `ERROR_FORMULARIO` | Validación del formulario o respuesta que no encaja | Corregir según `mensaje` |
   | `LISTA_PARA_EMITIR` | Falta pulsar un botón marcado `"emite": true` | Confirmar con el usuario y relanzar con `--emitir` |
   | `ERROR_TECNICO` | Fallo de red o del servidor tras 3 intentos | Relanzar más tarde |

   Opciones: `--capturas` guarda una imagen numerada de cada pantalla ya rellenada en `capturas/` (para enseñar el proceso al usuario) y `--video` graba la sesión en `video/` (.webm). El navegador corre sin pantalla en la nube: no hay vista en directo, se envían las capturas y el vídeo.

   `titulo` y `descripcion` no deben llevar apóstrofos ni comillas (el formulario se reinicia sin avisar); la herramienta los sustituye por un espacio, así que conviene redactarlos sin ellos. No lanzar dos consultas en paralelo.

   Cada ejecución recorre el formulario desde el inicio (≈ 1 min). En la carpeta de salida quedan `pantalla_actual.{json,html,png}`, `resultado.json` y el PDF.
6. **Entrega.** Régimen, protección patrimonial, guías adicionales e informes previos, con el PDF. Los resultados se guardan en `expedientes/<REF>/consulta_previa/` (o `expedientes/_CONSULTAS/`), que no se versiona: el PDF se envía al usuario en la conversación.

## Alcance y límites

- El resultado es **informativo y no habilita** para ejecutar obras (lo dice el propio documento). Depende de las casillas marcadas: una actuación mal clasificada da un régimen equivocado.
- La consulta no sustituye el análisis de viabilidad urbanística (PGM, Plan de usos, catálogo) ni el de actividad.
- Solo Barcelona ciudad. Las instalaciones de radiocomunicación (`"tipologia": "radiocomunicacions"`) siguen el mismo mecanismo, sin pantallas cartografiadas todavía.

## Requisitos de red del entorno

`seuelectronica.ajuntament.barcelona.cat`, `www.barcelona.cat`, `w9.bcn.cat` y `geoportal.barcelona.cat` (formulario y callejero geoBCN); `ovc.catastro.meh.es` (Catastro). Playwright + Chromium (preinstalados en las sesiones en la nube).

## Verificado

27/12/2026, Carrer Provença 281, 3-3 con O-3b2 + O-3f1 + O-3g → **Comunicat Diferit**; emplazamiento en el Sector de conservació de l'Eixample; guía adicional O-2l-3f1; sin informe previo de Patrimoni ni de Habitatge. Fase B ejecutada el 28/12/2026 (un local en Horta-Guinardó, Comunicat immediat): devuelve un único PDF «Consulta prèvia final» de unas 50 páginas con número de consulta, Full de Ruta y guías.

## Fase B: pantallas y campos

Tras la pantalla de resultado, `{"boton": "continuar"}` abre los datos. Usar los id, porque las etiquetas se repiten entre titular y representante:

- Titular: `T136_persona_fisica`/`T136_persona_juridica`, `T136_INT_nom`, `T136_INT_cognom1`, `T136_INT_cognom2`, `T136_INT_docTipus` («NIF/CIF»), `T136_INT_docNum`, `T136_INT_contMovil`, `T136_INT_contEmail` y `T136_INT_contEmail2`.
- Domicilio del titular igual al de la obra: `T136_INT_SiNoDomiciliSI`; si no (`…NO`), campos `T136_INT_dom*`.
- Representante: `T136_rep` (sí) / `T136_int` (no); campos `T136_REP_*` (mismos sufijos) y domicilio `T136_REP_domTipoVia`, `domNombre`, `domNumero`, `domPiso`, `domPuerta`, `domCP`, `domCodiProvincia`, `domCodiMunicipio`.
- Propiedad: `T136_SiNoTitularSI` / `T136_SiNoTitularNO` (entonces tipo de persona y `T136_docNumProp`).
- Económicos: `T136_pressupost` (PEM), `T136_bonificacio`, `T136_checkLegalitzacio`.

El desplegable de municipio se recarga al elegir provincia: seleccionar la provincia en un paso con `"esperar_ms": 4000` y el municipio en el siguiente. Los radios despliegan campos nuevos, así que se marcan en un paso sin botón y se rellena en el siguiente.

Envío en dos clics, ambos con `"emite": true`: `continuar` (lleva a «Confirmació de dades») y `Enviar` (registra). Sin `--emitir` la herramienta se detiene antes del primero con todo relleno, para enseñar la pantalla al usuario. Tras un clic de envío no se reintenta. **Una orden ya registrada no se vuelve a lanzar con `--emitir`**: generaría otra consulta; renombrar el fichero de orden con el número obtenido.

### Fase B con resultado «Assabentat»: el envío presenta el assabentat

Verificado el 29/12/2026 (Av. Diagonal 644, O-4a2). Cuando el régimen es Assabentat, pulsar `Enviar` no solo registra la consulta: **presenta y admite el assabentat en el mismo acto**. Devuelve dos PDF (`T136_pdfConsulta` y `T136_pdfAssabentat`) y un número de expediente (formato `04-2026ASnnnnn`), y el plazo de ejecución de 3 meses empieza a contar al día siguiente. Antes de pedir la confirmación al usuario hay que advertirle de este efecto. En este régimen la pantalla de datos no pide PEM, bonificación, legalización ni propietario.

Persona jurídica: `T136_persona_juridica` sustituye nombre y apellidos por `T136_INT_raoSocial`; el representante es obligatorio (no aparece el radio `T136_rep`) y sus campos `T136_REP_*` se muestran directamente. Con dos domicilios en la misma pantalla, seleccionar cada provincia y su municipio en pasos separados con `esperar_ms`.

### Segunda referencia catastral (obra en dos entidades)

Primer paso `{"boton": "Afegir"}`: aparecen `T136_refCad1` (solo los 6 últimos caracteres; los 14 de la parcela ya van prefijados), `T136_pisId1` y `T136_porta1`. Se rellenan en el paso siguiente, junto con la selección del domicilio y `continuar`. Verificado el 29/12/2026 en Mallorca 75, Baixos 1 y 2.
