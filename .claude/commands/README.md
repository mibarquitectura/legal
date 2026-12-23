# .claude/commands/

Comandos personalizados de uso diario (se crean en la FASE 5):

| Comando | Función |
|---|---|
| `/nuevo <REF>` | Crea el expediente (`scripts/nuevo_expediente.py`). |
| `/analizar <REF>` | Fases 1 a 6 del flujo de CLAUDE.md; se detiene con las preguntas bloqueantes. |
| `/redactar <REF> <instrumento>` | Redacción + checklist + entregables; avisa si el instrumento no es el procedente. |
| `/plazo <fecha> <duración>` | Cálculo rápido de plazo. |
| `/correo <REF>` | Correo al cliente. |
| `/cronologia <REF>` | Muestra y actualiza la cronología. |

## Comandos disponibles

| Comando | Función |
|---|---|
| `/terraza <consulta>` | Consulta técnica de licencia de terraza en Barcelona; delega en el subagente `consulta-terrasses` (`.claude/agents/`), que responde solo con el corpus de `normativa/espacio-publico/terrasses/`. |
