# Contratos de API (v1)

**Documento:** `docs/api/contratos-api.md`
**Versión:** 1.2
**Fase:** 0/1/2

Esta sección documenta los contratos de las Fases 1 y 2 (infraestructura Multi-DB,
núcleo de Historias, conversaciones, mensajes y detección híbrida). Los contratos de
fases posteriores se añaden aquí al implementarse.

---

## 1. Convenciones

| Aspecto | Regla |
| --- | --- |
| Prefijo | `/api/v1` |
| Formato | JSON (`application/json`), UTF-8 |
| Identificadores | UUID v4 como cadena |
| Fechas | ISO-8601 en UTC (`2026-11-29T10:00:00Z`) |
| Paginación | `?limit=1..200&offset=0`; respuesta `{ "items": [], "total": 0, "limit": 50, "offset": 0 }` |
| Orden | Parámetro `sort` con prefijo `-` para descendente |
| Idempotencia | Cabecera `Idempotency-Key` obligatoria en `POST` que crean recursos con efectos externos |
| Correlación | Cabecera `X-Request-Id` en toda respuesta (se genera si no se envía) |
| Autenticación | `Authorization: Bearer <token>` (token de propietario local) |
| Confirmación destructiva | `DELETE` y cambios de estado críticos requieren `?confirm=true` o campo `confirm` en el cuerpo |

## 2. Formato de error

Todas las respuestas de error comparten estructura:

```json
{
  "error": {
    "code": "NODE_UNAVAILABLE",
    "message": "El nodo indicado no está disponible",
    "details": { "node_id": "…", "state": "offline" },
    "request_id": "…"
  }
}
```

### Códigos

| HTTP | Código | Significado |
| --- | --- | --- |
| 400 | `VALIDATION_ERROR` | Entrada inválida; `details.fields` detalla los campos |
| 400 | `INVALID_STATE_TRANSITION` | Transición de estado no permitida |
| 401 | `UNAUTHENTICATED` | Token ausente o inválido |
| 403 | `FORBIDDEN` | Operación no permitida |
| 404 | `NOT_FOUND` | Recurso inexistente |
| 409 | `VERSION_CONFLICT` | Versión esperada distinta de la actual |
| 409 | `DUPLICATE_RESOURCE` | Violación de unicidad (por ejemplo, nombre de nodo duplicado) |
| 409 | `CONFIRMATION_REQUIRED` | Operación destructiva sin confirmación |
| 422 | `NODE_VALIDATION_FAILED` | El nodo no supera las comprobaciones de conexión/permisos/compatibilidad |
| 502 | `NODE_CONNECTION_ERROR` | Error de conexión con el nodo de almacenamiento |
| 503 | `NODE_UNAVAILABLE` | Nodo no disponible para la operación solicitada |
| 503 | `NO_NODE_AVAILABLE` | No hay nodo activo con capacidad para asignar |
| 503 | `CONTROL_DB_UNAVAILABLE` | La Control Database no responde |
| 507 | `NODE_CAPACITY_EXCEEDED` | El nodo alcanzó su capacidad |
| 503 | `MODEL_NOT_CONFIGURED` | No hay ningún modelo de IA activo configurado |
| 503 | `MODEL_UNAVAILABLE` | El modelo o su conexión no están disponibles |
| 504 | `MODEL_TIMEOUT` | El proveedor de IA no respondió a tiempo |
| 502 | `MODEL_REQUEST_FAILED` | El proveedor del modelo devolvió un error |
| 502 | `MODEL_AUTH_ERROR` | El proveedor rechazó la credencial configurada |
| 403 | `REMOTE_CONSENT_REQUIRED` | Falta autorización explícita para enviar a un proveedor remoto |
| 403 | `REMOTE_DISABLED` | Las conexiones a proveedores remotos están desactivadas |
| 413 | `PAYLOAD_TOO_LARGE` | El cuerpo de la solicitud supera `OPENBUM_MAX_REQUEST_BODY_BYTES` |
| 429 | `QUOTA_EXCEEDED` | La cuenta agotó su cuota de uso del periodo (Fase 12) |
| 500 | `INTERNAL_ERROR` | Error inesperado (sin trazas internas) |

