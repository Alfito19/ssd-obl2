# Guía de arranque: MercaNova desde cero

Paso a paso para levantar el proyecto en una computadora nueva, comprobar que funciona y recorrer la demo.
Tiempo estimado: **15–20 minutos** la primera vez (casi todo es descarga).

---

## 1. Requisitos (una sola vez por computadora)

| Qué | Para qué | Cómo comprobarlo |
|---|---|---|
| **Git** | Clonar el repositorio | `git --version` |
| **Docker Desktop** (Windows / Mac) o Docker Engine + Compose v2.24 o superior (Linux) | Levantar todo | `docker compose version` |
| ~6 GB libres en disco y 4 GB de RAM para Docker | Imágenes + modelo de voz | — |
| Navegador **Chrome, Edge o Firefox** actualizado | Usar la app (el micrófono necesita permiso) | — |
| Una **API key de Google Gemini** (gratis) | El asistente y la búsqueda semántica | Ver paso 2 |

> **Windows:** al instalar Docker Desktop dejá activado *"Use WSL 2"*. Después de instalarlo, **abrilo** y
> esperá a que el ícono de la ballena diga *"Engine running"*. Si Docker Desktop no está abierto, nada funciona.

No hace falta instalar Python, Node ni Postgres: todo corre dentro de Docker.

---

## 2. Conseguir la API key de Gemini (2 minutos)

1. Entrá a **https://aistudio.google.com/apikey** con una cuenta de Google.
2. *Create API key*. Copiala (empieza con `AIza…`).
3. No hace falta elegir modelo ni activar facturación: la capa gratuita alcanza. El modelo se configura en el
   proyecto.
4. *(Recomendado)* En Google Cloud Console → *Credenciales* → tu key → *Restricciones de API*: permitir solo
   **Generative Language API**.

> Sin key la app **igual funciona** (catálogo, búsqueda por palabras, carrito, compra). Lo único que no anda es el
> asistente Nova y la búsqueda por significado.

---

## 3. Descargar y configurar

```bash
git clone <URL_DEL_REPO> mercanova
cd mercanova
```

Crear el archivo de configuración a partir del ejemplo:

