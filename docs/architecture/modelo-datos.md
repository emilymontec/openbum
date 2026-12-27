# Modelo de datos

**Documento:** `docs/architecture/modelo-datos.md`
**Versión:** 1.0
**Fase:** 0 — Preparación

---

## 1. Principios

1. **Dos residencias distintas.** La **Control Database** guarda metadatos de
   infraestructura y configuración de aplicación. Los **Storage Nodes** guardan datos
   narrativos.
2. **Aislamiento por `story_id`.** Toda entidad narrativa pertenece a una Historia; las
   consultas se filtran siempre por `story_id`.
3. **Identificadores generados en el backend** (UUID v4), nunca por la base de datos.
4. **Sin secretos en texto plano.** Las credenciales se almacenan cifradas
   (AES-256-GCM) en `storage_nodes` y `model_connections`.
5. **Nada se borra silenciosamente.** Archivado con marca temporal; borrado explícito
   con confirmación y verificación de dependencias.
6. **Procedencia y estado obligatorios** en toda entrada de memoria, dato de fandom y
   propuesta de IA.

## 2. Residencia de entidades

| Residencia | Entidades |
| --- | --- |
| Control Database | `owners`, `owner_sessions`, `password_reset_tokens`, `usage_counters`, `storage_nodes`, `node_health_checks`, `story_catalog`, `story_assignments`, `schema_versions`, `pending_operations`, `backup_records`, `sync_records`, `routing_config`, `app_settings`, `model_connections`, `model_registry`, `ai_profiles` (globales), `prompt_templates`, `audit_log` |
| Storage Node (narrativo) | `stories`, `story_settings`, `story_characters`, `story_relationships`, `story_fandoms`, `universe_rules`, `locations`, `timeline_events`, `conversations`, `messages`, `conversation_notes`, `books`, `chapters`, `scenes`, `text_versions`, `memory_entries`, `memory_sources`, `memory_links`, `memory_proposals`, `attachments`, `attachment_extractions`, `ai_sessions`, `prompt_sessions`, `prompt_versions`, `ai_profile_overrides` |
| Residencia por definir (Fase 5, ADR-0011) | `fandoms`, `fandom_sources`, `fandom_characters`, `fandom_relationships` |

> Las fichas base de fandom se comparten entre Historias; las **adaptaciones** viven
> siempre en el nodo de la Historia (`story_characters`, `story_relationships`).

> **Nota (Fase 8, ADR-0020):** la tabla de perfiles de escritura implementada se llama
> `ai_writing_profiles`, no `AI_PROFILES`, y no tiene columna `scope` ni `settings`
> genérico: solo guarda perfiles **globales**, con columnas de estilo explícitas
> (`tone`, `point_of_view`, `verb_tense`, `pacing`, `detail_level`, `dialogue_style`,
> `emotional_intensity`, `length_preference`). Un perfil por Historia es, en cambio, el
> JSONB `story_settings.writing_preferences` ya existente en el nodo narrativo. Ver
> ADR-0020 para la justificación completa de esta divergencia respecto al diagrama de
> abajo.

> **Nota (Fase 12, ADR-0022):** con el sistema de cuentas, `owners` deja de ser una fila
> de identidad única y pasa a ser la **cuenta** de usuario: gana `email` (único,
> normalizado a minúsculas), `password_hash` (*scrypt*, nunca en claro), `is_active`,
> `is_admin` y `last_login_at`. Se añaden tres tablas en la Control Database:
> `owner_sessions` (sesiones de token opaco; solo se guarda el hash SHA-256 del token,
> con `expires_at`, `user_agent`, `client_ip` y `revoked_at`),
> `password_reset_tokens` (enlaces de recuperación de un solo uso, con caducidad y
> `used_at`) y `usage_counters` (cuotas de uso por `owner_id`, `metric` y `period_key`,
> con `count` y unicidad `(owner_id, metric, period_key)`). El modo de propietario por
> token (ADR-0010) se representa como un principal con `owner_id` nulo y `is_admin`
> verdadero, sin fila en `owners`. Ver el diagrama de abajo.

## 3. Control Database — diagrama entidad-relación