## 3. Sistema

### `GET /api/v1/health`
Latidos y versión.
```json
{ "status": "ok", "version": "0.1.0", "time": "2026-11-29T10:00:00Z" }
```

### `GET /api/v1/health/ready`
Comprueba dependencias esenciales (Control Database).
```json
{ "status": "ready", "checks": { "control_db": { "ok": true, "latency_ms": 4 } } }
```
Devuelve `503` con `CONTROL_DB_UNAVAILABLE` si falla.

### `GET /api/v1/health/nodes`
Resumen del estado de todos los nodos.
```json
{
  "nodes": [
    { "id": "…", "name": "node-1", "state": "active", "reachable": true, "latency_ms": 6, "stories_count": 2 }
  ]
}
```

## 4. Nodos de almacenamiento

### `GET /api/v1/nodes`
Lista nodos. Filtros: `state`, `provider`. Nunca devuelve credenciales.

```json
{
  "items": [
    {
      "id": "3f1c…",
      "name": "node-1",
      "provider": "postgres",
      "service_type": "self_hosted",
      "host": "127.0.0.1",
      "port": 55432,
      "database_name": "openbum_node_1",
      "username": "openbum",
      "ssl_mode": "prefer",
      "state": "active",
      "priority": 100,
      "max_connections": 20,
      "pool_size": 5,
      "capacity_bytes": null,
      "used_bytes": null,
      "available_bytes": null,
      "stories_count": 0,
      "capacity_warning_percent": 85,
      "last_check_at": "2026-11-29T10:00:00Z",
      "schema_version": "node_0001",
      "migration_state": "up_to_date",
      "has_credentials": true,
      "created_at": "…",
      "updated_at": "…"
    }
  ],
  "total": 1, "limit": 50, "offset": 0
}
```

### `POST /api/v1/nodes`
Registra un nodo. Requiere `Idempotency-Key`. El nodo entra en `pending_setup`.

Cuerpo:
```json
{
  "name": "node-1",
  "provider": "postgres",
  "service_type": "self_hosted",
  "host": "127.0.0.1",
  "port": 55432,
  "database_name": "openbum_node_1",
  "username": "openbum",
  "password": "secreto",
  "ssl_mode": "prefer",
  "connection_params": {},
  "priority": 100,
  "max_connections": 20,
  "pool_size": 5,
  "capacity_bytes": null,
  "capacity_warning_percent": 85
}
```
Respuesta `201` con el nodo creado. `409 DUPLICATE_RESOURCE` si el nombre existe.

### `GET /api/v1/nodes/{node_id}` · `PATCH /api/v1/nodes/{node_id}`
Consulta y edición de configuración. En `PATCH`, el campo `password` es opcional; si se
omite, la credencial se conserva. Editar host/puerto/usuario/contraseña de un nodo
`active` lo devuelve a `pending_setup` y exige nueva verificación.

### `POST /api/v1/nodes/{node_id}/test`
Comprueba conectividad, permisos y compatibilidad, sin modificar el esquema.
```json
{
  "ok": true,
  "latency_ms": 8,
  "server_version": "16.4",
  "capabilities": { "can_create_schema": true, "can_read_write": true },
  "error": null
}
```
`ok: false` se devuelve con `200` y `error` poblado, o `502` si no hay conexión.

### `POST /api/v1/nodes/{node_id}/setup`
Inicializa el esquema del nodo (migraciones `node`). Verifica antes conectividad y
permisos. Si todo es correcto, pasa el nodo a `active`.
```json
{
  "node_id": "…",
  "state": "active",
  "schema_version": "node_0001",
  "applied_revisions": ["node_0001"],
  "already_up_to_date": false
}
```

