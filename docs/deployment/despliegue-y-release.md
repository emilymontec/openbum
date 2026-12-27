# Despliegue y release

**Documento:** `docs/deployment/despliegue-y-release.md`
**Versión:** 1.0
**Fase:** 12 — Despliegue y distribución (12.2 y 12.5)

Recoge cómo desplegar, actualizar y revertir OpenBum en la infraestructura
centralizada: frontend y backend operados por OpenBum, con PostgreSQL
administrado por OpenBum (Fase 12.1). Complementa `docs/development/entorno-desarrollo.md`,
que describe el entorno local de desarrollo.

---

## 1. Arquitectura de despliegue

- **Frontend** (`apps/web`): aplicación React + TypeScript + Vite servida como
  sitio estático.
- **Backend** (`backend/`): API FastAPI (ASGI) servida con Uvicorn/Gunicorn detrás
  de un proxy inverso con TLS.
- **PostgreSQL**: Control Database (identidad y metadatos) y uno o más nodos
  narrativos. El acceso se abstrae mediante el *Storage Router*; la incorporación
  de nodos adicionales es gradual.
- **Correo saliente**: un servidor **SMTP** para los correos de recuperación de
  cuenta (obligatorio en producción).

## 2. Requisitos

| Componente | Requisito |
| --- | --- |
| Python | 3.12 |
| Node.js | 20+ |
| PostgreSQL | 15+ |
| TLS | Terminado en el proxy inverso (el backend escucha en loopback por defecto, ADR-0021) |
| SMTP | Servidor accesible para el correo de recuperación |

## 3. Configuración

Toda la configuración se lee de variables con prefijo `OPENBUM_` (o de un archivo
`.env`). Copia `.env.example` a `.env` y ajusta los valores. Además de las
variables generales (aplicación, `OPENBUM_SECRET_KEY`, Control Database, CORS),
la Fase 12 añade:

### 3.1. Cuentas y sesiones

| Variable | Predeterminado | Descripción |
| --- | --- | --- |
| `OPENBUM_ACCOUNTS_ENABLED` | `true` | Habilita el registro y el acceso por cuenta. |
| `OPENBUM_AUTH_SESSION_TTL_HOURS` | `720` | Validez de una sesión (token opaco). |
| `OPENBUM_AUTH_RESET_TOKEN_TTL_MINUTES` | `30` | Validez del enlace de recuperación. |
| `OPENBUM_AUTH_MIN_PASSWORD_LENGTH` | `8` | Longitud mínima de la contraseña. |
| `OPENBUM_FRONTEND_BASE_URL` | `http://127.0.0.1:5173` | URL base usada para construir el enlace de recuperación. |

### 3.2. Correo saliente (SMTP)

| Variable | Predeterminado | Descripción |
| --- | --- | --- |
| `OPENBUM_SMTP_HOST` | *(vacío)* | Servidor SMTP. **Vacío = los correos se registran en el log** (solo para desarrollo). |
| `OPENBUM_SMTP_PORT` | `587` | Puerto SMTP. |
| `OPENBUM_SMTP_USERNAME` / `OPENBUM_SMTP_PASSWORD` | *(vacío)* | Credenciales SMTP (opcionales). |
| `OPENBUM_SMTP_USE_TLS` | `true` | Usa STARTTLS. |
| `OPENBUM_SMTP_FROM` | `no-reply@openbum.local` | Remitente de los correos. |

> En producción, define `OPENBUM_SMTP_HOST`: con el valor vacío, el enlace de
> recuperación **no** se envía por correo, solo se escribe en el log.

### 3.3. Cuotas de uso

| Variable | Predeterminado | Descripción |
| --- | --- | --- |
| `OPENBUM_QUOTA_ENABLED` | `false` | Activa el límite de uso por cuenta sobre las operaciones de IA. |
| `OPENBUM_QUOTA_AI_REQUESTS_PER_PERIOD` | `1000` | Máximo de solicitudes al AI Gateway por cuenta y mes natural. |

Al superar la cuota, las operaciones facturables responden `429 QUOTA_EXCEEDED`.

## 4. Migraciones

La Control Database se migra con Alembic. Las cuentas usan la revisión
`control_0006_accounts`, que añade las columnas de identidad a `owners` y crea
`owner_sessions`, `password_reset_tokens` y `usage_counters`.

```powershell
cd backend
alembic -c migrations/control/alembic.ini upgrade head
alembic -c migrations/control/alembic.ini current
```

Con `OPENBUM_AUTO_MIGRATE=true`, la Control Database se migra automáticamente al
arrancar el backend. Los nodos narrativos se inicializan con su propio esquema
(`POST /api/v1/nodes/{id}/setup`).

