# Agente legal-administrativo ATRIO

Repositorio de trabajo del agente legal-administrativo de **ATRIO PROJECT, S.L.** (Carrer Provença 281, 3º 3ª, 08037 Barcelona). El agente, gobernado por `CLAUDE.md`, produce escritos administrativos técnico-jurídicos listos para revisar, firmar y registrar en materia de licencias de actividad y obras: recursos de alzada y reposición, alegaciones, escritos de cumplimiento y archivo, suspensiones cautelares, acceso a expediente e información pública, reclamaciones GAIP y correos al cliente.

No sustituye al profesional: **calcula plazos, califica el acto, diagnostica por bloques, propone estrategia y redacta**; el técnico revisa, firma y registra.

## Estructura

```
.
├── CLAUDE.md                  # Instrucciones del agente (identidad, reglas de oro, flujo, árbol de calificación, estilo)
├── README.md
├── config/
│   └── despacho.json          # Datos de ATRIO y del firmante (NIF y teléfonos: campos [●RELLENAR])
├── datos/
│   └── festivos/2026.json     # Festivos nacionales + Catalunya + locales (Barcelona verificado; otros municipios: estructura)
├── normativa/                 # 31 fichas por norma (procedimiento, actividades, urbanismo, técnica, patrimonio…)
├── argumentario/              # 12 fichas de motivos: cuándo, requisitos, base normativa, redacción ES/CA, prueba, riesgos
├── plantillas/                # 12 plantillas × 2 idiomas (es/, ca/), .md estructurado + .docx generado
├── scripts/
│   ├── nuevo_expediente.py    # Crea expedientes/<REF>/ con entrada/, salida/, FICHA.md, CRONOLOGIA.md   [operativo]
│   ├── calcular_plazos.py     # Plazos art. 30 y 43.2 LPACAP con calendario de festivos                 [operativo]
│   ├── extraer_pdf.py         # Texto/OCR de notificaciones + detección de datos clave → JSON          [operativo]
│   ├── generar_docx.js        # .md estructurado → .docx formato ATRIO (Node.js + docx)                [operativo]
│   ├── generar_mediciones.py  # JSON de mediciones → .xlsx editable formato CYPE / ITEC (+ .bc3)        [operativo]
│   ├── bc3.py                 # Lectura de bases FIEBDC-3 (Generador de Precios, BEDEC) y exportación    [operativo]
│   └── tests/                 # 43 tests (pytest): plazos, extracción, docx y plantillas
├── expedientes/
│   └── _EJEMPLO/              # Caso real anonimizado para la prueba de la FASE 4
├── docs/
│   ├── PROMPT_INICIAL.md      # Plan de construcción por fases
│   └── FORMATO_MD.md          # Formato del .md estructurado que consume generar_docx.js
├── .claude/agents/mediciones.md  # Subagente de mediciones y presupuestos (Excel CYPE / ITEC)
├── .claude/commands/          # Comandos /nuevo, /analizar, /redactar, /plazo, /correo, /cronologia, /mediciones
├── requirements.txt           # Dependencias Python (pdfplumber, pytesseract, Pillow)
├── requirements-dev.txt       # Dependencias de test (pytest, reportlab, python-docx)
└── package.json               # Dependencia Node (docx)
```

## Instalación

```bash
# Python (extracción de PDF y OCR)
pip install -r requirements.txt
# Motor OCR con castellano y catalán (Debian/Ubuntu)
sudo apt install tesseract-ocr tesseract-ocr-spa tesseract-ocr-cat poppler-utils
# Node (generación de .docx)
npm install
# Tests
pip install -r requirements-dev.txt && npm test
```

Después, completar los campos `[●RELLENAR]` de `config/despacho.json` (NIF de la sociedad y del firmante, teléfonos). Ese fichero es la única fuente de datos personales que usan las plantillas.

## Flujo de trabajo de un expediente