### `POST /api/v1/nodes/{node_id}/state`
Cambia el estado del nodo.
```json
{ "state": "maintenance", "reason": "mantenimiento programado", "confirm": true }
```
Transiciones permitidas desde `active`: `readonly`, `maintenance`, `offline`, `full`.
Desde `pending_setup` solo `active` (si el setup ya se completó) o `error`. Desde
`offline`/`maintenance`/`readonly`: `active` (si las comprobaciones siguen pasando).

### `POST /api/v1/nodes/{node_id}/check`
Ejecuta una comprobación de salud, la persiste en `node_health_checks` y actualiza
`state`/`last_check_at` según el resultado.

### `GET /api/v1/nodes/{node_id}/health-checks`
Historial de comprobaciones (paginado).

### `GET /api/v1/nodes/{node_id}/metrics`
Capacidad y uso cuando sean medibles.

### `GET /api/v1/nodes/{node_id}/stories`
Historias asignadas a ese nodo (metadatos del catálogo).

### `DELETE /api/v1/nodes/{node_id}?confirm=true`
Elimina un nodo **solo** si no tiene Historias asignadas. Si las tiene, devuelve
`409` con el recuento y exige reasignarlas antes.

## 5. Enrutamiento y asignación

### `GET /api/v1/routing/config` · `PATCH /api/v1/routing/config`
```json
{
  "active_policy": "capacity_balanced",
  "capacity_warning_percent": 85,
  "auto_assign_enabled": true,
  "policy_params": {}
}
```

### `POST /api/v1/routing/preview`
Calcula a qué nodo se asignaría una Historia y por qué, sin crearla.
```json
{ "capacity_bytes": null, "preferred_node_id": null }
```
Respuesta:
```json
{ "selected_node_id": "…", "policy": "capacity_balanced", "reason": "mayor capacidad disponible (2/2 nodos evaluados)", "candidates": [ { "node_id": "…", "score": 0.98, "eligible": true } ] }
```

### `GET /api/v1/assignments` · `GET /api/v1/assignments/{story_id}`
```json
{ "story_id": "…", "node_id": "…", "placement_policy": "capacity_balanced", "placement_reason": "…", "assigned_at": "…", "updated_at": "…" }
```

> `POST /api/v1/assignments/{story_id}/reassign` (migración de Historia entre nodos)
> corresponde a la Fase 10 y queda documentado en el roadmap.

## 6. Historias

### `GET /api/v1/stories`
Filtros: `status` (`active`, `archived`), `node_id`, `q` (título), `limit`, `offset`.

### `POST /api/v1/stories`
Requiere `Idempotency-Key`. Crea el catálogo, resuelve la asignación y persiste la
Historia en el nodo elegido (operación de un solo nodo → atómica en el nodo, con
registro en biblioteca de control).

```json
{ "title": "Mi AU", "description": "…", "language": "es", "node_id": null }
```
`node_id` nulo activa la política de asignación. Respuesta `201`:
```json
{
  "story": {
    "id": "…", "title": "Mi AU", "description": "…", "language": "es",
    "status": "active", "version": 1,
    "created_at": "…", "updated_at": "…", "archived_at": null
  },
  "assignment": { "node_id": "…", "placement_policy": "capacity_balanced", "placement_reason": "…" },
  "persistence": { "confirmed": true, "node_id": "…" }
}
```
Si el nodo falla antes de confirmar, la respuesta es `503 NODE_UNAVAILABLE` y **no** se
crea la Historia (no se declara guardada sin confirmación).

### `GET /api/v1/stories/{story_id}` · `PATCH /api/v1/stories/{story_id}`
`PATCH` requiere `version`; en caso de discrepancia devuelve `409 VERSION_CONFLICT`
con `details.current_version`.

### `POST /api/v1/stories/{story_id}/archive` · `POST /api/v1/stories/{story_id}/restore`
Cambio de estado con marca temporal; reversible.

### `DELETE /api/v1/stories/{story_id}?confirm=true`
Eliminación con confirmación explícita; indica qué se elimina y qué permanece en
backups.

