# Registro de cambios

Todos los cambios relevantes de OpenBum se documentan en este archivo.

El formato sigue, de forma orientativa, [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/)
y el proyecto usa [versionado semántico](https://semver.org/lang/es/) (SemVer).

## [1.0.0] — 2026-12-27

Primera versión estable: aplicación web privada de escritura narrativa asistida por
IA, con cuentas de usuario, almacenamiento Multi-DB y capacidad de exportación
(Fases 0–12 del `roadmap.md`).

### Añadido

- **Cuentas y sesiones (Fase 12).** Registro público, inicio y cierre de sesión,
  sesiones con token opaco (solo se guarda su *hash*) y recuperación de contraseña
  de un solo uso por correo SMTP. Identidad por petición (`Principal`) con
  aislamiento por cuenta de las Historias y cuotas de uso por cuenta y mes natural.
  Contrato `/api/v1/auth` (`register`, `login`, `logout`, `me`,
  `password-reset/request`, `password-reset/confirm`).
- **Interfaz de cuentas en el frontend.** Pantallas de registro, acceso,
  solicitud y restablecimiento de contraseña; protección de las rutas de la
  aplicación; panel de cuenta y cierre de sesión. Todo el estado narrativo sigue
  viviendo solo en el backend (ADR-0014).
- **Arquitectura Multi-DB.** *Control Database* para metadatos e identidad y
  *Storage Nodes* PostgreSQL para el contenido narrativo, con un *Storage Router*
  que decide y abre la conexión por Historia.
- **Historias, fandoms, conversaciones y memoria.** Universos alternativos
  independientes; fichas base de fandom (personajes, relaciones, fuentes); chat con
  modelos de IA y *Context Builder*; memoria narrativa con propuestas sujetas a
  aprobación.
- **Manuscritos.** Edición con autoguardado confirmado por el backend, versiones
  con *checksum* y puntos de control.
- **Adjuntos y referencias (Fase 9).** Importación de documentos (TXT, Markdown,
  PDF, DOCX), extracción de texto y trazabilidad de origen; el contenido importado
  se trata siempre como datos, nunca como instrucciones.
- **Modelos de IA (AI Gateway).** Registro de conexiones con proveedores locales y
  remotos, catálogo de modelos, perfiles de escritura y *prompt improver*.
- **Copias de seguridad y exportación (Fases 6 y 10).** Backups de Control
  Database y de nodos, verificación de integridad, restauración y exportación de
  obras (DOCX, PDF, EPUB, Markdown, TXT).
- **Diagnóstico.** Endpoints de salud (`/health`, `/health/ready`,
  `/health/nodes`) e interfaces de detección, nodos y enrutamiento.
- **Despliegue y distribución (Fase 12).** Documentación de despliegue y release,
  guía de usuario, licencia (MIT), avisos de terceros, *lockfiles* de dependencias
  y automatización de integración y entrega (CI).

### Seguridad

- Contraseñas con *hash* `scrypt`; la contraseña en claro nunca se almacena ni se
  registra.
- Tokens de sesión opacos: el servidor guarda solo su *hash* (SHA-256).
- Enlaces de recuperación de un solo uso, con caducidad corta y sin revelar si un
  correo está registrado.
- Secretos (credenciales de nodos y proveedores) cifrados en reposo con
  AES-256-GCM y clave maestra externa; nunca se devuelven completos por la API ni
  se escriben en los *logs*.
- El backend escucha en *loopback* de forma predeterminada; exponerlo a Internet
  exige TLS en el proxy inverso (ADR-0021).

### Cambios incompatibles

- Los *routers* de dominio pasan de `OwnerGuard` a `AccountGuard`. El token de
  propietario local (`OPENBUM_API_TOKEN`) se sigue admitiendo como credencial de
  instancia privada autogestionada (ADR-0010), en paralelo a las cuentas
  (ADR-0022).

### Actualización

- Nueva migración de la Control Database: **`control_0006_accounts`**, que añade
  las columnas de identidad a `owners` y crea `owner_sessions`,
  `password_reset_tokens` y `usage_counters`.
- Nuevas variables de configuración (cuentas, sesiones, SMTP y cuotas); consulta
  `.env.example` y `docs/deployment/despliegue-y-release.md` §3.
- En producción es obligatorio definir `OPENBUM_SMTP_HOST`: sin él, los correos de
  recuperación solo se escriben en el *log*.
- Sigue el procedimiento de actualización y *rollback* de
  `docs/deployment/despliegue-y-release.md` §8 (versión detectada, backup previo,
  migración, verificación de integridad).

### Notas

- OpenBum **no** habilita la publicación ni el intercambio de historias: es una
  aplicación privada (requisito permanente).
- Antes de distribuir públicamente, revisa
  [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md): el paquete `EbookLib` se
  distribuye bajo AGPL-3.0-or-later y su compatibilidad con la licencia MIT del
  proyecto debe evaluarse expresamente.
