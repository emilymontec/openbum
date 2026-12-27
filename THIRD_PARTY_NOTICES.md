# Avisos de terceros — OpenBum

- **Documento:** THIRD_PARTY_NOTICES.md
- **Versión:** 1.0
- **Fase:** Fase 12 — Despliegue y distribución (subfase 12.2: Licencia y avisos de terceros)

## Introducción

OpenBum es una aplicación web privada de escritura narrativa asistida por IA y se distribuye
bajo la licencia **MIT** (véase el archivo [`LICENSE`](./LICENSE) en la raíz del proyecto).

Este documento enumera las dependencias de terceros declaradas por el proyecto y la licencia
bajo la que se distribuye cada una. El texto completo de cada licencia se encuentra en el propio
paquete distribuido (archivo `LICENSE`/`LICENSE.md`/`license.txt` dentro del paquete instalado o
publicado). No se reproduce aquí el texto íntegro de esas licencias.

Las licencias que se indican a continuación se obtuvieron leyendo los **metadatos reales** de los
paquetes instalados localmente (para Python, `*.dist-info/METADATA`; para Node, el campo `license`
del `package.json` de cada paquete en `apps/web/node_modules`). Cuando un dato no pudo verificarse
localmente se indica explícitamente en lugar de suponerse.

> Nota sobre versiones: la columna «Versión declarada» reproduce el rango de versión declarado en
> `backend/pyproject.toml` y `apps/web/package.json`. La licencia se verificó contra la versión
> realmente instalada en el entorno local de desarrollo, que puede ser más reciente que el mínimo
> declarado.

---

## Backend (Python)

Fuente de las dependencias declaradas: `backend/pyproject.toml`.

### Dependencias de ejecución (runtime)

| Dependencia | Versión declarada | Licencia (SPDX) | Proyecto / Nota |
| --- | --- | --- | --- |
| fastapi | `>=0.115.0` | MIT | https://pypi.org/project/fastapi/ (metadato `License-Expression: MIT`; verificado en 0.123.10) |
| uvicorn[standard] | `>=0.32.0` | BSD-3-Clause | https://pypi.org/project/uvicorn/ (metadato `License-Expression: BSD-3-Clause`; verificado en 0.46.0) |
| pydantic | `>=2.9.0` | MIT | https://pypi.org/project/pydantic/ (campo `License: MIT`; verificado en 2.10.3) |
| pydantic-settings | `>=2.14.2` | MIT | https://pypi.org/project/pydantic-settings/ (clasificador `License :: OSI Approved :: MIT License`; verificado en 2.14.2) |
| sqlalchemy[asyncio] | `>=2.0.36` | MIT | https://pypi.org/project/SQLAlchemy/ (campo `License: MIT`; verificado en 2.0.36) |
| asyncpg | `>=0.30.0` | Apache-2.0 | https://pypi.org/project/asyncpg/ (metadato `License-Expression: Apache-2.0`; verificado en 0.32.0) |
| alembic | `>=1.14.0` | MIT | https://pypi.org/project/alembic/ (metadato `License-Expression: MIT`; verificado en 1.20.1) |
| cryptography | `>=46.0.7` | Apache-2.0 OR BSD-3-Clause | https://pypi.org/project/cryptography/ (metadato `License-Expression`; doble licencia; verificado en 46.0.7) |
| httpx | `>=0.27.0` | BSD-3-Clause | https://pypi.org/project/httpx/ (campo `License: BSD-3-Clause`; verificado en 0.28.1) |
| python-docx | `>=1.1.0` | MIT | https://pypi.org/project/python-docx/ (campo `License: MIT`; verificado en 1.2.0) |
| reportlab | `>=4.2.0` | BSD (ReportLab; ver `license.txt` del paquete) | https://pypi.org/project/reportlab/ (clasificador `License :: OSI Approved :: BSD License`; sin SPDX explícito en metadatos; verificado en 4.2.5) |
| **EbookLib** | `>=0.18` | **AGPL-3.0-or-later** | https://pypi.org/project/EbookLib/ (metadato `License: GNU Affero General Public License v3 or later (AGPLv3+)`; verificado en 0.21) — **requiere revisión para distribución bajo MIT** |
| python-multipart | `>=0.0.31` | Apache-2.0 | https://pypi.org/project/python-multipart/ (metadato `License-Expression: Apache-2.0`; verificado en 0.0.31) |
| pypdf | `>=6.21.4` | BSD-3-Clause | https://pypi.org/project/pypdf/ (metadato `License-Expression: BSD-3-Clause`; verificado en 6.21.4) |
| striprtf | `>=0.0.26` | BSD-3-Clause | https://pypi.org/project/striprtf/ (metadato `License-Expression: BSD-3-Clause`; verificado en 0.0.35) |

