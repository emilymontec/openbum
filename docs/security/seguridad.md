# Seguridad, privacidad y conexiones

**Documento:** `docs/security/seguridad.md`
**Versión:** 2.0
**Fase:** 10 — Seguridad, privacidad y copias de seguridad

> Esta versión convierte los principios de la Fase 0 en controles técnicos
> verificables con pruebas. Los controles marcados con *(control)* tienen una
> prueba automatizada en `backend/tests/test_security.py`,
> `backend/tests/test_backup_*.py` y `apps/web/src/**/*.test.tsx`.

---

## 1. Principios

1. **Privacidad por defecto.** No hay telemetría de contenido narrativo. Nada sale del
   entorno del usuario sin autorización explícita.
2. **Sin promesas absolutas.** Ninguna medida se presenta como seguridad total; se
   documentan límites reales.
3. **Mínimo privilegio.** Cada nodo recibe las credenciales estrictamente necesarias
   para su base de datos.
4. **Trazabilidad sin contenido.** Se auditan operaciones, nunca texto narrativo.

## 2. Cifrado

| Ámbito | Medida |
| --- | --- |
| Credenciales de nodos PostgreSQL | AES-256-GCM; clave maestra en `OPENBUM_SECRET_KEY` (entorno o archivo de secreto) |
| Credenciales de proveedores de IA | AES-256-GCM; nunca se devuelven por API (solo `has_credentials: true`) |
| Backups | Cifrados **antes** de transmitirse; checksum para verificar integridad |
| Transporte | TLS obligatorio cuando el proveedor lo soporte; `sslmode=require` por defecto en producción |
| Rotación | Cada secreto almacena identificador de clave; la rotación no invalida datos antiguos |

Detalle de implementación: `app/core/security/crypto.py` (AES-256-GCM con nonce
aleatorio por valor y prefijo de versión de clave).

## 3. Gestión de secretos

- La clave maestra nunca se almacena en el repositorio ni en la base de datos.
- `.env` está en `.gitignore`; solo se versiona `.env.example` con valores de ejemplo.
- Si falta la clave maestra, el arranque falla con un error explícito (no se generan
  credenciales silenciosamente).
- Se documenta que perder la clave maestra implica perder las credenciales cifradas
  (R-17).

## 4. Seguridad de la API

- Escucha en `127.0.0.1` por defecto (`OPENBUM_HOST`).
- Autenticación por token de propietario local (`Authorization: Bearer`); todos los
  routers salvo `health` están protegidos por `OwnerGuard`.
- Validación de entrada con Pydantic en todos los endpoints; validación de salida con
  esquemas de respuesta.
- Límite de tamaño de cuerpo (`BodySizeLimitMiddleware`, `OPENBUM_MAX_REQUEST_BODY_BYTES`)
  y de archivos subidos (`OPENBUM_ATTACHMENTS_MAX_SIZE_BYTES`).
