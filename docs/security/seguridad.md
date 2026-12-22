# Seguridad, privacidad y conexiones

**Documento:** `docs/security/seguridad.md`
**Versión:** 1.0
**Fase:** 0 — Preparación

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
- Autenticación por token de propietario local (`Authorization: Bearer`).
- Validación de entrada con Pydantic en todos los endpoints; validación de salida con
  esquemas de respuesta.
- Límite de tamaño de cuerpo y de archivos subidos.
- Cabeceras de seguridad mínimas y CORS restringido a los orígenes configurados.
- Errores sin trazas internas ni rutas del sistema de archivos.
- Operaciones destructivas requieren confirmación explícita en el cuerpo de la
  solicitud.
- Si se configura `OPENBUM_HOST=0.0.0.0`, el arranque emite una advertencia y exige
  token y TLS; la acción queda en `audit_log`.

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
  cadenas largas de texto.
- Nunca se registran manuscritos ni prompts completos.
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

- No se puede impedir capturas de pantalla ni extracción por medios externos.
- La seguridad depende en parte de la infraestructura PostgreSQL elegida por el
  usuario.
- La disponibilidad depende de los nodos configurados.
- Al usar proveedores remotos de IA, el contenido enviado queda sujeto a sus políticas.
