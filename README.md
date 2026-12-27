# OpenBum

Plataforma privada de escritura narrativa asistida por IA. Organiza el trabajo en
**Historias** (cada una, un universo alternativo independiente), con múltiples
conversaciones dentro de cada Historia, sobre un almacenamiento Multi-DB que separa
los metadatos de infraestructura de los datos narrativos.

- Aplicación **privada**: sin funciones sociales ni de publicación.
- **Cuentas de usuario**: registro, acceso y recuperación de contraseña por correo;
  cada cuenta solo ve sus propias Historias.
- **Sin datos narrativos ni secretos en el navegador**: el estado temporal vive en
  memoria; los datos narrativos residen únicamente en los nodos PostgreSQL
  administrados por el backend.
- **Confirmación real de guardado**: la interfaz solo muestra «guardado confirmado»
  cuando el backend confirma la persistencia (bloque `persistence.confirmed`).

Versión actual: **1.0.0**. Consulta [CHANGELOG.md](CHANGELOG.md).

## Arquitectura

- **Control Database**: metadatos de infraestructura y configuración (propietarios,
  nodos de almacenamiento, catálogo de Historias, asignaciones, enrutamiento, ajustes
  y auditoría). Nunca contiene manuscritos ni conversaciones.
- **Storage Nodes**: esquema narrativo (Historias, conversaciones, mensajes, memoria…),
  aislado por `story_id`. Un nodo PostgreSQL por Historia (Multi-DB).
- **Storage Router**: decide en qué nodo vive cada Historia según la política activa y
  abre la conexión; los módulos de dominio nunca conocen la infraestructura.

Detalle en `docs/architecture/arquitectura-general.md` y
`docs/architecture/modelo-datos.md`.

## Estructura del repositorio

```text
openbum/
├── apps/
│   ├── web/          # Frontend (Vite + React + TypeScript)
│   └── desktop/      # Reservado para el empaquetado de escritorio
├── backend/          # API (FastAPI) + migraciones Alembic (control y node)
├── docs/             # Requisitos, arquitectura, contrato de API, ADR y seguridad
├── infrastructure/   # Docker Compose (Control DB + Storage Nodes) e init de Postgres
├── roadmap.md        # Fases y estado del proyecto
└── instrucciones-proyecto.txt  # Especificación funcional original
```

## Puesta en marcha

Requisitos: Python 3.12, Node.js 20+ y Docker.

```powershell
# 1. Bases de datos locales (Control DB + dos nodos)
docker compose -f infrastructure/docker/docker-compose.yml up -d

# 2. Configuración del backend
Copy-Item .env.example .env
# Genera y pega OPENBUM_SECRET_KEY:
python -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())"

# 3. Backend
cd backend
pip install -e ".[dev]"
uvicorn app.main:app --reload

# 4. Frontend (otra terminal)
cd apps/web
npm install
npm run dev
```

El frontend queda en `http://127.0.0.1:5173` y la API en
`http://127.0.0.1:8000/api/v1` (documentación interactiva en `/docs`).

## Pruebas

```powershell
# Backend (unitarias; las de integración se omiten si no hay PostgreSQL)
cd backend
pytest

# Frontend
cd apps/web
npm test
```

Las pruebas de integración del backend requieren `OPENBUM_TEST_CONTROL_DATABASE_URL`
y `OPENBUM_TEST_NODE_DATABASE_URL` (ver `.env.example`).

## Documentación

- `docs/specification/requisitos.md` — requisitos y criterios de aceptación.
- `docs/api/contratos-api.md` — contrato REST v1.
- `docs/architecture/` — arquitectura general y modelo de datos.
- `docs/decisions/registro-adr.md` — decisiones de arquitectura.
- `docs/decisions/riesgos-y-supuestos.md` — riesgos y supuestos.
- `docs/security/seguridad.md` — modelo de seguridad.
- `docs/development/entorno-desarrollo.md` — entorno y convenciones.
- `docs/deployment/despliegue-y-release.md` — despliegue, release, actualización y rollback.
- `docs/user/guia-usuario.md` — guía para la persona usuaria.
- [CHANGELOG.md](CHANGELOG.md) — notas de versión.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — licencias de terceros.
- `roadmap.md` — fases y estado.

## Reportar errores y contribuir

- **Errores y sugerencias**: abre un *issue* con la plantilla
  `.github/ISSUE_TEMPLATE/bug_report.md`. No incluyas datos narrativos ni
  personales en los reportes públicos.
- **Contribuir al código**: consulta [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencia

MIT. Consulta [LICENSE](LICENSE) y [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