### `GET /api/v1/stories/active` · `PUT /api/v1/stories/active`
Historia activa de la aplicación (contexto por defecto para la detección y la
escritura). El cuerpo de `PUT` es `{ "story_id": "…" }`; `story_id` nulo la despeja.
`404 NOT_FOUND` si la Historia no existe.
```json
{ "active_story_id": "…" }
```

### `GET /api/v1/stories/{story_id}/settings` · `PATCH /api/v1/stories/{story_id}/settings`
Configuración del AU de una Historia (`story_settings`). El `PATCH` es parcial: cada
bloque (`general_instructions`, `writing_preferences`, `ai_config`) es un mapa
clave/valor y `null` no modifica el bloque existente.
```json
{
  "story_id": "…",
  "general_instructions": { "tono": "melancólico" },
  "writing_preferences": { "longitud": "media" },
  "ai_config": {},
  "updated_at": "…",
  "persistence": { "confirmed": true, "node_id": "…" }
}
```

## 7. Ajustes

### `GET /api/v1/settings` · `PATCH /api/v1/settings`
Pares clave/valor de configuración de aplicación (`app_settings`).

## 8. Trazabilidad de persistencia

Toda respuesta que crea o modifica datos narrativos incluye un bloque
`persistence: { "confirmed": true, "node_id": "…" }`. El frontend **solo** marca
«guardado» cuando `persistence.confirmed` es `true`. Estados posibles en la interfaz:
guardado confirmado, guardado pendiente (operación en `pending_operations`), error de
guardado y conexión interrumpida.

## 9. Conversaciones, mensajes, actividad y detección

Las rutas de conversaciones y mensajes se anidan bajo la Historia
(`/stories/{story_id}/...`): el contenido narrativo vive en el Storage Node de esa
Historia y el Storage Router necesita la Historia para resolver el nodo. Estas
operaciones tocan **un único nodo**, por lo que **no** requieren saga (ADR-0008) y
confirman la persistencia en la respuesta.

### 9.1. Conversaciones

#### `GET /api/v1/stories/{story_id}/conversations`
Filtros: `status` (`active`, `archived`), `q` (título), `sort` (por defecto
`-last_activity_at`), `limit`, `offset`. Devuelve `Page<ConversationRead>` con el
recuento de mensajes de cada conversación.

```json
{
  "id": "…", "story_id": "…", "title": "Primera escena", "purpose": "…",
  "status": "active", "summary": null, "summary_version": 0, "message_count": 0,
  "created_at": "…", "updated_at": "…", "last_activity_at": "…"
}
```

#### `POST /api/v1/stories/{story_id}/conversations`
Cuerpo: `{ "title": "…", "purpose": "…" }`. Respuesta `201` con
`{ "conversation": ConversationRead, "persistence": { … } }`.

#### `GET /api/v1/stories/{story_id}/conversations/{conversation_id}`
Devuelve `ConversationRead` con `message_count`.

#### `PATCH /api/v1/stories/{story_id}/conversations/{conversation_id}`
Cuerpo parcial: `title`, `purpose`. Devuelve `ConversationRead` más `persistence`.

#### `POST /api/v1/stories/{story_id}/conversations/{conversation_id}/archive` · `.../restore`
Cambio de estado reversible (`archived`/`active`); el historial se conserva. Devuelve
`ConversationRead`.

#### `DELETE /api/v1/stories/{story_id}/conversations/{conversation_id}?confirm=true`
Elimina la conversación y, en cascada, todos sus mensajes. `204`.

### 9.2. Mensajes

#### `GET /api/v1/stories/{story_id}/conversations/{conversation_id}/messages`
Parámetro `order` (`asc` por defecto, `desc`). Devuelve `Page<MessageRead>` en orden
estable por `sequence`.

