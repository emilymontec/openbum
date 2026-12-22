# OpenBum — Desktop

**Estado:** reservado. No contiene código en la Fase 1.

Este directorio queda reservado para el empaquetado futuro de OpenBum como aplicación
de escritorio. En la Fase 1 la interfaz se distribuye y ejecuta como aplicación web
(`apps/web`, servida por Vite).

## Intención

- Empaquetar el frontend de `apps/web` como aplicación de escritorio.
- Habilitar el acceso local al backend y a los nodos PostgreSQL sin depender del
  navegador.
- Mantener las mismas reglas del proyecto: sin almacenamiento narrativo en el
  navegador, confirmación de persistencia por `persistence.confirmed` y ausencia de
  funciones sociales o de publicación.

## Decisión de empaquetado

La tecnología concreta de empaquetado (por ejemplo, un contenedor que cargue la
aplicación web y gestione el ciclo de vida del backend) se decidirá en la fase
correspondiente mediante un ADR en `docs/decisions/registro-adr.md`, antes de añadir
dependencias.

No se añade ninguna dependencia ni configuración en esta fase.