```mermaid
erDiagram
    OWNERS ||--o{ STORY_CATALOG : "posee"
    OWNERS ||--o{ STORAGE_NODES : "registra"
    OWNERS ||--o{ OWNER_SESSIONS : "inicia"
    OWNERS ||--o{ PASSWORD_RESET_TOKENS : "solicita"
    OWNERS ||--o{ USAGE_COUNTERS : "acumula"

    STORAGE_NODES ||--o{ NODE_HEALTH_CHECKS : "genera"
    STORAGE_NODES ||--o{ SCHEMA_VERSIONS : "registra"
    STORAGE_NODES ||--o{ STORY_ASSIGNMENTS : "aloja"
    STORAGE_NODES ||--o{ BACKUP_RECORDS : "contiene"
    STORAGE_NODES ||--o{ PENDING_OPERATIONS : "afecta"

    STORY_CATALOG ||--o| STORY_ASSIGNMENTS : "ubicada_en"
    STORY_CATALOG ||--o{ STORY_ASSIGNMENT_HISTORY : "historial"
    STORY_CATALOG ||--o{ BACKUP_RECORDS : "respaldada"
    STORY_CATALOG ||--o{ SYNC_RECORDS : "sincronizada"

    OWNERS {
        uuid id PK
        text display_name
        text email
        text password_hash
        bool is_active
        bool is_admin
        timestamptz last_login_at
        bool is_default
        timestamptz created_at
        timestamptz updated_at
    }
    OWNER_SESSIONS {
        uuid id PK
        uuid owner_id FK
        text token_hash
        timestamptz expires_at
        text user_agent
        text client_ip
        timestamptz revoked_at
        timestamptz created_at
    }
    PASSWORD_RESET_TOKENS {
        uuid id PK
        uuid owner_id FK
        text token_hash
        timestamptz expires_at
        timestamptz used_at
        timestamptz created_at
    }
    USAGE_COUNTERS {
        uuid id PK
        uuid owner_id FK
        text metric
        text period_key
        int count
        timestamptz created_at
        timestamptz updated_at
    }
    STORAGE_NODES {
        uuid id PK
        text name
        text provider
        text service_type
        text host
        int port
        text database_name
        text username
        text password_encrypted
        text ssl_mode
        jsonb connection_params
        text state
        int priority
        int max_connections
        int pool_size
        bigint capacity_bytes
        bigint used_bytes
        bigint available_bytes
        int stories_count
        int capacity_warning_percent
        timestamptz last_check_at
        text schema_version
        text migration_state
        timestamptz created_at
        timestamptz updated_at
    }
    NODE_HEALTH_CHECKS {
        uuid id PK
        uuid node_id FK
        text status
        int latency_ms
        text error_code
        jsonb details
        timestamptz checked_at
    }
    STORY_CATALOG {
        uuid story_id PK
        uuid owner_id FK
        text title
        text status
        text language
        int word_count
        timestamptz created_at
        timestamptz updated_at
    }
    STORY_ASSIGNMENTS {
        uuid story_id PK
        uuid node_id FK
        text placement_policy
        text placement_reason
        timestamptz assigned_at
        timestamptz updated_at
    }
    STORY_ASSIGNMENT_HISTORY {
        uuid id PK
        uuid story_id FK
        uuid from_node_id
        uuid to_node_id
        text reason
        text state
        timestamptz created_at
    }
    SCHEMA_VERSIONS {
        uuid id PK
        uuid node_id FK
        text revision
        text checksum
        timestamptz applied_at
    }
    PENDING_OPERATIONS {
        uuid id PK
        text operation_type
        uuid story_id
        uuid node_id FK
        jsonb payload
        text state
        int attempts
        text idempotency_key
        text last_error
        timestamptz created_at
        timestamptz updated_at
    }
    BACKUP_RECORDS {
        uuid id PK
        uuid story_id
        uuid source_node_id FK
        text target_location
        bool encrypted
        text checksum
        bigint size_bytes
        text state
        timestamptz retention_until
        timestamptz created_at
    }
    SYNC_RECORDS {
        uuid id PK
        uuid story_id FK
        uuid source_node_id
        uuid target_node_id
        text state
        text last_error
        timestamptz created_at
        timestamptz updated_at
    }
    ROUTING_CONFIG {
        uuid id PK
        text active_policy
        int capacity_warning_percent
        bool auto_assign_enabled
        jsonb policy_params
        timestamptz updated_at
    }
    APP_SETTINGS {
        text key PK
        jsonb value
        timestamptz updated_at
    }
    MODEL_CONNECTIONS {
        uuid id PK
        text provider
        text base_url
        text api_key_encrypted
        bool is_local
        bool enabled
        bool remote_consent_granted
        timestamptz created_at
        timestamptz updated_at
    }
    MODEL_REGISTRY {
        uuid id PK
        uuid connection_id FK
        text model_name
        int context_window
        jsonb capabilities
        bool enabled
        timestamptz last_seen_at
    }
    AI_PROFILES {
        uuid id PK
        text scope
        text name
        jsonb settings
        bool is_default
        timestamptz updated_at
    }
    PROMPT_TEMPLATES {
        uuid id PK
        text name
        text scope
        text content
        timestamptz updated_at
    }
    AUDIT_LOG {
        uuid id PK
        text actor
        text action
        text entity_type
        uuid entity_id
        uuid node_id
        jsonb metadata
        timestamptz created_at
    }
```