#### `POST /api/v1/stories/{story_id}/conversations/{conversation_id}/messages`
Cuerpo:
```json
{ "role": "user", "content": "…", "state": "completed", "model_name": null, "metadata": {} }
```
`role` ∈ {`user`, `assistant`, `system`}; `state` ∈ {`pending`, `generating`,
`completed`, `error`, `cancelled`}. El mensaje recibe el siguiente `sequence` de la
conversación y actualiza `last_activity_at`. Respuesta `201`:
```json
{
  "message": {
    "id": "…", "conversation_id": "…", "story_id": "…", "role": "user",
    "content": "…", "state": "completed", "model_name": null, "metadata": {},
    "sequence": 3, "created_at": "…", "updated_at": "…"
  },
  "persistence": { "confirmed": true, "node_id": "…" }
}
```

#### `PATCH /api/v1/stories/{story_id}/conversations/{conversation_id}/messages/{message_id}`
Cuerpo parcial: `content`, `state`, `model_name`, `metadata`. Actualizar `state`
permite reflejar la generación progresiva (`generating`), los errores (`error`) y la
cancelación (`cancelled`). Devuelve `MessageRead` más `persistence`.

#### `DELETE /api/v1/stories/{story_id}/conversations/{conversation_id}/messages/{message_id}?confirm=true`
Elimina un mensaje concreto. `204`.

> `metadata` conserva metadatos técnicos necesarios (proveedor, modelo…) **sin
> secretos** (RF-03.3).

### 9.3. Actividad reciente

#### `GET /api/v1/stories/{story_id}/activity`
Conversaciones ordenadas por `last_activity_at` (más recientes primero).
`Page<ConversationActivityItem>`:
```json
{
  "conversation_id": "…", "conversation_title": "…", "status": "active",
  "message_count": 12, "last_activity_at": "…"
}
```

### 9.4. Detección híbrida y configuración sugerida

En la Fase 2 el análisis es **heurístico y local** (el AI Gateway llega en la Fase 3).
Nunca se presenta una inferencia como hecho: se devuelven indicios, motivos y la
procedencia (`explicit`/`inferred`) para que el usuario decida (RF-02.3/02.4).

#### `POST /api/v1/detection/analyze`
Cuerpo: `{ "text": "…", "active_story_id": "…" }`.
```json
{
  "recommended_action": "assign", "confidence": "medium", "active_story_id": "…",
  "candidates": [
    { "story_id": "…", "title": "…", "score": 0.72, "matched_indicators": ["fandom:…"], "basis": "explicit" }
  ],
  "indicators": { "au_markers": [], "fandom_mentions": [], "character_mentions": [] },
  "reasons": ["…"], "notes": ["…"]
}
```
`recommended_action` ∈ {`assign`, `ask`, `create_new`}; `confidence` ∈ {`high`,
`medium`, `low`}; `basis` ∈ {`explicit`, `inferred`}. La asignación siempre puede
corregirse manualmente.

#### `POST /api/v1/detection/config-proposal`
Cuerpo: `{ "text": "…", "story_id": "…" }`.
```json
{
  "explicit": {}, "inferred": {}, "suggested": {},
  "requires_approval": true, "notes": ["…"]
}
```
`requires_approval` es siempre `true`: nada se aplica automáticamente.

## 10. IA: conexiones, modelos y chat

El AI Gateway es la **única** capa que habla con los proveedores de IA (RF-08.1,
RF-08.2, NFR-10): ningún módulo funcional llama directamente a un SDK de proveedor.
Las **conexiones** y los **modelos** son infraestructura y viven en la Control
Database; el **chat** es contenido narrativo y persiste en el Storage Node de la
Historia. Las credenciales se guardan cifradas (ADR-0005) y **nunca** se devuelven.

### 10.1. Conexiones

#### `GET /api/v1/ai/connections`
Filtros: `is_local`, `enabled`, `limit`, `offset`, `sort`. Devuelve
`Page<ModelConnectionRead>`.

```json
{
  "id": "…", "name": "Ollama local", "provider": "ollama",
  "base_url": "http://127.0.0.1:11434", "is_local": true, "enabled": true,
  "remote_consent_granted": false, "has_api_key": false,
  "default_params": {}, "created_at": "…", "updated_at": "…"
}
```
`has_api_key` indica solo **si** hay una credencial guardada; su valor nunca se
expone.