### Dependencias de desarrollo (`optional-dependencies.dev`)

| Dependencia | Versión declarada | Licencia (SPDX) | Proyecto / Nota |
| --- | --- | --- | --- |
| pytest | `>=8.3.0` | MIT | https://pypi.org/project/pytest/ (metadato `License-Expression: MIT`; verificado en 9.2.0) |
| pytest-asyncio | `>=0.24.0` | Apache-2.0 | https://pypi.org/project/pytest-asyncio/ (metadato `License-Expression: Apache-2.0`; verificado en 1.5.0) |
| mypy | `>=1.13.0` | MIT | https://pypi.org/project/mypy/ (metadato `License-Expression: MIT`; verificado en 2.4.1) |
| ruff | `>=0.8.0` | MIT | https://pypi.org/project/ruff/ (metadato `License-Expression: MIT`; verificado en 0.17.5) |
| types-reportlab | `>=4.2.0` | Apache-2.0 | https://pypi.org/project/types-reportlab/ (metadato `License-Expression: Apache-2.0`; verificado en 5.1.3.20261221) |

---

## Frontend (Node / npm)

Fuente de las dependencias declaradas: `apps/web/package.json`.

### Dependencias de ejecución (runtime)

| Dependencia | Versión declarada | Licencia (SPDX) | Proyecto / Nota |
| --- | --- | --- | --- |
| @tanstack/react-query | `^5.59.16` | MIT | https://www.npmjs.com/package/@tanstack/react-query (campo `license: MIT`; verificado en 5.108.4) |
| @tiptap/extension-placeholder | `^2.11.5` | MIT | https://www.npmjs.com/package/@tiptap/extension-placeholder (verificado en 2.11.5) |
| @tiptap/pm | `^2.11.5` | MIT | https://www.npmjs.com/package/@tiptap/pm (verificado en 2.11.5) |
| @tiptap/react | `^2.11.5` | MIT | https://www.npmjs.com/package/@tiptap/react (verificado en 2.11.5) |
| @tiptap/starter-kit | `^2.11.5` | MIT | https://www.npmjs.com/package/@tiptap/starter-kit (verificado en 2.11.5) |
| lucide-react | `^0.460.0` | ISC | https://www.npmjs.com/package/lucide-react (campo `license: ISC`; verificado en 0.460.0) |
| react | `^18.3.1` | MIT | https://www.npmjs.com/package/react (verificado en 18.3.1) |
| react-dom | `^18.3.1` | MIT | https://www.npmjs.com/package/react-dom (verificado en 18.3.1) |
| react-router-dom | `^7.18.8` | MIT | https://www.npmjs.com/package/react-router-dom (verificado en 7.18.8) |
| zustand | `^4.5.5` | MIT | https://www.npmjs.com/package/zustand (verificado en 4.5.7) |

### Dependencias de desarrollo (devDependencies)