### 3.1. Reglas de la Control Database

- `story_assignments.story_id` es clave primaria: una Historia tiene una única
  ubicación principal.
- `story_assignments.node_id` referencia un nodo en estado `active`.
- `audit_log.metadata` nunca contiene contenido narrativo ni credenciales.
- `pending_operations.idempotency_key` es único por tipo de operación.
- `routing_config` es una fila única (configuración activa del sistema).

## 4. Storage Node — diagrama entidad-relación (esquema narrativo completo)

> `BOOKS`, `CHAPTERS` y `SCENES` también tienen `status` y `archived_at`
> (archivar/restaurar, igual que `FANDOMS`/`STORY_CHARACTERS`); `SCENES` añade
> además `notes` (notas privadas del autor) y `version` (concurrencia
> optimista del autoguardado, ADR-0017). Ver ADR-0019 para el detalle y la
> política de checkpoints de `TEXT_VERSIONS`. Se omiten aquí para no
> recargar el diagrama.

```mermaid
erDiagram
    STORIES ||--|| STORY_SETTINGS : "configura"
    STORIES ||--o{ UNIVERSE_RULES : "define"
    STORIES ||--o{ LOCATIONS : "contiene"
    STORIES ||--o{ TIMELINE_EVENTS : "cronologia"
    STORIES ||--o{ STORY_CHARACTERS : "adapta"
    STORIES ||--o{ STORY_RELATIONSHIPS : "relaciona"
    STORIES ||--o{ STORY_FANDOMS : "asocia"
    STORIES ||--o{ CONVERSATIONS : "abre"
    STORIES ||--o{ BOOKS : "organiza"
    STORIES ||--o{ MEMORY_ENTRIES : "recuerda"
    STORIES ||--o{ ATTACHMENTS : "adjunta"
    STORIES ||--o{ AI_SESSIONS : "ejecuta"
    STORIES ||--o{ AI_PROFILE_OVERRIDES : "sobrescribe"

    CONVERSATIONS ||--o{ MESSAGES : "contiene"
    CONVERSATIONS ||--o{ CONVERSATION_NOTES : "anota"
    CONVERSATIONS ||--o{ PROMPT_SESSIONS : "optimiza"
    CONVERSATIONS ||--o{ AI_SESSIONS : "registra"

    PROMPT_SESSIONS ||--o{ PROMPT_VERSIONS : "versiona"

    BOOKS ||--o{ CHAPTERS : "agrupa"
    CHAPTERS ||--o{ SCENES : "compone"
    SCENES ||--o{ TEXT_VERSIONS : "versiona"

    STORY_CHARACTERS ||--o{ STORY_RELATIONSHIPS : "participa"

    FANDOMS ||--o{ FANDOM_SOURCES : "procede_de"
    FANDOMS ||--o{ FANDOM_CHARACTERS : "define"
    FANDOMS ||--o{ FANDOM_RELATIONSHIPS : "relaciona"
    FANDOM_CHARACTERS ||--o{ FANDOM_RELATIONSHIPS : "participa"

    ATTACHMENTS ||--o{ ATTACHMENT_EXTRACTIONS : "extrae"

    STORIES {
        uuid id PK
        text title
        text description
        text status
        text language
        int version
        timestamptz created_at
        timestamptz updated_at
        timestamptz archived_at
    }
    STORY_SETTINGS {
        uuid story_id PK
        jsonb general_instructions
        jsonb writing_preferences
        jsonb ai_config
        timestamptz updated_at
    }
    UNIVERSE_RULES {
        uuid id PK
        uuid story_id FK
        text title
        text content
        text status
        text origin
        timestamptz created_at
        timestamptz updated_at
    }
    LOCATIONS {
        uuid id PK
        uuid story_id FK
        text name
        text description
        text origin
        uuid parent_id
        timestamptz created_at
    }
    TIMELINE_EVENTS {
        uuid id PK
        uuid story_id FK
        text title
        text description
        text event_date
        text sort_key
        text confirmation_state
        text origin
        uuid scene_id
        timestamptz created_at
        timestamptz updated_at
    }
    STORY_CHARACTERS {
        uuid id PK
        uuid story_id FK
        uuid base_character_id
        text name
        text kind
        jsonb profile
        jsonb overrides
        text notes
        text origin
        text status
        timestamptz created_at
        timestamptz updated_at
        timestamptz archived_at
    }
    STORY_RELATIONSHIPS {
        uuid id PK
        uuid story_id FK
        uuid from_character_id FK
        uuid to_character_id FK
        text kind
        jsonb perspective
        text confirmation_state
        text notes
        jsonb evolution
        timestamptz created_at
        timestamptz updated_at
    }
    STORY_FANDOMS {
        uuid id PK
        uuid story_id FK
        uuid fandom_id
        jsonb local_notes
        timestamptz created_at
    }
    CONVERSATIONS {
        uuid id PK
        uuid story_id FK
        text title
        text purpose
        text status
        text summary
        int summary_version
        timestamptz created_at
        timestamptz updated_at
        timestamptz last_activity_at
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        uuid story_id FK
        text role
        text content
        text state
        text model_name
        jsonb metadata
        int sequence
        timestamptz created_at
        timestamptz updated_at
    }
    CONVERSATION_NOTES {
        uuid id PK
        uuid conversation_id FK
        uuid story_id FK
        text content
        text state
        text origin
        timestamptz created_at
    }
    BOOKS {
        uuid id PK
        uuid story_id FK
        text title
        int position
        timestamptz created_at
    }
    CHAPTERS {
        uuid id PK
        uuid story_id FK
        uuid book_id FK
        text title
        int position
        timestamptz created_at
    }
    SCENES {
        uuid id PK
        uuid story_id FK
        uuid chapter_id FK
        text title
        text content
        int position
        int word_count
        uuid source_conversation_id
        timestamptz created_at
        timestamptz updated_at
    }
    TEXT_VERSIONS {
        uuid id PK
        uuid story_id FK
        uuid scene_id FK
        text content
        text checksum
        text version_type
        text label
        uuid parent_version_id
        timestamptz created_at
    }
    MEMORY_ENTRIES {
        uuid id PK
        uuid story_id FK
        uuid conversation_id
        text scope
        text entry_type
        text status
        text content
        text source
        text author
        bool approved
        timestamptz approved_at
        jsonb classification_notes
        jsonb related_entry_ids
        jsonb history
        timestamptz created_at
        timestamptz updated_at
    }
    FANDOMS {
        uuid id PK
        text name
        text description
        text notes
        text status
        uuid merged_into_id
        timestamptz created_at
        timestamptz updated_at
        timestamptz archived_at
    }
    FANDOM_SOURCES {
        uuid id PK
        uuid fandom_id FK
        text source_type
        text location
        text notes
        timestamptz created_at
    }
    FANDOM_CHARACTERS {
        uuid id PK
        uuid fandom_id FK
        text name
        jsonb aliases
        jsonb profile
        text notes
        text origin
        text status
        uuid merged_into_id
        jsonb history
        timestamptz created_at
        timestamptz updated_at
        timestamptz archived_at
    }
    FANDOM_RELATIONSHIPS {
        uuid id PK
        uuid fandom_id FK
        uuid from_character_id FK
        uuid to_character_id FK
        text kind
        text confirmation_state
        text notes
        jsonb evolution
        timestamptz created_at
        timestamptz updated_at
    }
    ATTACHMENTS {
        uuid id PK
        uuid story_id FK
        uuid fandom_id
        uuid conversation_id
        text filename
        text media_type
        text checksum
        bigint size_bytes
        text storage_ref
        text extraction_state
        text scope
        timestamptz created_at
    }
    ATTACHMENT_EXTRACTIONS {
        uuid id PK
        uuid attachment_id FK
        int page
        text section
        text content
        timestamptz created_at
    }
    AI_SESSIONS {
        uuid id PK
        uuid story_id FK
        uuid conversation_id FK
        text mode
        jsonb agents
        jsonb model_trace
        text state
        timestamptz created_at
    }
    AI_PROFILE_OVERRIDES {
        uuid id PK
        uuid story_id FK
        uuid conversation_id
        jsonb settings
        timestamptz updated_at
    }
    PROMPT_SESSIONS {
        uuid id PK
        uuid story_id FK
        uuid conversation_id
        text original_prompt
        text optimized_prompt
        text mode
        timestamptz created_at
    }
    PROMPT_VERSIONS {
        uuid id PK
        uuid prompt_session_id FK
        text content
        text stage
        timestamptz created_at
    }
```