#### `POST /api/v1/ai/connections`
Requiere `Idempotency-Key`. Cuerpo:
```json
{
  "name": "…", "provider": "openai_compatible", "base_url": "https://…",
  "api_key": "…", "is_local": false, "enabled": true, "default_params": {}
}
```
Proveedores admitidos (`provider`): `openai_compatible`, `ollama`. Respuesta `201`
con `ModelConnectionRead`.

#### `GET /api/v1/ai/connections/{connection_id}` · `PATCH /api/v1/ai/connections/{connection_id}`
El `PATCH` acepta cuerpo parcial. `api_key` reemplaza la credencial; `clear_api_key:
true` la elimina. Devuelve `ModelConnectionRead`.

#### `POST /api/v1/ai/connections/{connection_id}/probe`
Comprueba conectividad, descubre modelos y sincroniza el registro.
```json
{
  "ok": true, "latency_ms": 42, "error_code": null, "error_message": null,
  "models": [ { "name": "llama3", "display_name": "llama3", "context_window": 4096, "capabilities": {} } ],
  "synced_models": 1
}
```

#### `POST /api/v1/ai/connections/{connection_id}/consent`
Cuerpo: `{ "granted": true }`. Registra o revoca la autorización explícita de
envío a un proveedor remoto (RF-08.5). Devuelve `ModelConnectionRead`.

#### `DELETE /api/v1/ai/connections/{connection_id}?confirm=true`
Elimina la conexión y, en cascada, sus modelos. `204`.

### 10.2. Modelos

#### `GET /api/v1/ai/models`
Filtros: `connection_id`, `enabled`, `is_local`. Devuelve `Page<ModelRead>`.

```json
{
  "id": "…", "connection_id": "…", "connection_name": "Ollama local",
  "provider": "ollama", "model_name": "llama3", "display_name": "Llama 3",
  "is_local": true, "context_window": 8192, "capabilities": {},
  "enabled": true, "last_status": "online", "last_seen_at": "…",
  "requires_consent": false, "created_at": "…", "updated_at": "…"
}
```
`last_status` ∈ {`unknown`, `online`, `offline`, `error`}. `requires_consent` es
`true` para modelos remotos sin autorización otorgada.

#### `GET /api/v1/ai/models/selectable`
Modelos activos de conexiones activas, listos para el chat. `Page<ModelRead>`.

#### `PATCH /api/v1/ai/models/{model_id}`
Cuerpo parcial: `display_name`, `context_window`, `capabilities`, `enabled`. Solo se
registran capacidades y contexto **confirmados** por el proveedor (RF-08.3). Devuelve
`ModelRead`.

### 10.3. Chat

#### `POST /api/v1/ai/chat`
Cuerpo:
```json
{
  "story_id": "…", "conversation_id": "…", "content": "…",
  "model_id": "…", "system_prompt": null, "temperature": null,
  "max_tokens": null, "history_limit": 50
}
```
`model_id` es opcional: sin él se usa el primer modelo activo. El mensaje del usuario
se persiste **antes** de generar; la respuesta del modelo se guarda como mensaje del
asistente con `model_name` y metadatos técnicos (proveedor, modelo, uso de tokens),
**sin secretos** (RF-03.3). Solo se envía el historial pertinente recortado a la
ventana de contexto; **nunca** la Historia completa (RF-08.5). Respuesta `200`:
```json
{
  "user_message": { "…": "MessageRead" },
  "assistant_message": { "…": "MessageRead" },
  "model": { "id": "…", "model_name": "llama3", "display_name": "Llama 3", "provider": "ollama", "is_local": true },
  "usage": { "prompt_tokens": 120, "completion_tokens": 48, "total_tokens": 168 }
}
```
`usage` puede ser `null` si el proveedor no lo reporta. Si el modelo no está
disponible, el error se devuelve normalizado y el mensaje del usuario permanece
guardado. Antes del primer envío a un proveedor remoto se exige consentimiento
(`REMOTE_CONSENT_REQUIRED`); si las conexiones remotas están desactivadas se devuelve
`REMOTE_DISABLED`.

