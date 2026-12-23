# normativa/espacio-publico/terrasses/ — corpus del agente de consulta de terrazas

Base documental del agente `consulta-terrasses` (`.claude/agents/consulta-terrasses.md`, comando `/terraza`). Contiene los documentos aportados por el despacho el 2026-12-23, su texto extraído página a página y dos documentos de trabajo redactados a partir de ellos.

## AVISO DE VIGENCIA (leer antes de usar)

El texto de la Ordenança que hay en este corpus es el de la **aprobación definitiva de 20 de diciembre de 2013** (en vigor desde el 1 de enero de 2014). La Ordenança ha sido modificada después por acuerdos del Plenari del Consell Municipal de **1 de abril de 2016, 29 de junio de 2018 (BOPB 12-07-2018), 23 de diciembre de 2021 (BOPB 29-12-2021) y 25 de febrero de 2022**. Estas fechas proceden de una búsqueda web hecha el 2026-12-23; los textos modificados **no están en el corpus**. El 2026-12-23 se intentó descargarlos desde el entorno (hosts ya permitidos en la red del entorno) sin éxito: el repositorio jurídico municipal `bcnroc.ajuntament.barcelona.cat` responde con bloqueo por límite de peticiones a clientes automáticos y `bop.diba.cat` corta la conexión. Hay que descargarlos a mano desde un navegador.

Consecuencias:

1. Todo valor numérico (módulos, distancias, paso libre, horarios, plazos, sanciones) tomado de este corpus es **"según texto 2013"** y debe cotejarse con el texto consolidado vigente antes de usarse en un proyecto, una solicitud o un escrito. La modificación de 2018 afectó precisamente a las condiciones de ocupación y distancias; las de 2021-2022 a las terrazas en calzada.
2. El Manual Operatiu (aprobado por decreto de Alcaldía de 26-02-2015) interpreta el texto de 2013; su calendario de implantación 2014-2018 es histórico.
3. Las ordenaciones singulares del corpus pueden haber sido modificadas o sustituidas; comprobar la versión vigente en la web del distrito o en el BOPB.

Dónde encontrarlos (localizado por búsqueda web, sin abrir):

- Registro de la Ordenança en el repositorio municipal, con las versiones "text consolidat" 2018 y 2021 y la versión en castellano: `https://bcnroc.ajuntament.barcelona.cat/jspui/handle/11703/86856`
- Modificación de 2018 (anuncio BOPB de 12-07-2018 y acuerdo en la Gaseta Municipal): registro `https://bcnroc.ajuntament.barcelona.cat/jspui/handle/11703/110274`
- Anuncios BOPB relacionados: `https://bop.diba.cat/anuncio/ver-pdf/608303`, `.../469956`, `.../3724276`, `.../3897524` y `https://bop.diba.cat/anuncio/descargar-pdf/3248667`

**Pendiente del despacho:** aportar el texto consolidado vigente de la Ordenança (y, si existen, las ordenaciones singulares actualizadas y las de otros ámbitos en los que se trabaje). Al incorporarlo: añadir PDF en `fuentes/`, extraer a `texto/`, rehacer `guia-rapida_*.md` y retirar este aviso.

## Contenido

| Fichero (en `fuentes/` PDF y en `texto/` .txt) | Documento | Estado |
|---|---|---|
| `ordenanca-terrasses_2013_aprovacio-definitiva` | Ordenança de terrasses, texto de aprobación definitiva (Gerència d'Hàbitat Urbà), 64 pp.: preámbulo, 91 artículos, DA única, 3 DT, DD, 7 DF, Annex I (esquemas gráficos) y Annex II (espacios susceptibles de ordenación singular) | Texto original 2013; modificado después (ver aviso) |
| `manual-operatiu_2015` | Manual Operatiu de l'Ordenança de terrasses, documento final de octubre de 2014, aprobado por decreto de Alcaldía de 26-02-2015 (DA única OT), 75 pp. | Interpreta el texto 2013 |
| `os_avinguda-mistral` | Ordenació singular de terrasses de l'Avinguda Mistral (Eixample). Aprobación definitiva Comissió de Govern 21-10-2015; BOPB 18-11-2015 | Aprobada; comprobar modificaciones |
| `os_passeig-sant-joan` | Ordenació singular de terrasses del Passeig de Sant Joan y Plaça Tetuan (Eixample). Aprobación definitiva Comissió de Govern 21-10-2015; BOPB 18-11-2015 | Aprobada; comprobar modificaciones |
| `os_avinguda-gaudi_2015` | Ordenació singular Terrasses Av. Gaudí (Eixample), documento del distrito fechado en enero de 2015 | **Proyecto**: en el documento no consta acuerdo de aprobación definitiva ni publicación |
| `os_enric-granados_info-publica-2016` | Anuncio de aprobación inicial e información pública del proyecto de ordenación singular del carrer d'Enric Granados (exp. S16-0032-OS; resolución de la Regidora de 23-06-2016; anuncio de 07-07-2016) | **Solo el anuncio**: el contenido de la ordenación no está en el corpus |

Documentos de trabajo:

- `guia-rapida_ordenanca-2013.md` — parámetros de la Ordenança artículo por artículo, con cálculos de comprobación.
- `ordenacions-singulars.md` — ficha de cada ordenación singular del corpus.

## Cómo se consulta

- Buscar en `texto/*.txt` (Grep) y leer el pasaje completo antes de responder. Cada página va precedida de `===== pàg. N =====`, que corresponde a la página del PDF.
- Los **esquemas del Annex I, las fichas gráficas del Manual (A1) y los planos de las ordenaciones singulares solo están en los PDF** de `fuentes/`: leer la página correspondiente del PDF (herramienta Read con `pages`) cuando la respuesta dependa de un gráfico o de la posición de un espacio en plano.
- La extracción de `os_avinguda-gaudi_2015` mezcla dos columnas en algunas páginas; ante la duda, leer el PDF.

## Mantenimiento

Para incorporar un documento nuevo: copiar el PDF a `fuentes/` con nombre descriptivo, generar el `.txt` paginado (`pdftotext -layout` página a página con el separador indicado), añadir la fila a la tabla anterior y, si es una ordenación singular, su ficha en `ordenacions-singulars.md`.
