# Arquitectura general de OpenBum

**Documento:** `docs/architecture/arquitectura-general.md`
**Versión:** 1.0
**Fase:** 0 — Preparación

---

## 1. Visión

OpenBum es una aplicación privada de escritura narrativa asistida por IA. Se implementa
como **monolito modular** con **arquitectura Multi-DB real desde la primera versión**,
preparado para una futura separación en microservicios sin reescribir el núcleo.

```mermaid
flowchart TB
    subgraph Cliente
      WEB["apps/web<br/>React + TS + Vite"]
    end

    subgraph Backend["backend (monolito modular)"]
      API["api/ — FastAPI REST"]
      MOD["modules/ — dominios narrativos"]
      AIG["ai/ — AI Gateway + agentes"]
      ROUTER["database/router — Storage Router"]
      REG["database/registry — Registro de nodos"]
      PLACE["database/placement — Políticas"]
      REPO["database/repositories"]
    end

    subgraph Control["Control Database (PostgreSQL)"]
      CDB[("metadatos de infraestructura")]
    end

    subgraph Nodos["Storage Nodes (PostgreSQL)"]
      N1[("Nodo A · Historias")]
      N2[("Nodo B · Historias")]
      N3[("Nodo N · Historias")]
    end

    WEB -->|HTTP /api/v1| API
    API --> MOD
    MOD --> REPO
    MOD --> AIG
    REPO --> ROUTER
    ROUTER --> REG
    ROUTER --> PLACE
    REG --> CDB
    PLACE --> CDB
    ROUTER -->|según asignación| N1
    ROUTER -->|según asignación| N2
    ROUTER -->|según asignación| N3
```

## 2. Principios arquitectónicos

1. **La aplicación no tiene persistencia narrativa local.** Toda escritura confirmada
   llega a PostgreSQL.
2. **Los dominios no conocen la infraestructura.** Solo el Storage Router resuelve
   ubicaciones y conexiones.
3. **Aislamiento por Historia.** Cada Historia es una unidad lógica indivisible
   respecto al almacenamiento.
4. **Nada se declara guardado sin confirmación de persistencia.**
5. **Toda operación multi-nodo es explícita** (no se asume transacción distribuida).
6. **Independencia de proveedor** (IA y PostgreSQL): solo PostgreSQL estándar en el
   núcleo de persistencia.

## 3. Capas del backend

| Capa | Paquete | Responsabilidad |
| --- | --- | --- |
| API | `app/api` | Rutas REST, dependencias, middleware, validación de entrada/salida |
| Dominio | `app/modules/*` | Reglas de negocio por dominio narrativo |
| IA | `app/ai` | Gateway, proveedores, adaptadores, agentes, Context Builder |
| Persistencia | `app/database` | Control DB, nodos, router, placement, repositorios, migraciones |
| Núcleo | `app/core` | Configuración, seguridad, criptografía, logging, errores, eventos |
| Compartido | `app/shared` | Tipos, contratos, utilidades sin dependencias de dominio |

Regla de dependencias: `api → modules → database → core`. `modules` nunca importa
`adapters` de proveedores de IA; siempre pasa por `ai.gateway`.

## 4. Control Database

Base de datos PostgreSQL de administración. **No almacena manuscritos, mensajes ni
memoria.**

Contiene (ver modelo de datos para detalle): propietarios locales, registro de nodos,
asignación de Historias a nodos, catálogo de Historias (metadatos permitidos para
búsqueda global), versiones de esquema por nodo, operaciones pendientes, registros de
backup, configuración de enrutamiento, ajustes de aplicación y auditoría redactada.

Límites explícitos:

- No es un almacén central de datos narrativos.
- Solo contiene lo necesario para localizar, administrar y recuperar datos.
- El catálogo de Historias se limita a metadatos no sensibles necesarios para listar y
  enrutar (identificador, nodo, título, fechas, estado).

## 5. Storage Nodes

Cada nodo es una instancia PostgreSQL independiente que contiene información narrativa.
Puede ser Neon, Supabase, Prisma Postgres, Railway, autogestionado u otro compatible.

