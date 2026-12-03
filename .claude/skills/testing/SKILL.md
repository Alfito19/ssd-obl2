---
name: testing
description: Cómo escribir y correr tests del backend de MercaNova (pytest + Postgres de test + dobles del LLM, embeddings y voz). Usala al agregar o modificar lógica de negocio, endpoints o el agente, y antes de dar una tarea por terminada.
---

# Skill: testing del backend

## Principios
1. **Todo cambio de lógica lleva test.** Un service, endpoint o tool nuevos sin test no está terminado.
2. **Los tests nunca llaman servicios externos.** Gemini, embeddings y Whisper se reemplazan por dobles:
   - LLM → `tests/fake_llm.py::FakeLLM` (respuestas guionadas)
   - Embeddings → `FakeEmbedder` en `tests/conftest.py` (bolsa de palabras determinística)
   - Voz → `set_transcriber(FakeTranscriber())` (ver `tests/test_voice.py`)
3. **Base real, aislada.** Los tests corren contra Postgres en la base `<db>_test`, que `conftest.py` recrea vacía en cada corrida e importa el dataset. Nunca tocan la base de la app.
4. **No hardcodear ids de productos.** Usá los helpers de `tests/helpers.py` (`product_with_stock`, `product_without_stock`, `inactive_product`, `new_session`). Si un test modifica stock, usá `skip=` para tomar un producto distinto al de otros tests.
5. **Probar el comportamiento, no la implementación.** Verificá el resultado observable: respuesta HTTP, estado de la base (stock, carrito, órdenes) o lo que el agente le mandó al modelo.

## Procedimiento
1. Identificá qué capa cambió:
   - `services/` → test de integración vía API (`TestClient(app)`) o llamando al service con la fixture `db`.
   - `agent/` → test con `FakeLLM` en `tests/test_agent.py`.
   - `api/` → test del endpoint: status code, formato de error `{error, message, details}`.
2. Cubrí siempre: el caso feliz, al menos un caso límite (sin stock, inexistente, inválido) y que **el estado quede consistente después de un error** (nada a medias).
3. Para el agente, guioná el LLM:
   ```python
   llm = FakeLLM([
       [("search_products", {"query": "monitor"})],          # paso 1: tool call
       lambda contents: [respond("ok", "products", [...])],  # paso 2: decide según resultados
   ])
   reply = run_turn(db, session_id, "mensaje", llm=llm)
   ```
   `last_tool_results(contents)` devuelve lo que el agente le pasó al modelo en el último paso.
4. Corré la suite completa:
   ```bash
   docker compose exec backend pytest -q
   ```
   Si cambiaste dependencias o el Dockerfile: `docker compose up --build -d backend` antes.
5. Si tocaste el prompt o las tools, **además** corré las evals (skill `run-evals`): los tests verifican el harness, las evals verifican el comportamiento del modelo real.

## Checklist antes de cerrar
- [ ] `pytest` pasa completo (no solo el archivo nuevo).
- [ ] El test falla si se revierte el cambio (probalo una vez).
- [ ] Los asserts verifican el mensaje o código de error específico, no solo que "falló".
      (Lección del proyecto: un test de voz pasaba aunque el decodificador estaba roto, porque
      solo chequeaba que se lanzara *algún* error.)
