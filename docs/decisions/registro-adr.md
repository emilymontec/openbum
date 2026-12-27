# Registro de decisiones de arquitectura (ADR)

**Documento:** `docs/decisions/registro-adr.md`
**Versión:** 1.0
**Fase:** 0 — Preparación

Formato: cada entrada indica estado, contexto, decisión y consecuencias. Una decisión
confirmada no se cambia sin un ADR nuevo que la sustituya.

---

## ADR-0001 — La especificación prevalece sobre el roadmap: PostgreSQL Multi-DB desde el inicio

**Estado:** Aceptada (Fase 0)

**Contexto.** `roadmap.md` v1.0 propone «local-first» con SQLite y búsqueda FTS5 como
persistencia inicial, mientras que `instrucciones-proyecto.txt` exige PostgreSQL
Multi-DB obligatorio desde la primera versión, prohíbe SQLite/IndexedDB como
almacenamiento narrativo y prohíbe construir sobre persistencia provisional. La
dirección del proyecto indica además construir el producto final desde el inicio, sin
MVP recortado.

**Decisión.** `instrucciones-proyecto.txt` prevalece. Se implementa PostgreSQL como
único motor de persistencia, con Control Database, Storage Nodes y Storage Router
operativos desde la Fase 1. No se usa SQLite en ninguna capa. La palabra «MVP» del
roadmap se interpreta como «primer hito funcional completo», nunca como recorte de
arquitectura.

**Consecuencias.**

- Requiere infraestructura PostgreSQL disponible en desarrollo (contenedores) y en
  producción (autogestionada o proveedores compatibles).
- Las secciones del roadmap que citan SQLite quedan sustituidas; se anotan en el
  propio roadmap.
- Aumenta el coste inicial y elimina el riesgo de reescritura de la capa de datos.

---

## ADR-0002 — Monolito modular preparado para microservicios

**Estado:** Aceptada (Fase 0)

**Contexto.** El producto necesita límites de dominio claros, pero ejecutar
microservicios desde el día uno añadiría complejidad operativa sin beneficio inmediato.

**Decisión.** Un único backend lógico, con dominios aislados en `app/modules/*`,
contratos internos estables y sin acceso cruzado a tablas de otro dominio. La
separación física futura no debe requerir cambios en el núcleo narrativo.

**Consecuencias.** Se prohíbe importar modelos de un dominio desde otro; la
comunicación entre dominios pasa por servicios o interfaces explícitas.

---

## ADR-0003 — Backend asíncrono: FastAPI + SQLAlchemy 2.0 async + asyncpg

**Estado:** Aceptada (Fase 0)

**Contexto.** El producto mantiene muchas operaciones de E/S (varios nodos PostgreSQL,
streaming de IA, procesamiento de archivos). Un backend síncrono limitaría la
concurrencia con pocos recursos.

**Decisión.** FastAPI con `async def`, SQLAlchemy 2.0 en modo asíncrono y `asyncpg`
como driver. Pydantic v2 para validación y `pydantic-settings` para configuración.

**Consecuencias.** Todo acceso a datos es `await`; se prohíben sesiones síncronas
compartidas. Las tareas de CPU intensiva (extracción de documentos) se ejecutan fuera
del bucle de eventos.

---

## ADR-0004 — Alembic con dos conjuntos de revisiones independientes

**Estado:** Aceptada (Fase 0)

**Contexto.** Existen dos esquemas distintos (Control Database y esquema narrativo de
cada nodo) que evolucionan por separado.

**Decisión.** Dos directorios de migraciones: `backend/migrations/control` y
`backend/migrations/node`. Cada nodo aplica su propio conjunto y registra la revisión
en su `alembic_version`, replicada en `schema_versions` de la Control DB.

**Consecuencias.** Es posible detectar nodos desactualizados y bloquear escrituras
incompatibles. Toda migración debe probarse desde base vacía y contra un nodo ya
poblado.

---