### 5.1. Registro de un nodo

Campos obligatorios y opcionales del registro (RF-01.2):

`id`, `name`, `provider`, `service_type`, `host`, `port`, `database_name`, `username`,
`password` (cifrado), `ssl_mode`, `connection_params`, `state`, `priority`,
`max_connections`, `pool_size`, `capacity_bytes`, `used_bytes`, `available_bytes`,
`stories_count`, `last_check_at`, `schema_version`, `migration_state`, `created_at`,
`updated_at`.

### 5.2. Estados

`active` · `full` · `readonly` · `offline` · `error` · `maintenance` · `pending_setup`

Transiciones controladas: un nodo creado entra como `pending_setup`; solo pasa a
`active` cuando conectividad, permisos y compatibilidad han sido verificados y el
esquema se ha inicializado. Un nodo nunca recibe asignaciones nuevas en estado
`pending_setup`, `offline`, `error`, `maintenance`, `readonly` o `full`.

### 5.3. Alta y configuración (RF-01.3)

`registrar → probar conexión → comprobar permisos → comprobar compatibilidad →
inicializar esquema → registrar capacidad → activar → incorporar a distribución`.

Ningún paso puede omitirse. Los fallos se registran y el nodo permanece en
`pending_setup` o `error`.

## 6. Storage Router

Componente único que decide **dónde están los datos y a qué nodo va una operación**.

Responsabilidades (RF-01.4):

1. Resolver la ubicación de una Historia (`story_id → node_id`).
2. Seleccionar nodo para nuevas Historias según la política activa.
3. Comprobar disponibilidad y estado de escritura del nodo.
4. Comprobar capacidad antes de asignar.
5. Recuperar datos del nodo correcto.
6. Detectar fallos y aplicar reintentos con backoff.
7. Registrar operaciones pendientes cuando una operación no puede completarse.
8. Servir de punto único para cambios de ubicación y migraciones.

Regla dura: **ningún módulo narrativo importa `database.nodes` ni construye motores de
conexión**. Siempre usa el router.

## 7. Modelo de distribución

- **Unidad de asignación:** la Historia.
- Una Historia tiene **un nodo principal**.
- Permanecen en el mismo nodo: conversaciones, mensajes, memoria, personajes
  adaptados, relaciones, cronología, manuscritos, versiones y notas.
- Motivo: integridad referencial fuerte y mínimo de operaciones distribuidas.
- **Datos compartidos** (fichas base de fandom): viven en un nodo de referencia y se
  referencian por identificador; las adaptaciones viven en el nodo de la Historia. La
  estrategia de residencia de fandoms se cierra en la Fase 5 (ADR-0011).

### 7.1. Comportamiento ante operaciones que afectan a más de un nodo

No se asume transacción distribuida. Se usa el patrón **operación pendiente + saga**:

1. Se registra la intención en `pending_operations` (Control DB) con clave de
   idempotencia.
2. Se ejecuta la parte local (commit en el nodo).
3. Se ejecuta la parte remota reintentable.
4. Se marca la operación como completada o fallida; los fallos se reintentan con
   backoff.
5. Nunca se sobrescribe un dato más reciente con uno antiguo (control de versión).

## 8. Capacidad y saturación (RF-01.7)

- Umbral de aviso configurable; valor inicial 80–85 % cuando el proveedor exponga
  métricas fiables.
- Detección de: nodo próximo al límite, sin capacidad, límite de conexiones, fallos de
  escritura, latencia excesiva, nodo suspendido o no disponible.
- Al acercarse al límite: avisar, detener nuevas asignaciones, elegir otro nodo,
  mantener accesibles las Historias existentes y ofrecer migración.
- Nunca mover datos existentes automáticamente sin procedimiento controlado.

## 9. Conexiones y rendimiento (RF-01.9)

