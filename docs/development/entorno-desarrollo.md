# Entorno de desarrollo

**Documento:** `docs/development/entorno-desarrollo.md`
**Versión:** 1.0
**Fase:** 0/1

---

## 1. Requisitos

| Herramienta | Versión mínima | Uso |
| --- | --- | --- |
| Python | 3.12 | Backend |
| Node.js | 20 (probado con 22) | Frontend |
| npm | 10 | Dependencias del frontend |
| Docker | 24 (probado con 29) | Control Database y nodos PostgreSQL locales |
| PostgreSQL | 15+ | Si se usa una instancia propia en lugar de Docker |
| Sistemas operativos | Windows 10+, Linux, macOS | Objetivo inicial multiplataforma; desarrollo principal en Windows, ejecución en contenedores Docker |

## 2. Estructura del repositorio

```text
openbum/
├── apps/
│   ├── web/                     # React + TypeScript + Vite
│   └── desktop/                 # Reservado (empaquetado futuro)
├── backend/
│   ├── app/
│   │   ├── api/                 # rutas, dependencias, middleware
│   │   ├── core/                # config, seguridad, logging, errores, eventos
│   │   ├── database/            # control_db, nodes, registry, router, placement,
│   │   │                        # repositories, migrations, transactions, health
│   │   ├── modules/             # dominios narrativos (stories, …)
│   │   ├── ai/                  # gateway, providers, adapters, agents, orchestrator
│   │   ├── shared/              # utilidades y contratos sin dominio
│   │   └── main.py
│   ├── migrations/
│   │   ├── control/             # Alembic de la Control Database
│   │   └── node/                # Alembic del esquema narrativo
│   ├── tests/
│   └── pyproject.toml
├── infrastructure/
│   ├── docker/                  # docker-compose de desarrollo
│   ├── postgres/                # scripts de inicialización
│   ├── deployment/              # notas de despliegue
│   ├── monitoring/              # notas de observabilidad
│   └── scripts/
├── docs/
├── scripts/
├── .env.example
├── .gitignore
├── README.md
├── CONTRIBUTING.md
├── LICENSE
└── roadmap.md
```

## 3. Puesta en marcha

### 3.1. Variables de entorno

```powershell
Copy-Item .env.example .env
python -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

Copia el valor generado en `OPENBUM_SECRET_KEY` dentro de `.env`.

### 3.2. Infraestructura PostgreSQL (desarrollo)

```powershell
docker compose -f infrastructure/docker/docker-compose.yml up -d
docker compose -f infrastructure/docker/docker-compose.yml ps
```

Levanta tres instancias: `openbum-control` (puerto 55430), `openbum-node-1` (55431) y
`openbum-node-2` (55432). La Control Database se migra automáticamente al arrancar el
backend si `OPENBUM_AUTO_MIGRATE=true`.

### 3.3. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
alembic -c migrations/control/alembic.ini upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Documentación interactiva: `http://127.0.0.1:8000/docs`.

### 3.4. Frontend

```powershell
cd apps/web
npm install
npm run dev
```

Interfaz: `http://127.0.0.1:5173`.

### 3.5. Registrar el primer nodo

Con el backend en marcha, desde la interfaz (`Nodos de almacenamiento`) o por API:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/nodes `
  -H "Content-Type: application/json" -H "Idempotency-Key: seed-node-1" `
  -d '{"name":"node-1","provider":"postgres","service_type":"self_hosted","host":"127.0.0.1","port":55432,"database_name":"openbum_node_1","username":"openbum","password":"openbum"}'

curl.exe -X POST http://127.0.0.1:8000/api/v1/nodes/<node_id>/test
curl.exe -X POST http://127.0.0.1:8000/api/v1/nodes/<node_id>/setup
```

`setup` inicializa el esquema del nodo y lo activa.

## 4. Pruebas

```powershell
cd backend
pytest -m "not integration"     # unitarias, sin PostgreSQL
pytest -m integration           # requieren PostgreSQL (usa OPENBUM_TEST_* del .env)
```

Las pruebas de integración se omiten automáticamente si no hay PostgreSQL accesible.

Frontend:

```powershell
cd apps/web
npm run test
npm run typecheck
```

## 5. Calidad de código

| Ámbito | Herramienta | Comando |
| --- | --- | --- |
| Lint Python | Ruff | `ruff check app tests` |
| Formato Python | Ruff format | `ruff format --check app tests` |
| Tipos Python | mypy (modo estricto) | `mypy app` |
| Lint/Formato TS | ESLint + Prettier | `npm run lint` / `npm run format` |
| Tipos TS | tsc | `npm run typecheck` |

## 6. Convenciones

- Ramas: `main` (estable), `feat/*`, `fix/*`, `chore/*`.
- Commits: `tipo(alcance): descripción` en imperativo.
- Python: `snake_case` para funciones y variables, `PascalCase` para clases, tipos
  explícitos en las fronteras del módulo.
- TypeScript: `camelCase` para funciones y variables, `PascalCase` para componentes y
  tipos, sin `any` implícito.
- Nada de lógica de dominio en las rutas de la API: las rutas validan y delegan.
- Un dominio nunca importa los modelos de otro dominio.

## 7. Política de dependencias

Antes de añadir una dependencia se verifica licencia (compatible con MIT), mantenimiento
activo, tamaño, seguridad y ausencia de funciones propietarias requeridas por el núcleo.
Toda dependencia nueva se justifica en el ADR correspondiente o en la descripción del
cambio.

## 8. Aislamiento y seguridad en desarrollo

- El backend escucha en `127.0.0.1`; no se expone a la red durante el desarrollo.
- `.env` nunca se versiona; solo `.env.example`.
- Los datos de los contenedores viven en volúmenes nombrados y no forman parte del
  repositorio.
- Los logs no contienen manuscritos, prompts ni credenciales.