## ADR-0005 — Cifrado de credenciales con AES-256-GCM y clave maestra externa

**Estado:** Aceptada (Fase 0)

**Contexto.** Las credenciales de nodos PostgreSQL y de proveedores de IA son secretos
críticos. `instrucciones-proyecto.txt` exige cifrado y prohíbe texto plano.

**Decisión.** Cifrado simétrico AES-256-GCM (`cryptography`), con clave maestra de 32
bytes en `OPENBUM_SECRET_KEY` (entorno o archivo de secreto fuera del repositorio).
Cada valor cifrado guarda nonce y versión de clave para permitir rotación.

**Consecuencias.** Sin la clave maestra, las credenciales no son recuperables: se
documenta explícitamente en la guía de instalación. Los secretos nunca aparecen en
respuestas de API (solo `has_credentials: true`) ni en logs.

---

## ADR-0006 — Unidad de asignación: la Historia

**Estado:** Aceptada (Fase 0)

**Contexto.** Repartir los datos de una misma Historia entre varios nodos rompería la
integridad referencial y obligaría a transacciones distribuidas.

**Decisión.** La Historia es la unidad indivisible de asignación. Conversaciones,
mensajes, memoria, personajes adaptados, relaciones, cronología, manuscritos,
versiones y notas viven en el nodo asignado a esa Historia.

**Consecuencias.** Las operaciones cruzadas entre Historias se evitan por diseño. Los
datos compartidos (fichas base de fandom) se resuelven por referencia (ADR-0011).

---

## ADR-0007 — Políticas de asignación configurables; capacidad como predeterminada

**Estado:** Aceptada (Fase 0)

**Contexto.** Se deben soportar balanceo por capacidad, por carga, asignación manual,
por prioridad y automática.

**Decisión.** `database/placement` implementa estrategias intercambiables tras una
interfaz común. La política activa se guarda en `routing_config.active_policy`;
predeterminada `capacity_balanced`. Ningún nodo que no supere las comprobaciones de
salud puede recibir asignaciones.

**Consecuencias.** Añadir una política nueva no modifica el router ni los dominios.

---

## ADR-0008 — Sin transacciones distribuidas: operaciones pendientes e idempotencia

**Estado:** Aceptada (Fase 0)

**Contexto.** PostgreSQL no ofrece transacciones ACID entre instancias
independientes, y el sistema usará varias.

**Decisión.** Toda operación que afecte a más de un nodo se modela como **saga**: se
registra la intención en `pending_operations` con clave de idempotencia, se ejecutan
los pasos locamente confirmables y se reintentan los remotos con backoff. Los fallos
quedan visibles y reintentables.

**Consecuencias.** Las operaciones pueden quedar en estado «pendiente» visible para el
usuario; nunca se reporta éxito sin confirmación de persistencia. Se prohíbe intentar
`BEGIN` entre nodos.

---

## ADR-0009 — Formato uniforme de errores y respuestas

**Estado:** Aceptada (Fase 0)

**Contexto.** El frontend necesita distinguir error de red, error de validación, error
de nodo no disponible y error de negocio.

**Decisión.** Todas las respuestas de error usan un sobre único:

```json
{
  "error": {
    "code": "NODE_UNAVAILABLE",
    "message": "Descripción legible",
    "details": {},
    "request_id": "uuid"
  }
}
```

Códigos estables en `app/core/exceptions/codes.py`. Los errores de validación
(Pydantic) se normalizan a `VALIDATION_ERROR` con el detalle de campos.

**Consecuencias.** El cliente puede mapear códigos a mensajes de usuario sin analizar
texto libre.

---

## ADR-0010 — Autenticación local por token de propietario y escucha en loopback

**Estado:** Aceptada (Fase 0)

**Contexto.** La instancia es privada y autogestionada; no se exigen cuentas remotas.
El servicio no debe exponerse a la red por accidente.