- Un motor (engine) asíncrono por nodo, creado bajo demanda y cacheado.
- Pooling con `pool_size`, `max_overflow` y `pool_timeout` configurables por nodo.
- Límite de conexiones por nodo respetando las particularidades de cada proveedor.
- Timeouts de conexión y de sentencia configurables.
- Reintentos con **backoff exponencial y jitter** para errores transitorios.
- Detección de conexiones inactivas (`pool_pre_ping`, reciclado) y recuperación.
- Manejo de cold starts (proveedores serverless): tiempo de espera ampliado en el
  primer intento y aviso al usuario en la interfaz.
- Liberación explícita de recursos al detener el servicio.

## 10. Integridad y consistencia (RF-01.10)

- Identificadores UUID estables generados en el backend (nunca por la base de datos).
- Claves foráneas y restricciones `CHECK` en cada nodo.
- Versionado de registro (`version`) y marcas temporales (`created_at`, `updated_at`).
- Idempotencia mediante cabecera `Idempotency-Key` en operaciones de escritura
  relevantes.
- Checksums de contenido (`sha256`) para versiones, manuscritos y backups.
- Registro de conflictos y resolución determinista; se conserva la versión más reciente.
- Confirmación obligatoria de persistencia antes de responder «guardado».

## 11. Migraciones de esquema (RF-01.11)

- Alembic con dos conjuntos de revisiones: `control` (Control Database) y `node`
  (Storage Nodes).
- Cada nodo registra su versión en su propia tabla `alembic_version` y en
  `schema_versions` de la Control DB.
- Detección de nodos desactualizados y bloqueo de escrituras incompatibles durante
  operaciones críticas.
- Toda migración es reproducible desde base vacía y se prueba.

## 12. Búsqueda entre nodos (RF-01.12)

1. Se resuelve la ubicación mediante el registro de asignaciones.
2. Búsquedas locales dentro del nodo de la Historia.
3. Búsquedas globales solo sobre el catálogo de metadatos permitido de la Control DB.
4. Consolidación de resultados manteniendo aislamiento por propietario.
5. Sin consultas indiscriminadas a todos los nodos.

La búsqueda semántica (pgvector) se evalúa como mejora, no como requisito.

## 13. Seguridad de la arquitectura

- Credenciales de nodo cifradas con AES-256-GCM y clave maestra fuera de la base de
  datos (variable de entorno o archivo de secreto).
- TLS obligatorio cuando el proveedor lo permita (`sslmode=require` por defecto en
  producción).
- Servicio escuchando en `127.0.0.1` por defecto, con control de acceso por token local.
- Logs redactados: nunca se registran credenciales, prompts ni manuscritos.
- Detalle completo en `docs/security/seguridad.md`.

## 14. Independencia tecnológica (RF-01.13)

- Solo características estándar de PostgreSQL en el núcleo de persistencia.
- Los adaptadores pueden aprovechar extras del proveedor, pero el núcleo debe seguir
  funcionando contra PostgreSQL autogestionado.
- La IA se integra exclusivamente mediante `ai/gateway`; ningún proveedor es
  obligatorio.

## 15. Estrategia de despliegue inicial

- Aplicación web local: frontend servido por Vite (desarrollo) o build estático
  (producción), backend FastAPI en el equipo del usuario.
- PostgreSQL: Control Database + al menos un Storage Node. En desarrollo, tres
  instancias en contenedores (`openbum-control`, `openbum-node-1`, `openbum-node-2`).
- Conexión opcional a modelos locales (Ollama) o remotos.

## 16. Riesgos arquitectónicos y mitigaciones

| Riesgo | Mitigación |
| --- | --- |
| Latencia entre nodos remotos | Asignación por Historia; operaciones locales al nodo |
| Cold start de proveedores serverless | Timeouts ampliados, reintentos, aviso en UI |
| Deriva de esquema entre nodos | `schema_versions` + migraciones versionadas + detección |
| Fallo parcial en operaciones multi-nodo | `pending_operations` + idempotencia + reintentos |
| Exposición de credenciales | Cifrado AES-256-GCM + redacción de logs |
| Acoplamiento indebido del dominio a la infraestructura | Router como único punto de acceso |