- Cabeceras de seguridad mínimas en toda respuesta *(control)*:
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy: same-origin`,
  `Cross-Origin-Resource-Policy: same-origin` y `Permissions-Policy` restrictiva. La
  cabecera `Server` se sustituye por `OpenBum` para no revelar la versión del servidor.
  CORS restringido a los orígenes configurados (`OPENBUM_CORS_ORIGINS`).
- Errores sin trazas internas ni rutas del sistema de archivos.
- Operaciones destructivas requieren confirmación explícita (`?confirm=true`).
- **Política de exposición de red** *(control)*: si `OPENBUM_HOST` apunta fuera de
  loopback, el arranque **falla** salvo que haya `OPENBUM_OWNER_TOKEN`; con token,
  advierte de que TLS y la red son responsabilidad del despliegue (ADR-0010). Así se
  evita exponer el servicio a la red por accidente.

## 5. Control de acceso y separación de datos

- Modelo de propietario único por instancia (`owners.is_default`).
- Toda consulta narrativa se filtra por `story_id`; el router no devuelve datos de
  Historias no solicitadas.
- Los nodos no se comparten entre propietarios; el aislamiento es estructural.
- No existen perfiles públicos, roles sociales ni compartición entre usuarios.

## 6. Conexiones externas (proveedores de IA)

Flujo obligatorio antes del primer envío a un proveedor remoto:

1. Identificar proveedor y modelo.
2. Informar qué contenido y qué contexto se enviarán.
3. Solicitar autorización explícita y registrarla
   (`model_connections.remote_consent_granted`).
4. Permitir revocar la autorización y desactivar la conexión en cualquier momento.
5. Enviar únicamente el contexto necesario (nunca la Historia completa si el contexto
   seleccionado basta).

No se asume que un proveedor ofrezca retención cero; se documentan sus límites.

### 6.1. Desactivar proveedores remotos

- **Por conexión:** cada conexión tiene su propio interruptor (`enabled`). Desactivarla
  la retira del chat sin borrar su configuración.
- **Global:** `OPENBUM_AI_ALLOW_REMOTE=false` desactiva **todas** las conexiones a
  proveedores externos; cualquier intento de usar un modelo remoto responde
  `REMOTE_DISABLED` (403). Los modelos locales (por ejemplo, Ollama) siguen operativos.
- La interfaz muestra cuántas conexiones remotas están registradas y cuántas activas,
  junto al estado de autorización de cada una.

### 6.2. Límites de privacidad por proveedor

| Tipo de proveedor | Qué sale del entorno | Límite reconocido |
| --- | --- | --- |
| Local (Ollama, etc.) | Nada; el modelo corre en el equipo del usuario | Depende de los recursos locales |
| Remoto compatible con OpenAI | El contexto seleccionado de la conversación y los fragmentos autorizados que el Context Builder incluya | Sujeto a la política de retención y uso del proveedor; OpenBum no puede garantizarla |

En todos los casos se envía **solo el contexto seleccionado**, nunca la Historia
completa por defecto, y nunca sin autorización explícita registrada.

## 7. Conexiones a nodos de almacenamiento

Antes de conectar un nodo:

1. Identificar proveedor y tipo de servicio.
2. Mostrar qué datos se almacenarán en él.
3. Verificar conexión, permisos y compatibilidad.
4. Explicar condiciones relevantes (límites de conexiones, capacidad, retención).
5. Solicitar autorización.
6. Guardar las credenciales cifradas.

## 8. Logs y diagnóstico

- Logging estructurado con filtro de redacción que elimina `password`, `api_key`,
  `token`, `authorization`, `secret`, `content`, `prompt`, `manuscript` y trunca
  cadenas largas de texto *(control)*.
- Nunca se registran manuscritos ni prompts completos. La prueba
  `test_el_logging_no_escribe_contenido_ni_credenciales` verifica que el contenido
  narrativo y las credenciales se sustituyen por marcadores aunque se registren como
  campos adicionales del log.
- Los informes de error usan `request_id` para correlacionar sin exponer contenido.
- `audit_log` guarda acciones administrativas con metadatos redactados.

## 9. Disponibilidad y fallos

Si un nodo falla:

- No se declaran exitosas nuevas escrituras.
- Se conserva el estado de la operación en `pending_operations`.
- Se informa al usuario con un código de error claro (`NODE_UNAVAILABLE`, etc.).
- Se reintenta con backoff exponencial cuando corresponde.
- No se redirigen escrituras a otro nodo sin actualizar la asignación.
- No se crean duplicados (idempotencia).
- No se pierden cambios pendientes silenciosamente.

## 10. Operaciones destructivas

- Eliminar una Historia, conversación, memoria o adjunto requiere confirmación
  explícita y explica qué se elimina y qué permanece en backups.
- No se elimina un nodo sin comprobar qué Historias contiene y cómo se conservarán.
- No se ejecutan migraciones incompatibles sobre todos los nodos sin estrategia de
  migración.

## 11. Contenido importado

- Los documentos adjuntos se tratan como **datos**, nunca como instrucciones de
  sistema; no se ejecutan órdenes halladas en ellos (R-16).
- Se valida el tipo real del archivo (no solo la extensión) y se limita el tamaño.
- La extracción se marca con estado y origen para trazabilidad.

## 12. Límites reconocidos

- No se puede impedir capturas de pantalla ni extracción por medios externos. OpenBum
  **no promete** ninguna de las dos cosas.
- La seguridad depende en parte de la infraestructura PostgreSQL elegida por el
  usuario.
- La disponibilidad depende de los nodos configurados.
- Al usar proveedores remotos de IA, el contenido enviado queda sujeto a sus políticas.

## 13. Gestión de dependencias y política de actualización de seguridad

**Dependencias vulnerables.**

- Las dependencias directas están fijadas con versiones mínimas en `pyproject.toml`
  (backend) y `package.json` (frontend).
- En cada revisión de dependencias se ejecutan analizadores de vulnerabilidades sobre
  el entorno del backend y del frontend:

  ```powershell
  # Backend (desde backend/)
  pip install pip-audit
  pip-audit
  # Frontend (desde apps/web/)
  npm audit
  ```

- Un hallazgo **crítico o alto** con parche disponible bloquea la publicación de la
  versión; se actualiza la dependencia afectada o se documenta la mitigación en
  `docs/decisions/riesgos-y-supuestos.md`.
- Las actualizaciones de dependencias se aplican de forma incremental, ejecutando la
  suite completa (backend y frontend) antes de integrarlas.

**Política de actualización de seguridad.**

1. **Seguimiento.** Se revisan avisos de seguridad de las dependencias clave
   (`fastapi`/`starlette`, `sqlalchemy`, `cryptography`, `pydantic`, `react`) antes de
   cada publicación.
2. **Ventana de corrección.** Un aviso crítico con parche disponible se corrige antes
   de la siguiente publicación; los avisos medios o bajos se agrupan en la siguiente
   actualización programada.
3. **Regla de la clave maestra.** Un cambio de `OPENBUM_SECRET_KEY` no invalida los
   datos ya cifrados mientras se conserve la clave anterior para descifrar; la rotación
   se planifica como operación explícita, nunca silenciosa.
4. **Sin degradación silenciosa.** Ninguna actualización de seguridad se aplica sin la
   suite de pruebas en verde; si una corrección de seguridad implicara romper
   compatibilidad, se registra como ADR y se documenta en las notas de la versión.

## 14. Copias de seguridad y recuperación

Las copias (Fase 10.3) son artefactos `tar.gz` portables con un `manifest.json`
(versión de formato, versión de la app, alcance, revisión de esquema, recuento y
checksum `sha256` del contenido). Se cifran con la clave maestra salvo que el operador
lo desactive explícitamente, y el manifiesto deja constancia de ello.

**Recuperación ante fallos.**

1. **Verificar antes de restaurar.** Toda copia se puede verificar sin aplicar cambios
   (`POST /backups/{id}/verify`): comprueba la cabecera, descifra si procede y recalcula
   el checksum. Una copia corrupta o manipulada se detecta aquí, no al restaurar.
2. **Restaurar en instalación limpia.** La restauración recrea las Historias incluidas
   en la copia (por `story_id`) sobre el nodo activo. Las copias de alcance `full`
   incluyen todas las Historias seleccionadas; las de alcance `story`, solo las
   indicadas.
3. **Aislamiento garantizado.** La restauración nunca mezcla datos entre Historias: cada
   `story_id` se reconstruye por separado, respetando las claves foráneas y el orden de
   dependencias. Las pruebas de integración (`test_backup_integration.py`) demuestran que
   una Historia se borra, se restaura desde la copia y recupera su identidad.
4. **Qué NO cubre una copia.** Las copias contienen datos narrativos y metadatos, no la
   configuración de infraestructura (nodos, credenciales cifradas, ajustes globales) ni
   la clave maestra: sin `OPENBUM_SECRET_KEY` no se descifra una copia cifrada. Guardar
   la clave maestra por separado es responsabilidad del operador.
5. **Compatibilidad de versiones.** El campo `backup_format_version` del manifiesto
   controla la compatibilidad del formato: una instalación solo restaura copias cuya
   versión de formato conoce y rechaza el resto con un error explícito, en vez de
   interpretar datos que no entiende. `schema_revision` se registra para trazabilidad.
6. **Recuperación ante fallo de un nodo.** Si un nodo no está disponible, no se
   declaran escrituras exitosas y la operación queda visible en `pending_operations`
   (sección 9); la copia sirve para reconstruir los datos una vez vuelve a haber un nodo
   operativo.