## 5. Puesta en marcha

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
alembic -c migrations/control/alembic.ini upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend
cd apps/web
npm ci
npm run build      # genera los estáticos para servir con el proxy inverso
```

Sirve el frontend como sitio estático detrás del proxy y enruta `/api/v1` al
backend. Configura `OPENBUM_CORS_ORIGINS` con el origen real del frontend.

## 6. Preparación de release (12.2)

Checklist de la versión `1.0.0`:

- [x] **Versión semántica** `1.0.0` en `backend/pyproject.toml`,
  `backend/app/core/config/settings.py` (`version`) y `apps/web/package.json`.
- [x] **Migraciones revisadas**: Control Database en `control_0006_accounts` y
  nodos en `node_0006_attachments`; aplicables desde cero sin pasos manuales.
- [x] **Dependencias congeladas**: `backend/requirements.lock` (generado con
  `scripts/freeze_backend.py`) y `apps/web/package-lock.json`.
- [x] **Pruebas completas** (ver §7).
- [x] **Revisión de vulnerabilidades**: `pip-audit` (backend) y `npm audit`
  (frontend) sin vulnerabilidades conocidas en las dependencias directas.
- [x] **Notas de versión** en [`CHANGELOG.md`](../../CHANGELOG.md).
- [x] **Licencia y avisos de terceros**: [`LICENSE`](../../LICENSE) (MIT) y
  [`THIRD_PARTY_NOTICES.md`](../../THIRD_PARTY_NOTICES.md).
- [x] **Despliegue automatizado**: workflows de GitHub Actions
  (`.github/workflows/ci.yml` y `release.yml`).
- [x] **Mecanismo de actualización y rollback**: `scripts/deploy/update.py` y
  `scripts/deploy/rollback.py` (ver §8).
- [x] **Backup verificado** antes de actualizar (el script de actualización crea
  y el de rollback verifica la copia previa).

> **Aviso de licencias.** `THIRD_PARTY_NOTICES.md` documenta que `EbookLib`
> (dependencia del exportador EPUB) se distribuye bajo **AGPL-3.0-or-later**. Su
> compatibilidad con la licencia MIT del proyecto debe evaluarse expresamente
> antes de cualquier distribución pública (riesgo `R-19`).

## 6.1. Integración y entrega continua

| Workflow | Disparador | Qué hace |
| --- | --- | --- |
| `ci.yml` | `push` a `main`/`master`, *pull request* o manual | Backend: `ruff`, `mypy`, `pytest`. Frontend: `typecheck`, `lint`, `test`, `build`; publica el artefacto `openbum-web-dist`. |
| `release.yml` | etiqueta `v*` o manual | Construye el paquete del backend y los estáticos del frontend, genera los *checksums* SHA-256 y publica el *release* con los artefactos. |

## 7. Verificación previa (calidad)

```powershell
cd backend
ruff check app tests
mypy app
pytest -m "not integration and not narrative_eval and not performance"
pytest -m integration            # requiere PostgreSQL de pruebas (OPENBUM_TEST_*)
```

El sistema de cuentas se verifica en `backend/tests/test_accounts.py` (lógica
pura) y `backend/tests/test_accounts_integration.py` (extremo a extremo contra
PostgreSQL).

## 8. Actualización y rollback (12.5)

Procedimiento de actualización:

1. **Detectar la versión instalada** (`GET /api/v1/health` expone la versión).
2. **Backup** de la Control Database y de los nodos antes de migrar.
3. **Aplicar migraciones** (`alembic ... upgrade head`).
4. **Verificar integridad** tras el arranque: salud de la API y de los nodos
   (`/api/v1/health`, estado de nodos) y una operación de lectura.
5. **Documentar cambios incompatibles** en las notas de versión.

Rollback:

1. Detener el servicio nuevo y **restaurar el backup** de las bases.
2. Revertir el código a la versión anterior (etiqueta/commit previos).
3. Si la migración es reversible, `alembic ... downgrade <revisión_anterior>`;
   en caso contrario, restaurar desde el backup del paso 1.
4. Reanudar el servicio y verificar la salud.

> Las migraciones de cuentas (`control_0006_accounts`) son reversibles
> (`downgrade` elimina las tres tablas nuevas y retira las columnas añadidas a
> `owners`); aun así, cualquier pérdida de datos exige restaurar el backup.

### 8.1. Scripts de apoyo

Los pasos anteriores pueden automatizarse con dos scripts (Python, sin
dependencias externas):

```powershell
# Actualización: detecta la versión, crea el backup, migra y verifica
python scripts/deploy/update.py --base-url https://api.openbum.example/api/v1
# (el token se toma de --token o de OPENBUM_API_TOKEN; --skip-backup lo omite)
python scripts/deploy/update.py --dry-run          # simula sin tocar nada

# Rollback: verifica y restaura una copia, y/o revierte la migración
python scripts/deploy/rollback.py --backup-id <uuid> --token <token>
python scripts/deploy/rollback.py --backup-id <uuid> --downgrade control_0005_backups
python scripts/deploy/rollback.py --backup-id <uuid> --dry-run
```

`update.py` exige conocer la versión instalada (`GET /health`) y crear la copia
previa; `rollback.py` verifica la integridad de la copia (`POST /backups/{id}/verify`)
antes de restaurarla y comprueba la salud al terminar.

## 9. Distribución (12.4)

- **Código fuente**: se publica bajo la licencia MIT ([`LICENSE`](../../LICENSE),
  ADR-0015); véase también [`THIRD_PARTY_NOTICES.md`](../../THIRD_PARTY_NOTICES.md).
- **Releases y checksums**: el workflow `release.yml` publica el paquete del
  backend y los estáticos del frontend junto con `SHA256SUMS-backend.txt`.
- **Documentación**: esta guía, la [guía de usuario](../user/guia-usuario.md) y el
  resto de `docs/`.
- **Instrucciones para contribuir**: [`CONTRIBUTING.md`](../../CONTRIBUTING.md).
- **Canal de reporte de errores**: *issues* del repositorio, con la plantilla
  `.github/ISSUE_TEMPLATE/bug_report.md` (exige no adjuntar datos narrativos ni
  personales).
- **Donaciones voluntarias**: **decisión de esta versión: no habilitar**. La
  página informativa no incluye mecanismos de donación; se reevaluará en fases
  posteriores. El servicio no monetiza el contenido de las Historias.
- **Sin publicación ni intercambio de historias**: la aplicación es privada y no
  ofrece funciones de publicación, compartición o comunidad (requisito
  permanente, ADR-0014 y afines).
