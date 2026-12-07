# MercaNova · AI Shopping Assistant

E-commerce de tecnología con **Nova**, un asistente de IA. Describís lo que necesitás en lenguaje natural
(texto o voz), Nova recomienda y compara productos explicando por qué, y completás una compra ficticia.

> **¿Primera vez?** Seguí la [guía de arranque paso a paso](GUIA_ARRANQUE.md): requisitos, API key, cómo
> comprobar que funciona, recorrido de prueba y solución de problemas.

## Requisitos
- Docker y Docker Compose
- Una API key de Google Gemini (gratuita): https://aistudio.google.com/apikey

## Levantarlo
```bash
cp .env.example .env        # completar GEMINI_API_KEY
docker compose up --build
```
| | URL |
|---|---|
| Aplicación | http://localhost:8080 |
| API (Swagger) | http://localhost:8000/docs |

La primera vez tarda unos minutos: construye las imágenes, descarga el modelo de voz, importa el dataset y
genera el índice semántico (embeddings). Las siguientes veces arranca en segundos.

Sin `GEMINI_API_KEY` la app funciona igual (catálogo, búsqueda por palabras, carrito, compra), pero el
asistente responde que no está disponible.

## Variables de entorno
| Variable | Default | Descripción |
|---|---|---|
| `GEMINI_API_KEY` | (vacío) | Key de Google AI Studio |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Modelo del asistente |
| `LLM_THINKING_LEVEL` | `minimal` | `minimal` / `low` / `medium` / `high` |
| `EMBEDDING_MODEL` | `gemini-embedding-2` | Modelo de embeddings (búsqueda semántica) |
| `WHISPER_MODEL` | `base` | Modelo de voz local: `tiny` / `base` / `small` (requiere rebuild) |
| `WHISPER_LANGUAGE` | `es` | Idioma de la voz (vacío = autodetección) |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `mercanova` | Base de datos |

## Tests y evals
```bash
docker compose exec backend pytest -q                    # 78 tests, no usan servicios externos
docker compose exec backend python -m evals.run_evals    # evals contra el LLM real
```

## Reiniciar los datos
```bash
docker compose down -v && docker compose up --build
```

Reglas del proyecto para coding agents: [AGENTS.md](AGENTS.md). Skills: [.claude/skills/](.claude/skills/).

## Documentación formal de la entrega del Obligatorio 2 - IA de Juan Barberousse (295419) y Alfonso Saizar (306859)
[Obligatorio 2 Barberousse - Saizar.pdf](https://github.com/user-attachments/files/36000867/Obligatorio.2.Barberousse.-.Saizar.pdf)