**Decisión.** El backend escucha en `127.0.0.1` por defecto. Un propietario local
(`owners.is_default`) con token de acceso almacenado cifrado; el frontend lo envía en
`Authorization: Bearer`. Exponer el servicio a la red requiere configuración explícita
y queda registrado en la auditoría.

**Consecuencias.** Documentar que cambiar `HOST` a `0.0.0.0` exige TLS y revisión de
acceso. No se implementan cuentas remotas ni roles sociales.

---

## ADR-0011 — Residencia de las fichas base de fandom

**Estado:** Aceptada (Fase 5)

**Contexto.** Los fandoms se comparten entre Historias, pero cada Historia vive en un
nodo distinto y no se asume transacción distribuida.

**Decisión.** Las fichas base residen en un **nodo de referencia** designado en
`routing_config.policy_params.fandom_reference_node_id`. Las Historias guardan solo
`fandom_id` (en `StoryFandom`) y `base_character_id` (en `StoryCharacter`) como UUID
planos, sin clave foránea real, ya que la fila referenciada puede vivir físicamente en
otro nodo PostgreSQL. La combinación de ficha base + `overrides` de la Historia
(`merge_character_view`) se calcula siempre en memoria al leer; nunca se persiste
fusionada, de modo que la ficha base queda intacta aunque la Historia la adapte.

**Resolución de la elección inicial (Fase 5).** Si no hay un nodo de referencia
configurado, `fandom_service.ensure_reference_node_id` elige automáticamente el nodo
activo o de solo lectura más antiguo (`created_at` ascendente) y persiste la elección
en `routing_config.policy_params`, de modo que quede estable a partir de ese momento.
Un administrador puede fijarlo explícitamente con `PUT /fandoms/config/reference-node`
(`fandom_service.set_reference_node_id`), que valida que el nodo exista.

**Consecuencias.** Requiere que el nodo de referencia esté disponible para leer o
escribir fichas base; si no lo está, la operación falla explícitamente (no se asume
disponibilidad) y la Historia sigue operativa con sus adaptaciones locales ya
guardadas. **Pendiente:** la lectura cruzada del nodo de referencia aún no tiene una
caché explícita (se lee en cada solicitud); se revisará con datos de uso real antes de
añadir una, para no introducir datos obsoletos sin necesidad.

---

## ADR-0012 — Logs estructurados redactados, sin contenido narrativo

**Estado:** Aceptada (Fase 0)

**Contexto.** La privacidad exige no registrar manuscritos ni prompts.

**Decisión.** Logging estructurado (JSON) con un filtro de redacción que elimina claves
sensibles (`password`, `api_key`, `token`, `authorization`, `content`, `prompt`,
`manuscript`) y trunca cualquier cadena de contenido. Se registran identificadores,
códigos de error y métricas técnicas.

**Consecuencias.** Depurar requiere usar identificadores y trazas, no contenido. Los
informes de error nunca incluyen texto narrativo.

---

## ADR-0013 — Identificadores UUID generados en el backend

**Estado:** Aceptada (Fase 0)

**Contexto.** Los identificadores deben ser estables y válidos antes de escribir en
cualquier nodo (necesario para operaciones pendientes e idempotencia).

**Decisión.** UUID v4 generados con `uuid.uuid4()` en el backend. Se almacenan como
`uuid` nativo en PostgreSQL.

**Consecuencias.** Las operaciones pueden prepararse antes de conocer el nodo y
reintentarse sin duplicar registros.

---

## ADR-0014 — Frontend: React + TypeScript + Vite, sin persistencia narrativa en el navegador

**Estado:** Aceptada (Fase 0)

**Contexto.** El frontend debe ser rápido y conversacional, pero no puede ser la fuente
de verdad de los datos.

**Decisión.** React + TypeScript + Vite, Tailwind CSS para estilos, Zustand para estado
de interfaz, TanStack Query para datos remotos y caché temporal. TipTap para el editor
(fase 6). **Prohibido** usar `localStorage`, `IndexedDB` o `sessionStorage` para
Historias, mensajes, memoria o manuscritos; solo se permite estado en memoria durante
la sesión.