### 4.1. Reglas del nodo narrativo

- `stories.id` es la raíz de aislamiento: toda consulta narrativa se filtra por
  `story_id`.
- `memory_entries.scope` ∈ {`story`, `conversation`}. Si `scope = conversation`,
  `conversation_id` es obligatorio; si `scope = story`, debe ser nulo.
- `memory_entries.status` ∈ {`canon_confirmed`, `stable`, `temporary`, `contextual`,
  `hypothesis`, `pending_approval`, `discarded`} (consolidado en una sola tabla, ver
  ADR-0018: `classification_notes`, `related_entry_ids` e `history` sustituyen a las
  tablas `MEMORY_SOURCES`/`MEMORY_LINKS`/`MEMORY_PROPOSALS` que este documento
  especificaba antes).
- `fandoms`, `fandom_sources`, `fandom_characters` y `fandom_relationships` existen en
  todos los nodos (misma migración `node_0004`), pero solo se usan en el **nodo de
  referencia** designado por ADR-0011; una Historia nunca escribe en estas tablas de
  su propio nodo, solo guarda `fandom_id`/`base_character_id` como referencias planas
  sin clave foránea real.
- `story_characters.kind` ∈ {`adaptation`, `original`}; si `kind = adaptation`,
  `base_character_id` apunta a un `fandom_characters.id` en el nodo de referencia. La
  vista combinada (ficha base + `overrides`) se calcula solo en memoria al leer y
  nunca se persiste fusionada (ADR-0011).
