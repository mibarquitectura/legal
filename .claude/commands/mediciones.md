---
description: Mediciones (y presupuesto) de obra en Excel editable, formato CYPE o ITEC
argument-hint: <REF> [cype|itec] [es|ca] [sin-precios|precios-en-blanco] [base=<ruta.bc3>]
---

Delega en el subagente `mediciones` (`.claude/agents/mediciones.md`) la elaboración de las
mediciones del expediente con estos argumentos: $ARGUMENTS

- Documentación de partida: `expedientes/<REF>/entrada/` (planos, memorias, datos escritos,
  bases .bc3). Si el usuario ha dado los datos en la conversación, pásaselos al subagente
  literalmente.
- Estilo por defecto: `cype` en castellano; `itec` implica catalán salvo indicación.
- Precios: por defecto `precios-en-blanco` (casillas vacías para el contratista); `sin-precios` solo si se pide.
- Si faltan la REF o la documentación, indícalo y remite a `/ayuda-mediciones`.
- Salida: `expedientes/<REF>/mediciones/mediciones.json` y
  `expedientes/<REF>/salida/<REF>_mediciones.xlsx` (y `.bc3` si se pide).

Al terminar, resume al usuario: alcance medido, totales por capítulo, hipótesis y datos
pendientes, partidas sin precio y ruta de los ficheros.