## 11. Cuentas y sesiones

Identidad por usuario (Fase 12, ADR-0022). El registro y la recuperación no exigen
credencial previa; el resto sí. Las contraseñas solo viajan en la solicitud (nunca se
devuelven) y los tokens son opacos: se entregan una sola vez y en la base solo se guarda
su hash.

### `POST /api/v1/auth/register`
Crea una cuenta y abre su primera sesión. Cuerpo:
```json
{ "email": "ana@example.com", "password": "…", "display_name": "Ana" }
```
`display_name` es opcional. Respuesta `201` (**`SessionRead`**):
```json
{
  "token": "…", "token_type": "Bearer", "expires_in_hours": 720,
  "account": {
    "id": "…", "email": "ana@example.com", "display_name": "Ana",
    "is_admin": false, "is_active": true,
    "created_at": "2026-12-27T10:00:00Z", "last_login_at": "2026-12-27T10:00:00Z"
  }
}
```
Contraseña corta → `400 VALIDATION_ERROR`; correo ya registrado → `409 DUPLICATE_RESOURCE`;
registro desactivado (`OPENBUM_ACCOUNTS_ENABLED=false`) → `403 FORBIDDEN`.

### `POST /api/v1/auth/login`
Valida credenciales y devuelve un `SessionRead` (`200`). Cuerpo:
```json
{ "email": "ana@example.com", "password": "…" }
```
Credenciales inválidas → `401 UNAUTHENTICATED` (sin distinguir correo inexistente de
contraseña incorrecta); cuenta desactivada → `403 FORBIDDEN`.

### `POST /api/v1/auth/logout`
Revoca la sesión del token presentado. Idempotente. Respuesta `200`:
```json
{ "status": "ok" }
```

### `GET /api/v1/auth/me`
Devuelve la cuenta de la sesión activa (**`AccountRead`**). Con el token de propietario
(ADR-0010, sin cuenta asociada) devuelve una vista de administración (`display_name`
`"Propietario"`, `is_admin: true`, sin correo ni fechas). Token inválido o caducado →
`401 UNAUTHENTICATED`.

### `POST /api/v1/auth/password-reset/request`
Solicita un enlace de recuperación. Cuerpo:
```json
{ "email": "ana@example.com" }
```
Respuesta `200 { "status": "ok" }` **siempre**, exista o no la cuenta (no revela el
estado). El enlace (`{OPENBUM_FRONTEND_BASE_URL}/recuperar?token=…`) se envía por SMTP;
sin SMTP configurado, se registra en el log (solo desarrollo).

### `POST /api/v1/auth/password-reset/confirm`
Restablece la contraseña con un token de recuperación válido. Cuerpo:
```json
{ "token": "…", "new_password": "…" }
```
Respuesta `200 { "status": "ok" }`. El token es de **un solo uso** y caduca según
`OPENBUM_AUTH_RESET_TOKEN_TTL_MINUTES`. Token inválido, usado o caducado → `401
UNAUTHENTICATED`; contraseña corta → `400 VALIDATION_ERROR`.

### Cuotas de uso
Las operaciones facturables del AI Gateway (`POST /api/v1/ai/chat`, `POST
/api/v1/ai/orchestrate` y `POST /api/v1/ai/tools/run`) cuentan contra la cuota de la
cuenta activa cuando `OPENBUM_QUOTA_ENABLED=true`. Al superar
`OPENBUM_QUOTA_AI_REQUESTS_PER_PERIOD` en el mes natural responden `429 QUOTA_EXCEEDED`
con `details.metric`, `details.period` y `details.limit`. Las peticiones sin cuenta
(token de propietario o modo abierto local) no consumen cuota.

### Aislamiento por cuenta
Una sesión de cuenta solo ve sus propias Historias: el listado del catálogo filtra por
cuenta y una Historia de otra cuenta responde `404 NOT_FOUND`. El token de propietario y
el modo abierto local (sin credencial y sin `OPENBUM_OWNER_TOKEN`) no filtran.
