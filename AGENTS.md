# AGENTS.md: reglas del proyecto MercaNova

Instrucciones para cualquier Coding Agent (Claude Code, Codex, Cursor…) que trabaje en este repo.
Leelo completo antes de cambiar código. Los procedimientos reutilizables están como **Skills** en
`.claude/skills/` (ver al final).

## Qué es el proyecto
Prototipo de e-commerce de tecnología con asistente de IA ("Nova"), caso MercaNova, Obligatorio 2 de la
materia SSD (ORT). El usuario pide en lenguaje natural, por texto o voz, y el asistente encuentra,
recomienda y compara productos y ayuda a armar el carrito. La compra es ficticia y la confirma siempre
el usuario.

## Stack
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0 (ORM), Pydantic v2, pytest
- **Base de datos:** PostgreSQL 16 + pgvector
- **IA:** Google Gemini (LLM con function calling + embeddings), faster-whisper local (voz a texto)
- **Frontend:** React 19 + TypeScript + Vite, Tailwind CSS v4, TanStack Query, React Router
- **Infraestructura:** Docker Compose (`db`, `backend`, `frontend` con nginx)

## Estructura
```
backend/
  app/
    core/       configuración (env vars)
    db/         modelos ORM, sesión, init + importación del dataset
    services/   lógica de negocio: catálogo, búsqueda (híbrida), embeddings, carrito, checkout, órdenes, voz
    agent/      asistente: llm (cliente), tools, prompts, guardrails, agent (loop + estado + trazas)
    api/        routers FastAPI (sin lógica de negocio)
    schemas.py  contratos Pydantic (API y resultados de tools)
  data/         dataset de la cátedra (se importa al arrancar si la base está vacía)
  tests/        pytest (base de test aislada + dobles del LLM, embeddings y voz)
  evals/        golden dataset + runner de evals contra el LLM real
  scripts/      utilidades (comparación de modelos)
frontend/src/
  lib/          cliente de API y tipos (espejo de schemas.py), formato
  context/      estado global: UI, chat, comparación
  components/   UI reutilizable (panel del asistente, carrito, tarjetas…)
  pages/        pantallas
.claude/skills/ skills del coding agent
```

## Reglas de arquitectura
1. **Las capas van en una sola dirección:** `api → services → db`. El agente (`agent/`) usa `services/` y **nunca** accede a la base directamente.
2. **El LLM no es la fuente de verdad.** Precio, stock y datos de producto salen siempre de la base, a través de tools o services. El front muestra datos de la base, no texto inventado por el modelo.
3. **La confirmación de compra no es una tool del agente.** Solo la ejecuta el usuario desde la UI (human in the loop). Las tools con escritura se limitan al carrito.
4. **El checkout es atómico:** bloquea inventario, valida stock, lo descuenta y crea la orden en una sola transacción, con idempotencia.
5. **Los secretos van solo en variables de entorno.** Nunca se commitea `.env`. Toda variable nueva se agrega a `.env.example` y a `core/config.py`.
6. **Los errores previsibles** (sin stock, producto inexistente, LLM caído) devuelven respuestas claras (`{error, message, details}`) y no dejan el estado inconsistente.
7. **Los tests no llaman servicios externos.** El comportamiento del modelo real se mide con evals, no con tests.

## Convenciones
- El código va en inglés (nombres de variables y funciones). Los textos que ve el usuario, los comentarios y la documentación van en español.
- Type hints en todo el backend. Los schemas Pydantic van separados de los modelos ORM.
- Funciones chicas. Los services reciben la `Session` como parámetro.
- Los tipos del front (`frontend/src/lib/types.ts`) reflejan `backend/app/schemas.py`: si cambia uno, cambia el otro.
- No se agregan dependencias sin justificarlas.

## Comandos
```bash
docker compose up --build                          # levanta todo (app en :8080, API en :8000/docs)
docker compose exec backend pytest -q              # tests (base aparte: mercanova_test)
docker compose exec backend python -m evals.run_evals   # evals contra Gemini real (~2 min)
cd frontend && npm run dev                         # front en modo desarrollo (proxy /api → :8000)
cd frontend && npm run build                       # chequeo de tipos + build
docker compose down -v                             # borra la base (se reimporta al levantar)
```

## Antes de dar una tarea por terminada
- [ ] Los tests pasan y hay tests nuevos para la lógica nueva (skill `testing`).
- [ ] El front compila (`npm run build`) si se tocó el front.
- [ ] Si cambió el prompt, las tools o la búsqueda: evals corridas (skill `run-evals`).
- [ ] Revisión del diff con la skill `code-review`: ninguna regla de arquitectura rota.
- [ ] El diff es revisable: solo toca lo necesario para la tarea.

## Skills disponibles
| Skill | Para qué |
|---|---|
| `testing` | Escribir y correr tests (dobles del LLM, base de test, helpers) |
| `code-review` | Checklist de revisión: arquitectura, consistencia, riesgos de IA |
| `add-agent-tool` | Agregar una capacidad al asistente de forma segura |
| `run-evals` | Correr e interpretar evals; agregar casos al golden dataset |