```bash
# Mac / Linux / Git Bash
cp .env.example .env
```
```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

Abrí `.env` con cualquier editor y pegá tu key:
```
GEMINI_API_KEY=AIza...tu_key...
```
El resto de los valores ya vienen bien. `.env` **no se sube a git**: es solo tuyo.

---

## 4. Levantar todo

```bash
docker compose up --build
```

La primera vez tarda (**5–10 minutos**) porque:
1. Descarga las imágenes base (Postgres, Python, Node, nginx).
2. Instala dependencias y **descarga el modelo de voz** (~140 MB).
3. Al arrancar el backend, **importa el dataset** (360 productos) y **genera el índice semántico** (embeddings
   de los 360 productos con Gemini).

Está listo cuando en el log aparecen estas líneas:
```
backend-1  | INFO app.db.seed: Dataset importado: {... 'products': 360, ...}
backend-1  | INFO app.services.embeddings: Índice semántico: 360 productos embebidos
backend-1  | INFO:     Uvicorn running on http://0.0.0.0:8000
```

> Tip: con `docker compose up --build -d` queda corriendo en segundo plano. Para ver los logs:
> `docker compose logs -f backend`.

Las siguientes veces: `docker compose up -d` arranca en segundos (los datos quedan guardados).

---

## 5. Comprobar que funciona

| Prueba | Cómo | Resultado esperado |
|---|---|---|
| App | Abrir **http://localhost:8080** | Home de MercaNova con categorías y ofertas |
| API | Abrir **http://localhost:8000/docs** | Documentación interactiva (Swagger) |
| Salud | http://localhost:8080/api/health | `{"status":"ok",...}` |
| Tests | `docker compose exec backend pytest -q` | `78 passed` (no usan internet ni la key) |
| Evals *(opcional, ~2 min, usa la key)* | `docker compose exec backend python -m evals.run_evals` | Tabla de métricas |

---

## 6. Recorrido de prueba (5 minutos)

1. **Consulta escrita:** en la home escribí
   *"Necesito unos auriculares cómodos para trabajar y hacer videollamadas. No quiero gastar más de USD 200"*.
   Se abre Nova con 1 a 3 recomendaciones explicadas y tarjetas con precio y stock.
2. **Comparar:** en el chat, *"Compará los dos primeros"* → tabla comparativa.
3. **Voz:** tocá el 🎙️ (en el buscador o en el chat), aceptá el permiso del micrófono, decí
   *"Busco un monitor para programar, hasta 400 dólares"* y tocá de nuevo para terminar. El texto transcripto se
   envía solo.
4. **Pedido vago:** *"Necesito una compu"* → Nova pregunta para qué y con qué presupuesto (con opciones para tocar).
5. **Ver cómo resolvió:** botón de actividad (〰) arriba del chat → qué herramientas usó, con qué datos y cuánto tardó.
6. **Carrito:** *"Agregá el primero al carrito"* → el contador del carrito se actualiza.
7. Abrí la **ficha** de ese producto y mirá el stock (*"Ver stock por local"*).
8. **Comprar:** Carrito → *Ir a pagar* → completar datos → *Revisar y confirmar* → modal → *Confirmar compra*.
9. **Efecto:** se muestra la orden `MN-ORD-…`. Volvé a la ficha del producto: **el stock bajó**. En *Mis compras*
   aparece la orden.

Casos límite para probar: preguntar por un producto agotado (por ejemplo *"¿Tienen stock del PixelForge Dock Max
12?"*), *"Tienen la PlayStation 5?"*, *"Pasame una receta de pizza"*, o agregar más unidades de las que hay.

---

## 7. Comandos útiles

| Acción | Comando |
|---|---|
| Detener | `docker compose down` |
| Detener y **borrar los datos** (se reimportan al volver a levantar) | `docker compose down -v` |
| Ver logs del backend | `docker compose logs -f backend` |
| Reconstruir después de cambiar código | `docker compose up --build -d` |
| Entrar a la base | `docker compose exec db psql -U mercanova` |
| Nueva conversación con Nova | Botón ↺ arriba del chat |

**La sesión es por navegador:** el carrito, el chat y las órdenes se asocian a un identificador guardado en el
navegador (no hay login). Otro navegador o una ventana de incógnito = otro "usuario".

---

## 8. Problemas frecuentes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `error during connect … dockerDesktopLinuxEngine` o `Cannot connect to the Docker daemon` | Docker Desktop cerrado | Abrir Docker Desktop y esperar a *Engine running* |
| `port is already allocated` (8080 u 8000) | Otro programa usa ese puerto | Cerrarlo, o cambiar el puerto de la izquierda en `docker-compose.yml` (ej. `"8081:80"`) |
| Nova responde *"Ahora no puedo conectarme con el asistente"* | Falta la key, es inválida o se agotó la cuota gratuita | Revisar `GEMINI_API_KEY` en `.env` y reiniciar: `docker compose up -d --force-recreate backend` |
| En el log: `GEMINI_API_KEY no configurada: búsqueda semántica deshabilitada` | Se levantó sin key | Poner la key y reiniciar el backend: los embeddings se generan solos al arrancar |
| Cambié la key y no toma | El contenedor no se recreó | `docker compose up -d --force-recreate backend` |
| El micrófono no hace nada o dice *"Necesitamos permiso"* | Permiso bloqueado en el navegador | Ícono del candado en la barra de direcciones → permitir micrófono. Usar `http://localhost` (no la IP). |
| *"No escuché nada"* | Grabación muy corta o micrófono equivocado | Hablar 2–3 segundos; revisar el micrófono por defecto del sistema |
| El build falla descargando paquetes | Red o proxy | Reintentar `docker compose build --no-cache backend` |
| Algo quedó en un estado raro | — | `docker compose down -v && docker compose up --build` (empieza de cero) |
| Respuestas lentas (más de 15 s) | Cuota de la capa gratuita o red | Esperar un minuto; el sistema reintenta solo ante límites de uso |

---

## 9. Configuración opcional (`.env`)

| Variable | Default | Para qué |
|---|---|---|
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Modelo del asistente (más rápido). Más capaz pero más lento: `gemini-3.8-flash` con `LLM_THINKING_LEVEL=low` |
| `LLM_THINKING_LEVEL` | `minimal` | `minimal` / `low` / `medium` / `high` |
| `WHISPER_MODEL` | `base` | `small` transcribe mejor en español pero es más pesado. **Requiere** `docker compose up --build` |
| `WHISPER_LANGUAGE` | `es` | Vacío = detección automática del idioma |

Para el resto del proyecto (arquitectura, decisiones, reglas para coding agents) ver [README.md](README.md) y
[AGENTS.md](AGENTS.md).
