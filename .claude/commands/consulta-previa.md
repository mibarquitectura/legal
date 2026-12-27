---
description: Saca la consulta prèvia d'obres del Ajuntament de Barcelona (régimen: assabentat, comunicat immediat/diferit o llicència) y descarga el PDF
argument-hint: <tipo de obra> | <dirección con piso y puerta> | <actuaciones> [| REF expediente]
---

Orden recibida: $ARGUMENTS

Sigue `docs/CONSULTA_PREVIA.md` paso a paso. Resumen obligatorio:

1. **Anota la orden**: título (p. ej. "Reforma de local comercial"), dirección completa con piso y puerta, y actuaciones. Si falta el título o la dirección, pídelos. Si faltan las actuaciones, pregúntalas (estructura, distribución, fachada, rótulo, instalaciones comunes, andamio/ocupación de vía pública, cambio de uso, número de entidades).
2. **Referencia catastral**: `python3 scripts/consulta_previa/catastro.py --via "<VÍA>" --numero <N> --planta <P> --puerta <Q>`. Una sola coincidencia → úsala. Edificio sin división horizontal (un único inmueble `T/OD/OS`) → usa esa referencia. Varias o ninguna → enseña los candidatos y pregunta. Nunca inventes ni completes una referencia.
3. **Traduce las actuaciones a códigos** del catálogo `datos/consulta_previa/catalogo_actuaciones.json` (texto literal del formulario). Enseña al usuario la correspondencia actuación → código antes de lanzar si alguna admite dos lecturas (p. ej. O-3b2 frente a O-4a2 u O-2f); si es inequívoca, lanza y deja constancia en la respuesta.
4. **Escribe la orden** en `expedientes/<REF o _CONSULTAS>/consulta_previa/<fecha>_<slug>/orden.json` y ejecuta
   `node scripts/consulta_previa/consulta_previa.cjs --orden <orden.json> --salida <misma carpeta>`.
   Si el estado es `PENDIENTE_RESPUESTA`, lee `pantalla`, añade el paso que falta a `pasos` y relanza. Si es `ERROR_FORMULARIO`, corrige lo que dice `mensaje`.
5. **Entrega**: régimen resultante, protección patrimonial del emplazamiento, guías adicionales e informes previos (Patrimoni, Habitatge) tal como salen en `resultado.json`, y envía al usuario el PDF `T136_pdfResum.pdf` con SendUserFile. Añade tu criterio técnico por bloques si el resultado no encaja con lo esperado (ORPIMO, catálogo, Plan de usos).
6. **No pases de la pantalla de resultado sin orden expresa.** Continuar al "Pas 2" registra la consulta con datos del titular (NIF, teléfono, correo, PEM) y genera número de consulta y Full de Ruta: solo con datos facilitados por el usuario para ese caso, marcando el último botón con `"emite": true` y ejecutando con `--emitir` tras su confirmación.
