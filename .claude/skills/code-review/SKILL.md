---
name: code-review
description: Revisión de cambios en MercaNova contra las reglas de arquitectura de AGENTS.md y los riesgos propios de una app con LLM (grounding, permisos, consistencia del stock). Usala antes de commitear o al revisar un diff generado por un coding agent.
---

# Skill: code review

Objetivo: decidir si el diff se puede aceptar **entendiéndolo**. La responsabilidad final es humana.

## Procedimiento
1. Mirá el diff completo: `git diff` (o `git diff --staged`). Listá los archivos tocados y preguntate
   si cada uno era necesario para la tarea. Los cambios fuera de alcance se separan o se revierten.
2. Recorré el checklist de abajo. Para cada hallazgo indicá **archivo:línea**, el problema, un
   **escenario concreto** que lo dispara y la severidad (bloqueante / importante / menor).
3. Verificá con evidencia, no con intuición:
   - `docker compose exec backend pytest -q`
   - `cd frontend && npm run build` (chequeo de tipos)
   - Si cambió el prompt o las tools: skill `run-evals`.
4. Resumí: ✅ se puede mergear / ⚠️ con cambios / ❌ no, con la lista priorizada.

## Checklist

### Arquitectura (AGENTS.md)
- [ ] Capas: `api → services → db`. ¿Hay lógica de negocio en un router? ¿El agente accede a la base sin pasar por `services/`?
- [ ] Schemas Pydantic separados de los modelos ORM. ¿Se expone un modelo ORM directo?
- [ ] Toda variable de entorno nueva está en `.env.example` y en `core/config.py`. No hay secretos en el código.

### Estado y consistencia
- [ ] Toda operación que modifica stock u órdenes corre en una transacción, con `rollback` ante error.
- [ ] Concurrencia: ¿se bloquean las filas de inventario (`with_for_update`) en orden determinístico?
- [ ] Idempotencia: ¿un doble submit puede crear dos órdenes?
- [ ] Ante un error, ¿qué queda en la base? (carrito, stock, orden a medias)

### IA / agente
- [ ] **Grounding:** precio, stock y datos de producto que ve el usuario salen de la base, nunca del texto del LLM.
- [ ] **Permisos:** ¿una tool nueva modifica estado? Tiene `permission` correcto. **Ninguna tool crea o confirma órdenes.**
- [ ] Los errores de tools se devuelven al modelo (no rompen el turno) y quedan en la traza.
- [ ] Stop conditions: el loop sigue acotado por `MAX_LLM_CALLS`.
- [ ] Prompt: ¿el cambio contradice otra regla del system prompt? ¿Se agregó un caso a `evals/golden.json`?
- [ ] Prompt injection: el contenido de tools y del usuario se trata como datos.

### Frontend
- [ ] Errores del backend se muestran con su `message` (no "Error 500").
- [ ] Estados de carga y vacío contemplados.
- [ ] `useEffect` no devuelve nada que no sea una función de cleanup. (Lección del proyecto:
      `useEffect(() => window.scrollTo(0, 0))` rompía la app en Chrome porque `scrollTo` devuelve una Promise.)

### Calidad
- [ ] Tests nuevos para la lógica nueva (skill `testing`).
- [ ] Nombres claros, funciones chicas, sin código muerto ni comentarios desactualizados.
- [ ] ¿Se agregó complejidad que no pide la tarea?
