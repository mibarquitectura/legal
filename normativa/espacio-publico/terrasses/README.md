# normativa/espacio-publico/terrasses/ — corpus del agente de consulta de terrazas

Base documental del agente `consulta-terrasses` (`.claude/agents/consulta-terrasses.md`, comando `/terraza`). Contiene los documentos aportados por el despacho y los descargados del repositorio jurídico municipal el 2026-12-23, su texto extraído página a página y los documentos de trabajo redactados a partir de ellos.

## Estado de vigencia (leer antes de usar)

| Norma | Versión de referencia en el corpus | Observaciones |
|---|---|---|
| Ordenança de terrasses | **Texto consolidado publicado en el BOPB de 29-12-2021** (CVE 202110155252): Ordenança de 20-12-2013 modificada por acuerdos del Plenari de 01-04-2016, 29-06-2018 y 23-12-2021. En vigor desde el 01-01-2022 | El PDF contiene primero la ordenanza modificativa de 2021 (pàg. 1-17, con su DT única) y después el texto consolidado (pàg. 18-75) |
| Modificación de 25-02-2022 | Anuncio de aprobación definitiva (26-05-2022) | Solo amplía de dos a tres meses el plazo del apartado 1 de la DT única de la modificación de 2021 (licencias extraordinarias del Decret d'Alcaldia de 20-05-2020). No altera el articulado |
| Manual Operatiu | **Modificación aprobada por decreto de Alcaldía de 15-07-2022** (CVE 202210108126) | El PDF contiene el decreto y la relación de cambios (pàg. 1-30) y el texto refundido del Manual con sus fichas gráficas A1 (pàg. 31-99). Deroga la Instrucció interpretativa de 2022 |

Límites de la comprobación:

1. Los textos se descargaron el 2026-12-23 de `api-bcnroc.ajuntament.barcelona.cat` (registro de la Ordenança: handle 11703/86856; consolidado 2021: 11703/123737; modificación 2022: 11703/125528; Manual 2022: 11703/126270). El registro no mostraba entonces un texto consolidado posterior al de 2021, pero **no se ha podido contrastar con el Portal Jurídic municipal ni con el BOPB** (hosts no accesibles desde el entorno). Antes de registrar un escrito o cerrar un proyecto, confirmar que no hay modificación posterior a 2022.
2. La modificación de 29-06-2018 (BOPB 12-07-2018) no está en el corpus como texto separado: su contenido está integrado en el consolidado de 2021, pero no puede reconstruirse la redacción vigente entre julio de 2018 y diciembre de 2021.
3. Las distancias del Annex I son **orientativas** (art. 10.3) y la Comissió de Govern puede modificarlas por decreto (DF 1ª). No hay ningún decreto de ese tipo en el corpus.
4. No hay en el corpus decretos de zonas de excelencia ni de criterios territoriales (arts. 75 a 81 bis), ni el decreto de reglas de asignación de espacios (art. 87.4), ni el de composición de la Ponència Tècnica (art. 92.2).
5. El Manual 2022 conserva algunos valores que no coinciden con la Ordenança (estufas, ancho de la raya, plataforma única): ver apartado 10 de la guía vigente. Prevalece la Ordenança.

## Contenido

| Fichero (en `fuentes/` PDF y en `texto/` .txt) | Documento | Estado |
|---|---|---|
| `ordenanca-terrasses_2021_text-refos_BOPB-2021-12-29` | Modificación de 23-12-2021 y texto consolidado de la Ordenança, 75 pp. Annex I gráfico (pàg. 56-73) y Annex II (lista en pàg. 75) | **Texto de referencia** |
| `ordenanca-terrasses_mod-2022-02-25_BOPB` | Anuncio de aprobación definitiva de la modificación de la DT única, 1 p. | Vigente; alcance transitorio |
| `manual-operatiu_2022_text-refos` | Manual Operatiu, modificación de 15-07-2022 y texto refundido, 99 pp. | **Manual de referencia** |
| `horaris_enric-granados_2022_BOPB` | Resolución del regidor de l'Eixample de 14-10-2022, exp. S22-0472-RH: reducción horaria de las terrazas del ámbito de Enric Granados, 4 pp. | Comprobar vigencia posterior |
| `ordenanca-terrasses_2013_aprovacio-definitiva` | Texto original de la Ordenança (20-12-2013), 64 pp. | **Histórico** |
| `manual-operatiu_2015` | Manual Operatiu original (decreto de Alcaldía de 26-02-2015), 75 pp. | **Histórico** |
| `os_avinguda-mistral` | Ordenació singular Av. Mistral (def. 21-10-2015; BOPB 18-11-2015) | **Derogada** (DD ap. 3 OT), con el transitorio de la DT 5ª |
| `os_passeig-sant-joan` | Ordenació singular Pg. Sant Joan y Pl. Tetuan (def. 21-10-2015; BOPB 18-11-2015) | **Derogada**, idem |
| `os_avinguda-gaudi_2015` | Proyecto de ordenació singular Av. Gaudí (enero 2015); aprobación definitiva de 20-05-2015 según Annex II OT | **Derogada**, idem; el corpus solo tiene el proyecto |
| `os_enric-granados_info-publica-2016` | Anuncio de información pública del proyecto de ordenación singular de Enric Granados (exp. S16-0032-OS) | Solo el anuncio; no figura en el Annex II |

Documentos de trabajo:

- `guia-rapida_ordenanca-vigent.md` — **guía de uso ordinario**: parámetros del texto consolidado de 2021 y del Manual 2022, tabla de cambios respecto a 2013, distancias orientativas, plataformas en calzada, discrepancias Manual/Ordenança.
- `ordenacions-singulars.md` — fichas históricas de las ordenaciones singulares y ficha de la reducción horaria de Enric Granados.
- `guia-rapida_ordenanca-2013.md` — guía del texto original; solo para hechos o actos anteriores a 2022 y comparación de redacciones.

## Cómo se consulta

- Buscar en `texto/*.txt` (Grep) y leer el pasaje completo antes de responder. Cada página va precedida de `===== pàg. N =====`, que corresponde a la página del PDF.
- En `texto/ordenanca-terrasses_2021_text-refos_BOPB-2021-12-29.txt` **los artículos aparecen dos veces**: en la ordenanza modificativa (pàg. 1-17, solo los artículos modificados) y en el consolidado (pàg. 18 en adelante). Citar siempre por el consolidado. Las líneas sueltas `A`, `B`, `CVE`, `Pàg. N-75` son restos del margen del BOPB.
- Los **gráficos del Annex I (pàg. 56-73 del PDF de la Ordenança), las fichas A1 del Manual (pàg. 72-99) y los planos solo están en los PDF** de `fuentes/`: leer la página del PDF (herramienta Read con `pages`) cuando la respuesta dependa de un gráfico.
- Las cotas de los gráficos del Annex I son pequeñas y pueden no leerse a resolución de página; los valores equivalentes están en el texto del Manual (ap. 4.2 a 4.4 y fichas A1). Pendiente: transcribir las cotas de los gráficos a un fichero de texto.
- La extracción de `os_avinguda-gaudi_2015` mezcla dos columnas en algunas páginas; ante la duda, leer el PDF.

## Mantenimiento

Para incorporar un documento nuevo: copiar el PDF a `fuentes/` con nombre descriptivo, generar el `.txt` paginado (`pdftotext -layout` página a página con el separador indicado), añadir la fila a la tabla anterior y actualizar la guía vigente y este apartado de vigencia. Descarga desde el repositorio municipal: la interfaz web `bcnroc.ajuntament.barcelona.cat` bloquea clientes automáticos; funciona la API REST (`https://api-bcnroc.ajuntament.barcelona.cat/api/pid/find?id=hdl:11703/<n>` → `/api/core/items/<uuid>/bundles` → bitstreams del bundle `ORIGINAL` → `/api/core/bitstreams/<uuid>/content`). `bop.diba.cat` corta la conexión desde el entorno.

Pendiente de incorporar cuando se trabaje en el ámbito correspondiente: decretos de criterios territoriales o zonas de excelencia, decretos de horarios de otros ámbitos, ordenanza fiscal 3.10 (tasa) y cualquier modificación posterior a 2022.