1. **Alta**: `python3 scripts/nuevo_expediente.py AT2607 --titular "..." --emplazamiento "..."` (o `/nuevo AT2607`).
2. **Ingesta**: depositar la documentación en `expedientes/AT2607/entrada/`.
3. **Análisis** (`/analizar AT2607`): ingesta → `FICHA.md` → `CRONOLOGIA.md` → calificación procedimental → diagnóstico por bloques → estrategia. El agente se detiene con las preguntas bloqueantes (la primera, siempre, la fecha de notificación).
4. **Redacción** (`/redactar AT2607 <instrumento>`): si el instrumento pedido no es el procedente, el agente lo dice antes de redactar. Genera en `salida/` el escrito `.docx`, el correo al cliente, el índice de documentos y la nota interna con las comprobaciones previas al registro.
5. **Registro**: lo hace el profesional, tras revisar y firmar.

## Agente de mediciones y presupuestos

Subagente `mediciones` (`.claude/agents/mediciones.md`), invocable con `/mediciones <REF> [cype|itec] [es|ca]`. A partir de planos, memorias técnicas o datos escritos:

1. Inventaría las unidades de obra y las redacta como partidas al modo del **Generador de Precios de CYPE** o de **BEDEC/TCQ (ITEC)**: unidad normalizada, resumen, texto largo con «Incluye:» y criterio de medición.
2. Consulta el **Generador de Precios de CYPE** en línea (`scripts/generador_precios.py`: `navegar`, `buscar`, `ficha`, `opciones`, `completar`) y trae a cada partida el código, el texto, el criterio de medición y el descompuesto reales, con control de que el descompuesto reproduce el precio publicado.
3. Si se le da una base **FIEBDC-3 (.bc3)** exportada de CYPE o de BEDEC, usa sus partidas reales (código, texto, descompuesto y precio): `python3 scripts/bc3.py buscar base.bc3 "tabique yeso"`. Sin base, no inventa códigos ni precios.
4. Escribe el JSON de mediciones (`docs/FORMATO_MEDICIONES.md`) y genera el Excel:

```bash
python3 scripts/generar_mediciones.py expedientes/AT2607/mediciones/mediciones.json -o expedientes/AT2607/salida/AT2607_mediciones.xlsx --estilo cype --bc3
```

El Excel es totalmente editable (parciales, cantidades, importes, capítulos, resumen, GG, BI e IVA son fórmulas), con hojas de datos, presupuesto y mediciones (CYPE) o amidaments + pressupost (ITEC), resumen con importe en letra, justificación de precios y fuentes e hipótesis por partida. El logotipo se toma de `config/logo_atrio.png` si existe.

## Calendario de festivos

`datos/festivos/<año>.json` se mantiene cada año. Contiene festivos nacionales, de Catalunya y locales por municipio (clave `municipios.<municipio>`). Barcelona está cargado; los demás municipios del área metropolitana tienen la estructura preparada con `"verificado": false` y lista vacía, para rellenar con la Ordre de festes locals del DOGC. Los festivos marcados `"verificar": true` deben cotejarse antes de fiarse de un vencimiento que dependa de ellos.

Reglas de cómputo aplicadas: art. 30.2 LPACAP (hábiles: se excluyen sábados, domingos y festivos del municipio del órgano), 30.3 (naturales), 30.4 y 30.5 (meses, de fecha a fecha, prórroga al primer hábil si el vencimiento es inhábil) y 43.2 (notificación electrónica: rechazo presunto a los 10 días naturales sin acceso). Agosto es hábil en vía administrativa.

## Confidencialidad

Los datos de clientes no salen de `expedientes/`. Por defecto `.gitignore` excluye del repositorio todos los expedientes salvo `_EJEMPLO/`. No se sube documentación a servicios externos sin instrucción expresa.

## Estado de construcción

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Estructura del repositorio, `config/despacho.json`, festivos 2026, `nuevo_expediente.py`, `_EJEMPLO/` | hecha |
| 2 | `calcular_plazos.py` (+ tests), `extraer_pdf.py`, `generar_docx.js`, `docs/FORMATO_MD.md` | hecha |
| 3 | 24 plantillas es/ca (.md + .docx), 31 fichas de `normativa/`, 12 fichas de `argumentario/` | hecha |
| 4 | Prueba con caso real anonimizado y propuestas de mejora | pendiente |
| 5 | Comandos `.claude/commands/` | pendiente |