**Consecuencias.** Ante fallo de conexión, la interfaz indica que no puede guardar y
conserva el estado en memoria mientras dure la sesión, sin afirmar persistencia.

---

## ADR-0015 — Licencia MIT

**Estado:** Aceptada (Fase 0)

**Contexto.** El roadmap exige elegir licencia tras revisar implicaciones legales;
la especificación exige distribución gratuita y de código abierto, y que no existan
funciones esenciales de pago.

**Decisión.** Licencia **MIT**: permisiva, compatible con uso privado, con dependencias
de terceros y con redistribución. Es la opción que menos fricción introduce para
instalaciones autogestionadas privadas.

**Consecuencias.** MIT no impide que un tercero redistribuya una versión modificada sin
compartir cambios. Si el proyecto decide blindar la reciprocidad antes de un
lanzamiento público, el cambio recomendado es **AGPL-3.0** (sustituir únicamente
`LICENSE` y las menciones en `README.md`), decisión que requiere su propio ADR. Todas
las dependencias deben ser compatibles con MIT.

---

## ADR-0016 — Binarios de adjuntos en almacenamiento de objetos referenciado

**Estado:** Aceptada (Fase 0)

**Contexto.** Los manuscritos y metadatos van a PostgreSQL, pero los binarios grandes
(PDF, DOCX, EPUB, imágenes) degradarían los nodos.

**Decisión.** Los binarios se almacenan en un almacenamiento de objetos compatible con
S3 (o directorio gestionado por el backend, nunca `localStorage` del navegador) y se
referencian con `attachments.storage_ref`. Metadatos, checksum, alcance y permisos
viven en el nodo narrativo.

**Consecuencias.** El backend es el único que emite URLs de acceso. Un `storage_ref`
sin objeto se marca como `extraction_state = missing` y se avisa al usuario.

---

## ADR-0017 — Control de concurrencia optimista por columna `version`

**Estado:** Aceptada (Fase 0)

**Contexto.** Las Historias y manuscritos pueden editarse desde varias pestañas.

**Decisión.** Las entidades mutables exponen `version`. Las actualizaciones incluyen
la versión esperada; si no coincide, se devuelve `409 VERSION_CONFLICT` con la versión
actual, sin sobrescribir datos más recientes.

**Consecuencias.** El cliente debe resolver conflictos de forma explícita. Nunca se
sobrescribe silenciosamente información más reciente con una copia antigua.

---

## ADR-0018 — Memoria narrativa: tabla única `memory_entries` en vez del diseño de
cuatro tablas de `modelo-datos.md`

**Estado:** Aceptada (Fase 4, documentada en Fase 5)

**Contexto.** `docs/architecture/modelo-datos.md` especifica un diseño de memoria con
cuatro tablas separadas: `MEMORY_ENTRIES`, `MEMORY_SOURCES`, `MEMORY_LINKS` y
`MEMORY_PROPOSALS`. Al implementar la Fase 4 se construyó en cambio un único modelo,
`MemoryEntry` (`backend/app/database/nodes/models.py`), con columnas JSONB
(`classification_notes`, `related_entry_ids`, `history`) para lo que el diseño
original repartía en tablas relacionadas. Esta divergencia no se documentó en su
momento; este ADR la registra retroactivamente en vez de dejarla como una
discrepancia silenciosa entre el código y la documentación de arquitectura.