- `messages.state` ∈ {`pending`, `generating`, `completed`, `error`, `cancelled`};
  `sequence` garantiza orden estable.
- `text_versions.version_type` ∈ {`successive`, `alternative`}; `checksum` permite
  verificar integridad al restaurar.
- `story_characters.base_character_id` referencia una ficha base de fandom; la
  adaptación nunca modifica la ficha base.
- `attachments.storage_ref` apunta al objeto remoto; los metadatos y permisos viven
  aquí.
- Índices mínimos: `(story_id, created_at)` en `messages`, `conversations`,
  `memory_entries`; `(conversation_id, sequence)` en `messages`; `(story_id, state)` en
  `memory_entries` y `memory_proposals`; `(story_id, checksum)` en `attachments`.
- Búsqueda textual con `tsvector` e índice GIN (no dependiente de proveedor).

## 5. Qué se guarda en exportaciones y backups

Incluido: Historias, conversaciones, mensajes, memoria y procedencia, fichas y
adaptaciones, cronología, manuscritos y versiones, referencias y metadatos de
archivos, ajustes por Historia, y los metadatos de infraestructura necesarios para
reubicar la Historia.

Excluido por defecto: credenciales de proveedores y de nodos, tokens de acceso y
cualquier secreto. Los backups van cifrados antes de transmitirse.
