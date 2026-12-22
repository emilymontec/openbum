# OpenBum — Web

Frontend de OpenBum (Fase 1): interfaz de escritura narrativa privada, sin funciones
sociales ni de publicación. Gestiona **Historias**, **nodos de almacenamiento
PostgreSQL**, **enrutamiento** y **ajustes**.

## Reglas del proyecto (no negociables)

- **Sin almacenamiento narrativo en el navegador.** No se usa `localStorage`,
  `sessionStorage` ni `IndexedDB` para datos narrativos. El estado temporal vive en
  memoria con **Zustand**. Los datos narrativos residen únicamente en los nodos
  PostgreSQL administrados por el backend.
- **Confirmación de persistencia.** La interfaz **solo** muestra «guardado confirmado»
  cuando la respuesta incluye `persistence.confirmed === true` (contrato, sección 8).
  Si no se confirma, se muestra «guardado pendiente».
- **Indicador de guardado visible** con cuatro estados: guardado confirmado, guardado
  pendiente, error de guardado y conexión interrumpida (`SaveStateIndicator`).
- **Aviso cuando la API no responde:** monitor de conexión (`useConnectionMonitor`) y
  banner de conexión interrumpida en el layout.
- **Todo el texto en español.**
- **Sin secretos en el cliente:** las contraseñas de nodos nunca se rellenan con el
  valor almacenado; el campo vacío indica «conservar la credencial actual».

## Stack

- Vite 5 + React 18 + TypeScript (modo estricto).
- `react-router-dom` v6.
- `@tanstack/react-query` v5.
- `zustand` (estado en memoria).
- Tailwind CSS 3.4 (`darkMode: "class"`).
- Vitest 2 + `@testing-library/react` (jsdom).
- Sin librerías de UI externas: los componentes son propios.

## Estructura

```text
src/
├── app/            # App, providers (QueryClient, Toasts, ConfirmDialog), router
├── components/      # Componentes reutilizables accesibles
├── features/
│   ├── stories/            # Listado, detalle y formulario de Historias
│   ├── storage-nodes/      # Listado, formulario y panel de detalle de nodos
│   ├── routing/            # Configuración del Storage Router y vista previa
│   └── settings/           # Ajustes clave/valor de la aplicación
├── hooks/          # useSaveState, useNotifications, useConfirm, useConnectionStatus
├── layouts/        # AppLayout (navegación lateral y cabecera)
├── services/       # apiClient y servicios por dominio (REST)
├── stores/         # Zustand: notificaciones, UI, conexión
├── types/          # Tipos del contrato REST
└── utils/          # cn, format, nodeStatus
```

## Scripts

| Comando | Descripción |
| --- | --- |
| `npm run dev` | Servidor de desarrollo (`http://127.0.0.1:5173`). |
| `npm run build` | Comprobación de tipos + compilación de producción. |
| `npm run preview` | Sirve la compilación de producción. |
| `npm run typecheck` | `tsc --noEmit`. |
| `npm run lint` | ESLint. |
| `npm run format` | Prettier sobre `src`. |
| `npm run test` | Vitest (`vitest run`). |

## Variables de entorno

Definidas en `src/vite-env.d.ts` y consumidas por `apiClient`:

| Variable | Valor por defecto | Uso |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000/api/v1` | Base de la API v1. |
| `VITE_API_TOKEN` | — | Token de propietario local (`Authorization: Bearer`). |
| `VITE_API_TIMEOUT_MS` | `15000` | Tiempo máximo por petición. |

## Accesibilidad

- Etiquetas asociadas a controles (`FormField` con `htmlFor` y `aria-describedby`).
- Foco visible global y navegación por teclado.
- Diálogos (`Modal`) con trampa de foco, cierre con `Esc` y restauración del foco.
- Notificaciones y estados de carga/guardado con `aria-live` y `role="status"`.
- Estados de error con `role="alert"` y ayuda específica por `code` del contrato
  (`ERROR_CODE_HINTS`).

## Fases posteriores

Las siguientes áreas **no** forman parte de la Fase 1 y se implementarán en fases
posteriores; no se han creado carpetas vacías para ellas:

- Chat / conversación asistida por IA.
- Fandoms.
- Editor de prompts.
- Manuscrito / editor de texto enriquecido.
- Memoria persistente del agente.
- Ajustes de IA (modelos, proveedores, claves).

## Documentación de referencia

- `docs/api/contratos-api.md` — contratos REST v1.
- `docs/decisions/registro-adr.md` — ADR (0009, 0014, 0010).
- `docs/development/entorno-desarrollo.md` — puesta en marcha.
- `instrucciones-proyecto.txt` — secciones 4.2 y 5.1.