**Decisión.** Mantener la tabla única `memory_entries` para la Fase 4/5. Una entrada
de memoria es casi siempre una unidad atómica que se lee, aprueba o descarta como un
todo (RF-04.1-04.3); separar sus enlaces, procedencia y propuestas en tablas propias
habría obligado a consultas distribuidas (`JOIN`) adicionales dentro de un mismo nodo
sin necesidad real, ya que no hay ningún caso de uso en la Fase 4 que consulte
`MEMORY_SOURCES`, `MEMORY_LINKS` o `MEMORY_PROPOSALS` de forma independiente de su
entrada de memoria. Los campos `classification_notes`, `related_entry_ids` y
`history` cubren, respectivamente, lo que el diseño original asignaba a
procedencia/clasificación, enlaces entre entradas y el registro de propuestas y
cambios.

**Consecuencias.** Si una futura fase necesita consultar enlaces o propuestas de
memoria de forma independiente de su entrada (por ejemplo, un panel que liste todas
las propuestas pendientes de todas las Historias a la vez), esta tabla única obligará
a una migración hacia tablas separadas; el campo JSONB no admite índices tan
eficientes como columnas propias para ese caso. `docs/architecture/modelo-datos.md`
debe actualizarse para reflejar este diseño como el vigente, no como una divergencia
pendiente de corregir.

---

## ADR-0019 — Editor narrativo: extensión del ER base y política de checkpoints de autoguardado

**Estado:** Aceptada (Fase 6)

**Contexto.** `docs/architecture/modelo-datos.md` §4 ya definía `BOOKS`, `CHAPTERS`,
`SCENES` y `TEXT_VERSIONS` como el esquema del manuscrito, pero sin cubrir dos
decisiones de implementación necesarias: (1) cómo archivar/restaurar estas entidades
de forma consistente con el resto del sistema (RF-06.1 pide "archivar, restaurar"
igual que Historias, fandoms y personajes); y (2) con qué política decide el
autoguardado cuándo una escritura merece, además, una fila nueva en `TEXT_VERSIONS`
(roadmap.md §6.8: "autoguardado", "versiones"), ya que guardar una versión por cada
escritura del editor (potencialmente cada pocos segundos) inundaría el historial.

**Decisión.**
1. Se añaden a `SCENES`, `CHAPTERS` y `BOOKS` las columnas `status` y `archived_at`
   (igual que `Fandom`, `FandomCharacter`, `StoryCharacter`), y a `SCENES` una
   columna `notes` (notas privadas del autor: nunca se exportan ni se envían a un
   proveedor de IA) y `version` (control de concurrencia optimista, ADR-0017: el
   autoguardado desde varias pestañas no debe sobrescribir en silencio).
2. `manuscript_service.should_checkpoint` crea un nuevo `TEXT_VERSIONS` en un
   autoguardado solo si: no existe ninguna versión previa; o han pasado al menos 5
   minutos desde el último checkpoint; o el recuento de palabras cambió en al menos
   50 palabras desde entonces. Un guardado manual (`checkpoint=true` en la API) fuerza
   siempre un checkpoint, salvo que el contenido sea idéntico al último guardado (para
   no duplicar la misma foto). Restaurar una versión anterior siempre crea una versión
   nueva de tipo `restore` encadenada a la restaurada (`parent_version_id`): nunca se
   borra ni se sobrescribe el historial, solo el contenido *vigente* de la escena.

**Consecuencias.** El historial de versiones crece de forma acotada y predecible en
vez de una entrada por tecleo. Los umbrales (5 minutos / 50 palabras) son constantes
de `manuscript_service` sin exponer a configuración por ahora; si en el futuro hace
falta ajustarlos por Historia o por usuario, deberán moverse a `Settings`
(`app/core/config`) o a la configuración de la Historia. `modelo-datos.md` debe
actualizarse para reflejar las columnas añadidas como parte del esquema vigente.

---

## ADR-0020 — Orquestación multiagente: modos, bucle de revisión y perfiles de escritura

**Estado:** Aceptada (Fase 8)