| Dependencia | Versión declarada | Licencia (SPDX) | Proyecto / Nota |
| --- | --- | --- | --- |
| @testing-library/dom | `^10.4.0` | MIT | https://www.npmjs.com/package/@testing-library/dom (verificado en 10.4.2) |
| @testing-library/jest-dom | `^6.6.3` | MIT | https://www.npmjs.com/package/@testing-library/jest-dom (verificado en 6.9.1) |
| @testing-library/react | `^16.0.1` | MIT | https://www.npmjs.com/package/@testing-library/react (verificado en 16.3.3) |
| @testing-library/user-event | `^14.5.2` | MIT | https://www.npmjs.com/package/@testing-library/user-event (verificado en 14.6.13) |
| @types/node | `^22.8.6` | MIT | https://www.npmjs.com/package/@types/node (verificado en 22.20.7) |
| @types/react | `^18.3.12` | MIT | https://www.npmjs.com/package/@types/react (verificado en 18.3.32) |
| @types/react-dom | `^18.3.1` | MIT | https://www.npmjs.com/package/@types/react-dom (verificado en 18.3.7) |
| @typescript-eslint/eslint-plugin | `^8.12.2` | MIT | https://www.npmjs.com/package/@typescript-eslint/eslint-plugin (verificado en 8.74.0) |
| @typescript-eslint/parser | `^8.12.2` | MIT | https://www.npmjs.com/package/@typescript-eslint/parser (verificado en 8.74.0) |
| @vitejs/plugin-react | `^4.3.3` | MIT | https://www.npmjs.com/package/@vitejs/plugin-react (verificado en 4.7.0) |
| autoprefixer | `^10.4.20` | MIT | https://www.npmjs.com/package/autoprefixer (verificado en 10.7.1) |
| eslint | `^8.57.1` | MIT | https://www.npmjs.com/package/eslint (verificado en 8.57.1) |
| eslint-plugin-react-hooks | `^4.6.2` | MIT | https://www.npmjs.com/package/eslint-plugin-react-hooks (verificado en 4.6.2) |
| eslint-plugin-react-refresh | `^0.4.14` | MIT | https://www.npmjs.com/package/eslint-plugin-react-refresh (verificado en 0.4.26) |
| jsdom | `^25.0.1` | MIT | https://www.npmjs.com/package/jsdom (verificado en 25.0.1) |
| postcss | `^8.4.47` | MIT | https://www.npmjs.com/package/postcss (verificado en 8.5.34) |
| prettier | `^3.3.3` | MIT | https://www.npmjs.com/package/prettier (verificado en 3.10.1) |
| tailwindcss | `^3.4.14` | MIT | https://www.npmjs.com/package/tailwindcss (verificado en 3.4.19) |
| typescript | `^5.6.3` | Apache-2.0 | https://www.npmjs.com/package/typescript (campo `license: Apache-2.0`; verificado en 5.9.3) |
| vite | `^5.4.10` | MIT | https://www.npmjs.com/package/vite (verificado en 5.4.21) |
| vitest | `^2.1.4` | MIT | https://www.npmjs.com/package/vitest (verificado en 2.1.9) |

---

## Nota final sobre dependencias transitivas y compatibilidad

- Las tablas anteriores enumeran únicamente las dependencias **directas** declaradas por OpenBum.
  Las dependencias **transitivas** no se listan aquí una por una. Su inventario exacto y sus
  versiones quedan fijados («pineados») en `backend/requirements.lock` (ecosistema Python) y en
  `apps/web/package-lock.json` (ecosistema Node). Las licencias de esos paquetes transitivos
  pueden consultarse en los propios paquetes (metadatos del paquete instalado).
- Si del análisis anterior resultara alguna licencia **incompatible con la licencia MIT** bajo la
  que se distribuye OpenBum, deberá revisarse antes de distribuir el software. En particular,
  **EbookLib** se distribuye bajo **AGPL-3.0-or-later**, una licencia copyleft fuerte cuyas
  implicaciones deben evaluarse expresamente antes de cualquier distribución pública del binario
  o del código que enlace con ella.
- Datos no verificables: en la verificación local, todos los paquetes directos de Python y de Node
  estaban instalados y sus metadatos de licencia pudieron leerse; no quedaron licencias sin
  verificar. El único caso sin identificador SPDX explícito en sus metadatos fue **reportlab**
  (clasificador genérico «BSD License»), por lo que se indica como BSD sin afirmar una variante
  SPDX concreta.
