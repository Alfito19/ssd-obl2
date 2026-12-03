---
name: add-agent-tool
description: Procedimiento para agregar una nueva capacidad (tool) al asistente Nova de forma segura - service, handler, schema, permiso, prompt, tests y eval. Usala cuando haya que darle al asistente acceso a un dato o acción nueva.
---

# Skill: agregar una tool al asistente

Una tool es una capacidad que la app le ofrece al modelo. **El modelo solo propone la llamada;
la app valida y ejecuta.** Agregar una tool amplía lo que el agente puede hacer, así que va con
el mismo cuidado que un endpoint público.

## 0. ¿Hace falta una tool?
- Si el dato es estático y descriptivo → probablemente ya está en la búsqueda (RAG).
- Si es dinámico (stock, precio, estado de una orden) o es una acción → tool.
- Si la acción es **irreversible o de alto impacto** (crear una orden, cobrar, borrar) → **no es una
  tool**: va por la UI con confirmación humana (human in the loop). Así está resuelto el checkout.

## 1. Lógica en `services/` primero
Implementá y testeá la función de negocio en `app/services/…` como si no existiera el agente.
La misma función la puede usar la API. Los errores esperables se lanzan como `DomainError`
(`services/errors.py`) con un mensaje en español pensado para el usuario.

## 2. Handler en `app/agent/tools.py`
```python
def get_order_status(ctx: ToolContext, args: dict) -> dict:
    order = orders.get_order(ctx.db, ctx.session_id, args["order_number"])
    ctx.known_amounts.add(round(order.total, 2))   # montos que el modelo puede citar
    return {"order_number": order.order_number, "status": order.status, "total_usd": order.total}
```
- Devolvé un dict **compacto**: solo lo que el modelo necesita (menos tokens = menos ruido).
- Si devuelve productos, pasalos por `_compact(ctx, p)`. Eso los registra en `ctx.seen_products`
  (guardrail de grounding: el modelo solo puede mostrar productos que vio).
- Si devuelve montos, agregalos a `ctx.known_amounts`.
- No captures `DomainError`: `execute_tool` ya lo convierte en `{"error", "message"}` para el modelo.

## 3. Registro en `TOOLS`
- `name`: verbo claro (`get_…`, `search_…`, `add_…`).
- `description`: qué hace, **cuándo** usarla y qué devuelve. Es lo que lee el modelo para decidir.
- `parameters`: JSON Schema con tipos, `enum` cuando hay valores cerrados y `required`.
- `permission`: `read` | `cart_write`. Si no encaja en ninguno, volvé al paso 0.

## 4. Prompt (`app/agent/prompts.py`)
Solo si la tool necesita una regla de uso que no esté en su descripción (ej. "usala antes de
afirmar X"). Revisá que no contradiga otras reglas.

## 5. Tests (`tests/test_agent.py`)
Mínimo:
- el agente ejecuta la tool con los argumentos guionados y el resultado llega al modelo
  (`last_tool_results`);
- un caso de error (id inexistente) vuelve como `{"error": …}` sin romper el turno;
- si modifica estado: el estado cambió y `cart_changed`/traza lo reflejan.
Además, actualizá `test_agent_cannot_place_orders` si cambia el conjunto de tools con escritura.

## 6. Eval (`evals/golden.json`)
Agregá al menos un caso que requiera la tool (`"tools_any": ["nueva_tool"]`) y corré la
skill `run-evals` para confirmar que el modelo real la usa cuando corresponde.

## 7. UI de observabilidad
Agregá una etiqueta legible en `frontend/src/components/TraceView.tsx` (`TOOL_LABEL`).