**Contexto.** `roadmap.md` §6.13/§8 pide tres modos de uso del chat narrativo (un solo
modelo, modelos asignados manualmente, colaboración automática) coordinando hasta tres
agentes (razonamiento, escritura, revisión), con un límite de iteraciones de revisión
"limitado/configurable" para evitar ciclos infinitos (§8.1, §8.4), y perfiles de
escritura globales, por Historia y anulables temporalmente en una conversación (§6.14).
El endpoint `POST /api/v1/ai/chat` (Fase 3) ya cubre el modo de un solo modelo y debe
seguir funcionando sin cambios (criterio de salida de la Fase 8).

`docs/architecture/modelo-datos.md` §3 ya incluye una entidad `AI_PROFILES` en la
Control Database (`id, scope, name, settings jsonb, is_default, updated_at`), pensada
como un catálogo polimórfico donde `scope` distinguiría un perfil global de uno por
Historia. Al implementar la Fase 8 se optó, en cambio, por una tabla
`ai_writing_profiles` con columnas de estilo explícitas (`tone`, `point_of_view`,
`verb_tense`, etc., sin `scope` ni `settings` genérico) que **solo** guarda perfiles
globales; los perfiles por Historia no son filas de esta tabla, sino el JSONB
`story_settings.writing_preferences` que ya existía sin productor. Esta divergencia no
estaba decidida cuando se definió el ER original; este ADR la registra en el mismo
sentido que el ADR-0018 registró la de `memory_entries`.

**Decisión.**

1. **No se modifica `/ai/chat`.** Es, literalmente, el modo "un solo modelo". Se añade
   un endpoint nuevo, `POST /ai/orchestrate`, para los modos "manual" y "auto"; ambos
   ejecutan el mismo pipeline (razonamiento → escritura → revisión opcional) y solo
   difieren en cómo se resuelven los modelos de cada función: en "manual" el usuario
   indica `reasoning_model_id`/`writing_model_id`/`review_model_id` explícitamente (en
   la solicitud o guardados en `story_settings.ai_config`); en "auto" el orquestador usa
   esos mismos campos de `ai_config` si existen y, si no, cae al modelo único resuelto
   por `ai_service.resolve_model` para las tres funciones. El agente de razonamiento y
   el de revisión son opcionales: si no hay un modelo asignado a esa función, ese paso
   se omite (permite usar colaboración solo escritura+revisión, por ejemplo).
2. **Límite de iteraciones de revisión.** El agente de revisión responde con un veredicto
   al inicio de su respuesta (`ACEPTABLE` o `REQUIERE_CAMBIOS`, analizado por
   `orchestrator.parse_review_verdict`). Si no hay revisión, o el veredicto es
   `ACEPTABLE`, o se alcanza `max_review_iterations` (por defecto 2, configurable por
   solicitud), el bucle termina con el último borrador, se acepte o no expresamente: el
   sistema nunca itera sin límite, y una revisión sin marcador reconocible se trata como
   aceptada por defecto (preferible a bloquear la respuesta por un formato inesperado
   del modelo).
3. **Perfiles de escritura con tres capas, ninguna persistida salvo las dos primeras.**
   Un perfil global reutilizable (`AiWritingProfile`, tabla nueva en la Control
   Database, análoga a `ModelConnection`: no es contenido narrativo) puede asignarse a
   una Historia vía `story_settings.ai_config["writing_profile_id"]`. La Historia puede
   además sobrescribir campos sueltos en `story_settings.writing_preferences` (columna
   JSONB que ya existía en el modelo de datos sin un productor hasta ahora). Una
   anulación "temporal" en una conversación (§6.14) se recibe en el propio cuerpo de
   `POST /ai/orchestrate` (`writing_profile_override`) y **no se persiste en ningún
   sitio**: es temporal porque desaparece si no se repite en la siguiente solicitud, sin
   necesitar una columna nueva en `conversations`. `orchestrator.merge_writing_profile`
   fusiona las tres capas en ese orden (global < Historia < conversación, cada capa solo
   sobrescribe los campos que define) de forma pura y comprobable sin base de datos.
