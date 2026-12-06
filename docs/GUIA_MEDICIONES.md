# Guía rápida — agente de mediciones de ATRIO

Para técnicos del despacho. Se muestra con el comando `/ayuda-mediciones`.

## 1. Qué hace

A partir de planos, memorias o datos escritos, el agente mide la obra y entrega un **Excel editable**
(`<REF>_mediciones.xlsx`) con partidas redactadas como las del Generador de Precios de CYPE,
fórmulas vivas y la trazabilidad de cada cantidad (de qué plano o página sale).

No inventa: lo que no consta en la documentación queda con cantidad 0 y marcado en rojo como
`[●DATO]` o `[VERIFICAR]`. El técnico revisa y firma; el agente no sustituye esa revisión.

## 2. Cómo pedir unas mediciones (3 pasos)

1. **Abre una sesión nueva por proyecto.** No mezcles dos proyectos en la misma conversación.
2. **Adjunta la documentación** (PDF de planos acotados, memoria, croquis, fotos con cotas) o
   escribe los datos en el mensaje.
3. **Escribe la referencia, el título y el comando**, por ejemplo:

   ```
   AT2663 Derribo de altillo en local comercial
   /mediciones AT2663
   ```

Opciones del comando: `/mediciones <REF> [cype|itec] [es|ca] [precios-en-blanco|sin-precios]`

| Opción | Resultado |
|---|---|
| *(ninguna)* / `precios-en-blanco` | **Por defecto.** Mediciones + casillas de precio vacías para el contratista; importes, PEM, IVA y total se calculan solos. |
| `sin-precios` | Solo mediciones, sin columnas de precio. |
| `cype` *(por defecto)* | Una hoja «Presupuesto y mediciones», en castellano. |
| `itec` | Hojas «Amidaments» y «Pressupost» al modo TCQ, en catalán. |
| `es` / `ca` | Fuerza el idioma. |

## 3. Qué documentación da buen resultado

- Planos **acotados** y con escala (planta, secciones, estado actual y reformado).
- Cuadro de superficies y memoria constructiva con materiales y acabados.
- Para instalaciones: número de puntos, luminarias, mecanismos, metros de canalización.
- Datos que el agente siempre necesita: **título de la obra, emplazamiento, cliente y fecha**.

Si falta una cota, el agente no la estima: deja la partida a 0 y la lista como pendiente.
Respóndele en el chat con el dato («el pavimento a reponer son 8,82 m²») y regenera el Excel.

## 4. Cómo leer el Excel

| Hoja | Contenido |
|---|---|
| Datos | Ficha del proyecto y leyenda de colores. |
| Presupuesto y mediciones | Capítulos, partidas, líneas de medición, precio e importe. |
| Resumen | Capítulos, PEM, IVA y total; bloque de firma del contratista. |
| Fuentes e hipótesis | De dónde sale cada cantidad, criterio de medición y estado (OK / PENDIENTE). |

Colores: **azul** = dato editable · **negro** = fórmula (no sobrescribir) · **verde** = vínculo a otra hoja ·
**rojo** = dato que falta o hay que verificar · **casilla recuadrada** = precio a rellenar por el contratista.

- **Añadir una línea de medición:** inserta la fila *entre* las líneas existentes de la partida y copia la
  fórmula del Parcial de la fila superior.
- **Deducciones** (huecos): Uds. en negativo.
- **Ocultar una partida o un capítulo:** botón `[−]` del margen izquierdo. Lo oculto no se imprime
  **ni cuenta** en el presupuesto; con `[+]` vuelve. La hoja «Resumen» avisa de cuántas partidas hay ocultas.

## 5. Cómo pedir cambios

Escríbelo en el chat, en lenguaje normal:

- «Añade una partida de pintura plástica en paredes, 42 m².»
- «La longitud de la barandilla es 2,10 m, no 1,98.»
- «Quita el capítulo de instalaciones.»
- «Pásalo a formato ITEC en catalán.»

Los cambios hechos a mano en el Excel **no vuelven al agente**: si después le pides regenerar, se pierden.
Regla práctica: correcciones de datos → pídelas al agente; ajustes finales de presentación → en el Excel.

## 6. Antes de enviar el Excel fuera

- [ ] Hoja «Fuentes e hipótesis» sin filas en PENDIENTE, o pendientes asumidos y explicados.
- [ ] Ningún texto en rojo (`[●…]`, `[VERIFICAR]`) sin resolver.
- [ ] Ninguna partida con cantidad 0 que deba medirse.
- [ ] «Partidas ocultas» en la hoja «Resumen» = las que realmente quieres excluir.
- [ ] Título, cliente, emplazamiento y fecha correctos en el encabezado.
- [ ] Cantidades cotejadas con los planos por el técnico que firma.

## 7. Avisos importantes

- **Descarga el Excel al terminar.** Los ficheros de cada proyecto viven solo en la sesión; al cerrarla
  se pierden si no se han descargado o guardado en el archivo del despacho.
- **Confidencialidad:** la documentación de clientes no se sube a servicios externos.
- **Precios:** el agente no pone precios de ATRIO salvo que se le pidan expresamente; si se piden,
  proceden del Generador de Precios de CYPE (costes directos, sin ajuste de zona) y hay que revisarlos.
- **Fichero `.bc3`** (Arquímedes/TCQ): solo si se pide; su importación no está validada todavía.
- Detalle técnico del formato: `docs/FORMATO_MEDICIONES.md`.
