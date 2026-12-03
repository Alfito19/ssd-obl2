---
name: run-evals
description: Correr e interpretar las evals del asistente contra el LLM real (golden dataset en backend/evals). Usala después de cambiar el system prompt, las tools, el modelo o la búsqueda, y para agregar casos nuevos al golden dataset.
---

# Skill: evals del asistente

Los **tests** verifican el harness con un LLM falso (determinístico). Las **evals** verifican el
comportamiento del **modelo real**, que es variable: un caso puede pasar o fallar entre corridas.

## Cuándo correrlas
- Cambios en `app/agent/prompts.py`, `app/agent/tools.py`, `app/services/search.py`.
- Cambio de modelo (`LLM_MODEL`) o de nivel de thinking.
- Antes de grabar la demo o entregar.

## Cómo
```bash
docker compose exec backend python -m evals.run_evals                 # todos los casos
docker compose exec backend python -m evals.run_evals --only L01,D03  # algunos
docker compose exec backend python -m evals.run_evals --model gemini-3.8-flash:low   # comparar modelos
# Guardar los resultados en el repo (se generan dentro del contenedor):
docker compose cp backend:/app/evals/results/. backend/evals/results/
```
Tarda ~2 minutos (hay pausas para respetar el rate limit de la capa gratuita).

## Métricas
| Métrica | Pregunta | Cómo se mide |
|---|---|---|
| Task success | ¿Cumplió el objetivo? | Todos los criterios `expect` del caso |
| Tool accuracy | ¿Usó las tools correctas? | `tools_any` / `tools_none` / `status` |
| Grounding | ¿Todo lo que afirma está respaldado? | Ningún guardrail `ungrounded_products_removed` / `unverified_amounts` |
| Latencia / tokens | ¿Cuánto cuesta? | Trazas del agente |

## Interpretar un fallo
1. Mirá `evals/results/latest.md`: la respuesta del modelo y qué criterio falló.
2. Abrí la traza del caso (`agent_traces`, sesión `eval-<ID>-…`) para ver qué tools llamó y con
   qué argumentos. Desde la UI: botón de actividad en el panel de Nova.
3. Clasificá la causa:
   - **Harness/tools** (la tool no devolvía lo necesario) → arreglá el código, agregá un test.
     Ej. real: `search_products` filtraba agotados por defecto y el modelo concluía que un producto
     "no existía".
   - **Prompt** (regla ausente o ambigua) → ajustá el prompt.
   - **Criterio del caso mal definido** → corregí el caso, justificándolo.
4. Volvé a correr el caso (`--only`) y después **todos** (un arreglo puede romper otro caso).

## Agregar un caso
En `evals/golden.json`: `id` (R=real, D=difícil, L=límite), `turns` y `expect`. Usá
placeholders (`{oos_name}`, `{product_name}`…) en vez de ids fijos. Los criterios disponibles
están en `evaluate()` de `run_evals.py`.