4. **Qué se persiste de la orquestación.** Solo el mensaje final del asistente se guarda
   como `Message` de la conversación (como en `/ai/chat`); los borradores intermedios de
   razonamiento y las iteraciones de revisión se devuelven en la respuesta de la API
   (para que la interfaz pueda mostrarlos, §8.4 "presentar el borrador al usuario") pero
   no se duplican en la base de datos: `message_metadata["orchestration"]` guarda solo
   una traza compacta (modo, qué agentes intervinieron y con qué modelo, número de
   iteraciones de revisión, si se aceptó explícitamente), igual que ya se hace con
   `context_references` desde la Fase 4.

**Consecuencias.** El modo de un solo modelo sigue intacto y sin riesgo de regresión
porque su endpoint no se tocó. Si en el futuro se necesita que la anulación temporal de
un perfil sobreviva a un refresco de página dentro de la misma conversación, hará falta
una migración que añada una columna a `conversations` (hoy deliberadamente no existe).
`docs/architecture/modelo-datos.md` debe reflejar `ai_writing_profiles` como tabla
nueva de la Control Database.

---

## ADR-0021 — Cabeceras de seguridad HTTP y política de exposición de red

**Estado:** Aceptada (Fase 10)

**Contexto.** La Fase 10 exige convertir la privacidad por defecto en controles
técnicos verificables. `docs/security/seguridad.md` §4 ya declaraba «cabeceras de
seguridad mínimas» y que exponer el servicio requería token y TLS, pero ninguna de las
dos cosas estaba implementada: el backend no añadía cabeceras de seguridad y el arranque
solo *registraba una advertencia* cuando `OPENBUM_HOST` apuntaba fuera de loopback sin
autenticación, sin impedir la exposición.

**Decisión.**

1. **Cabeceras de seguridad.** Un `SecurityHeadersMiddleware` aplicado como middleware
   más externo añade a **toda** respuesta (incluidas las de error):
   `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
   `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy: same-origin`,
   `Cross-Origin-Resource-Policy: same-origin` y `Permissions-Policy` restrictiva. La
   cabecera `Server` se sustituye por `OpenBum` para no revelar la versión del servidor
   ASGI. Los valores usan `setdefault`, de modo que un endpoint pueda endurecerlos.
   **No se fija HSTS**: la instancia escucha en loopback sin TLS por defecto y, expuesta
   detrás de TLS, el proxy inverso es el responsable de añadirlo.
2. **Política de exposición de red.** `enforce_network_exposure_policy` se ejecuta en el
   arranque: si `OPENBUM_HOST` no es de loopback y no hay `OPENBUM_OWNER_TOKEN`, el
   arranque **falla** con `CONFIGURATION_ERROR`; con token, solo advierte de que TLS y la
   red son responsabilidad del despliegue. Esto materializa el ADR-0010.

**Consecuencias.** Exponer el servicio a la red es ahora una decisión explícita e
imposible de olvidar por descuido. El frontend (mismo origen en desarrollo) no se ve
afectado por las cabeceras; `X-Frame-Options: DENY` impide incrustar la aplicación en
un iframe de terceros. La verificación es automatizada en `backend/tests/test_security.py`,
de modo que una regresión que elimine una cabecera o relaje la política de arranque
rompe las pruebas.

---

## ADR-0022 — Cuentas de usuario: identidad ampliada de `owners`, sesiones con token opaco y cuotas

**Estado:** Aceptada (Fase 12)

**Contexto.** El primer lanzamiento es una aplicación web centralizada con registro
público (Fase 12.1). Hasta la Fase 11 la única credencial era el token de propietario
local (ADR-0010): un único secreto compartido, sin usuarios individuales, sin sesiones y
sin forma de limitar el consumo por persona. La Fase 12.2/12.3 exige «registro, inicio de
sesión y recuperación de cuenta» y «límites de uso, cuotas», y el aislamiento por cuenta
de las Historias que ya se introdujo de forma preparatoria en el catálogo
(`StoryCatalogEntry.owner_id`, ADR-0018).

**Decisión.**

1. **La cuenta es la entidad `owners` ampliada.** No se crea una tabla de identidad
   nueva: `owners` gana `email` (único, normalizado a minúsculas), `password_hash`,
   `is_active`, `is_admin` y `last_login_at`. Se conserva así la FK ya existente
   `StoryCatalogEntry.owner_id` y el modo de propietario por token, que se modela como un
   `owner_id` nulo con `is_admin=True`.
2. **Contraseñas con scrypt de la biblioteca estándar.** Se guardan solo como
   `scrypt$<n>$<r>$<p>$<salt_b64>$<hash_b64>` (`hashlib.scrypt`, `n=2**14`,
   `r=8`, `p=1`). No se añade dependencia externa para el hash y nunca se registra ni
   devuelve la contraseña en claro.
3. **Sesiones con token opaco.** El token se genera con `secrets.token_urlsafe(32)` y se
   entrega una sola vez al cliente. En la Control Database (`owner_sessions`) se guarda
   únicamente su hash SHA-256, junto con `expires_at`, `user_agent`, `client_ip` y
   `revoked_at`. Una fuga de la base no permite reutilizar sesiones ni enlaces.
4. **Recuperación de cuenta de un solo uso.** `password_reset_tokens` guarda también solo
   el hash del token, con caducidad (`auth_reset_token_ttl_minutes`). El enlace con el
   token embebido viaja por correo a través de una abstracción de transporte
   (`EmailSender`: SMTP con STARTTLS opcional o registro en el log en desarrollo). La
   solicitud nunca revela si la cuenta existe ni si el correo se pudo enviar.
5. **Cuotas de uso por cuenta y periodo.** `usage_counters` acumula el consumo por
   `(owner_id, metric, period_key)`, con periodo = mes natural (`%Y-%m`) y métrica
   `ai_requests`. La dependencia `require_ai_quota` cuenta y limita las operaciones
   facturables (hoy `POST /ai/chat`, `POST /ai/orchestrate` y `POST /ai/tools/run`) y
   responde `429 QUOTA_EXCEEDED` al superar el límite. Las cuotas están desactivadas por
   defecto (`quota_enabled=False`).
6. **Identidad por petición e aislamiento por cuenta.** Un `ContextVar` publica el
   `Principal` (owner_id, is_admin, vía account|owner_token|anonymous) resuelto en
   `require_account`. El aislamiento se aplica en la **capa de datos**: el listado del
   catálogo filtra por `owner_id` y `resolve_story_connection` trata la Historia de otra
   cuenta como inexistente (404). `owner_id=None` (propietario por token o modo abierto
   local) no filtra, preservando ADR-0010.
7. **Guardia compatible `AccountGuard`.** Los routers de dominio pasan de `OwnerGuard` a
   `AccountGuard`, que sigue aceptando el token de propietario cuando
   `OPENBUM_OWNER_TOKEN` está definido: el modo privado heredado no se rompe.

**Consecuencias.** El sistema pasa de una credencial compartida a cuentas por usuario sin
renunciar al modo de propietario local. Toda cuenta nueva aísla sus Historias desde el
primer momento y el consumo de IA puede acotarse por periodo. Requiere una migración de la
Control Database (columnas de `owners` y las tablas `owner_sessions`,
`password_reset_tokens` y `usage_counters`), variables de configuración `OPENBUM_*`
(cuentas, sesiones, SMTP y cuotas) y una nueva sección de contrato (`/auth`). La
protección se verifica en `backend/tests/test_accounts.py` (lógica pura) y
`backend/tests/test_accounts_integration.py` (extremo a extremo contra PostgreSQL).
`docs/architecture/modelo-datos.md` debe reflejar las tablas nuevas, y la guía de usuario
(`docs/user/`) y la de despliegue de la Fase 12 deben documentar el flujo de registro y
recuperación.
