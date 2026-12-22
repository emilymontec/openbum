# Requisitos consolidados de OpenBum

**Documento:** `docs/specification/requisitos.md`
**Versión:** 1.0
**Estado:** Vigente
**Fase:** 0 — Preparación

---

## 1. Propósito

Consolidar en un único documento los requisitos verificables del proyecto, fijar el
alcance real (producto final, sin recortes de MVP) y establecer la trazabilidad entre
requisitos, fases del roadmap y criterios de aceptación.

## 2. Fuentes normativas y jerarquía

| Orden | Fuente | Rol |
| --- | --- | --- |
| 1 | `instrucciones-proyecto.txt` | Especificación funcional y técnica vigente |
| 2 | `roadmap.md` | Planificación y secuencia de trabajo |
| 3 | `docs/decisions/registro-adr.md` | Decisiones técnicas que concretan las dos anteriores |

**Conflicto detectado y resuelto.** El `roadmap.md` (v1.0, 26/11/2026) describe una
arquitectura «local-first» con **SQLite** como persistencia inicial. La especificación
(`instrucciones-proyecto.txt`) establece lo contrario y de forma explícita:

- PostgreSQL es el único motor de persistencia, desde la primera versión.
- La arquitectura Multi-DB (Control Database + Storage Nodes + Storage Router) es
  obligatoria desde el inicio y no una mejora futura.
- Prohibido usar SQLite, IndexedDB o almacenamiento local como fuente de verdad
  narrativa.
- Prohibido construir un MVP sobre persistencia provisional y migrarlo después.

Además, la dirección del proyecto indica que **el producto se construye como producto
final desde el inicio** (sin versión reducida previa). Por tanto:

> **Decisión (ADR-0001):** la especificación prevalece sobre el roadmap. Toda mención a
> SQLite, persistencia local narrativa y formulación de «MVP» en `roadmap.md` queda
> sustituida por PostgreSQL Multi-DB. El roadmap se mantiene como documento de
> secuencia, no de arquitectura.

## 3. Alcance

El producto final incluye **todas** las capacidades de las fases 0–13 del roadmap:
chat narrativo, historias aisladas, memoria híbrida, fandoms, personajes y
adaptaciones, cronología, mejorador de prompts, editor con versionado, archivos y
referencias, AI Gateway, multiagente, perfiles de escritura, administración Multi-DB,
backups cifrados, búsqueda, seguridad y despliegue.

No existe un subconjunto «MVP» descartable: la infraestructura Multi-DB y las reglas
de aislamiento, integridad y privacidad son fundacionales. Lo que sí existe es una
**secuencia de construcción** (fases) cuyo orden respeta las dependencias de la
sección 6.

### 3.1. Fuera de alcance (permanente)

- Publicación de historias, biblioteca pública, perfiles públicos.
- Funciones sociales: seguidores, comentarios, comunidades, mensajería social.
- Compartir o enviar historias entre usuarios desde la aplicación.
- Colaboración entre usuarios.
- Suscripciones obligatorias o funciones esenciales de pago.

## 4. Requisitos funcionales

Cada requisito se marca con estado: `hecho`, `en curso`, `planificado`.

### RF-01 — Arquitectura Multi-DB

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-01.1 | Control Database con metadatos de infraestructura | Contiene propietarios, nodos, asignaciones, versiones de esquema, operaciones pendientes y backups; **no** contiene manuscritos ni conversaciones | en curso |
| RF-01.2 | Registro de Storage Nodes | Alta con host, credenciales cifradas, proveedor y capacidad; estado gestionado | en curso |
| RF-01.3 | Verificación de nodo antes de activarlo | Conectividad, permisos y compatibilidad comprobados; esquema inicializable; estado `pending_setup` hasta superar las comprobaciones | en curso |
| RF-01.4 | Storage Router centralizado | Los módulos narrativos nunca conocen conexiones físicas ni eligen base de datos | en curso |
| RF-01.5 | Asignación de Historias a un nodo | Unidad de asignación = Historia; toda su información narrativa reside en el mismo nodo | en curso |
| RF-01.6 | Políticas de asignación configurables | Capacidad, carga, manual, prioridad y automática; nunca asignar a nodo que no supere salud | en curso |
| RF-01.7 | Capacidad y saturación | Detección de umbral configurable (80–85 % por defecto cuando haya métricas fiables); bloqueo de nuevas asignaciones; avisos | planificado |
| RF-01.8 | Migración de Historia entre nodos | Verificación de destino, copia, verificación de integridad, actualización de asignación, conservación temporal del origen | planificado |
| RF-01.9 | Conexiones y rendimiento | Pooling, límites por nodo, timeouts, reintentos con backoff exponencial, control de concurrencia, recuperación de conexiones | en curso |
| RF-01.10 | Integridad y consistencia | IDs estables, restricciones, versionado, marcas temporales, idempotencia, checksums, operaciones pendientes reintentables | en curso |
| RF-01.11 | Migraciones de esquema con Alembic | Versionadas, reproducibles, aplicadas sobre control DB y sobre cada nodo; registro de versión por nodo | en curso |
| RF-01.12 | Búsqueda entre nodos | Resolución de ubicación por registro de asignaciones; aislamiento entre propietarios; sin consultas indiscriminadas | planificado |
| RF-01.13 | Independencia tecnológica | PostgreSQL estándar; sin dependencia de funciones propietarias de un proveedor para operaciones fundamentales | hecho (diseño) |

### RF-02 — Historias

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-02.1 | CRUD de Historias con asignación automática de nodo | Crear, editar, archivar, restaurar, eliminar con confirmación de alcance | hecho (backend y UI) |
| RF-02.2 | Aislamiento estricto entre Historias | Ninguna consulta devuelve datos de otra Historia; verificado por pruebas | hecho (por diseño) |
| RF-02.3 | Detección híbrida de Historia | Automática con coincidencia clara; pregunta cuando hay ambigüedad; registrar motivo | hecho (heurístico; IA en Fase 3) |
| RF-02.4 | Configuración inicial sugerida | La IA propone AU/fandom/personajes; el usuario aprueba, edita o rechaza | hecho (heurístico; IA en Fase 3) |

### RF-03 — Conversaciones y mensajes

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-03.1 | Múltiples conversaciones por Historia | Orden cronológico; título editable; archivar, restaurar, eliminar | hecho (backend y UI) |
| RF-03.2 | Historial persistente íntegro | Recuperable tras reiniciar; los resúmenes no sustituyen al historial | hecho (backend y UI) |
| RF-03.3 | Estados de mensaje | pendiente, generando, completado, error, cancelado; streaming y cancelación | en curso (estados y cancelación por API; streaming real en Fase 3) |
| RF-03.4 | Confirmación real de guardado | La UI no muestra «guardado» sin confirmación de persistencia | hecho |

### RF-04 — Fandoms, personajes y relaciones

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-04.1 | Repositorio reutilizable de fandoms | Un fandom puede asociarse a varias Historias sin mezclar adaptaciones | planificado |
| RF-04.2 | Procedencia de cada dato | usuario / importado / fuente / sugerido / inferido / verificado; nunca presentar fanon o inferencia como canon | planificado |
| RF-04.3 | Fichas base y adaptaciones | Editar una adaptación no altera la ficha base ni otras adaptaciones | planificado |
| RF-04.4 | Relaciones asimétricas y evolutivas | Perspectivas independientes por personaje; cambios a lo largo del tiempo | planificado |

### RF-05 — Memoria narrativa

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-05.1 | Memoria independiente de los modelos | Cambiar de proveedor no altera la memoria | planificado |
| RF-05.2 | Dos alcances: Historia y conversación | Permisos de lectura por alcance; sin herencia automática de notas temporales entre conversaciones | planificado |
| RF-05.3 | Estados y procedencia de cada entrada | canon confirmado, estable, temporal, contextual, hipótesis, pendiente de aprobación, descartada + autor, fecha, aprobación, historial | planificado |
| RF-05.4 | Actualización híbrida con aprobación | Datos de bajo riesgo automáticos; cambios importantes requieren aprobación; sin sobrescritura silenciosa | planificado |

### RF-06 — Context Builder

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-06.1 | Selección de contexto pertinente | Recupera solo instrucciones, reglas, personajes, relaciones, eventos, memoria, resumen, mensajes recientes y archivos autorizados | planificado |
| RF-06.2 | Respeto de límites y aislamiento | No excede la ventana del modelo; nunca incluye datos de otra Historia | planificado |
| RF-06.3 | Trazabilidad de selección | Registra qué referencias se incluyeron para poder depurar | planificado |

### RF-07 — Editor narrativo y versiones

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-07.1 | Estructura Historia → libro/parte → capítulo → escena | Reordenable; sin estructura obligatoria | planificado |
| RF-07.2 | Editor enriquecido con autoguardado | TipTap; indicador de guardado; recuperación ante cierre inesperado | planificado |
| RF-07.3 | Versionado dual | Versión sucesiva y alternativa narrativa; comparar, restaurar, copia independiente | planificado |
| RF-07.4 | Exportación personal | TXT y Markdown inicialmente; conservar títulos y estructura; sin funciones de publicación | planificado |

### RF-08 — AI Gateway, modelos y multiagente

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-08.1 | Punto único de comunicación con modelos | Ningún módulo narrativo llama directamente a un SDK de proveedor | planificado |
| RF-08.2 | Interfaz común de proveedores | Normalización de solicitudes, respuestas y errores; streaming, cancelación, límites, reintentos | planificado |
| RF-08.3 | Registro de modelos y capacidades verificadas | No asumir capacidades no confirmadas por el proveedor | planificado |
| RF-08.4 | Adaptador local y al menos uno remoto compatible | Ollama/llama.cpp y API compatible con OpenAI | planificado |
| RF-08.5 | Consentimiento antes de enviar a un proveedor remoto | Identificar proveedor y modelo, informar del contenido, autorización explícita y revocable | planificado |
| RF-08.6 | Orquestación multiagente | Modos: un modelo, modelos asignados, colaboración automática; sin ciclos infinitos de revisión | planificado |
| RF-08.7 | Perfiles de escritura e IA | Globales, por Historia y por tarea; independientes de la memoria narrativa | planificado |

### RF-09 — Archivos, búsqueda y continuidad

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-09.1 | Adjuntar referencias a Historia, fandom y conversación | Hash para duplicados, metadatos, estado de procesamiento, alcance y permisos | planificado |
| RF-09.2 | Procesamiento fiable de formatos | TXT, Markdown, PDF, DOCX (+ RTF, EPUB si es fiable); validación de tipo real; límites de tamaño | planificado |
| RF-09.3 | Recuperación textual por fragmentos | Indexación, filtros por alcance, sin recuperar archivos de otra Historia | planificado |
| RF-09.4 | Cronología y continuidad | Eventos con confirmación, detección de contradicciones sin modificar hechos confirmados | planificado |

### RF-10 — Backups, seguridad y privacidad

| ID | Requisito | Criterio de aceptación | Estado |
| --- | --- | --- | --- |
| RF-10.1 | Backup cifrado antes de transmitir | Privado, verificable, restaurable, con retención configurable | planificado |
| RF-10.2 | Restauración en instalación limpia | Comprobada en pruebas | planificado |
| RF-10.3 | Credenciales y secretos cifrados | Nunca en texto plano; nunca registrados en logs | en curso |
| RF-10.4 | Logs sin contenido narrativo | Ni manuscritos ni prompts completos; redacción activa | en curso |
| RF-10.5 | Operaciones destructivas con confirmación | Explica qué se elimina y qué permanece en backups | planificado |

## 5. Requisitos no funcionales

| ID | Requisito | Verificación |
| --- | --- | --- |
| RNF-01 | Aislamiento entre Historias | Pruebas específicas obligatorias (roadmap 11.3) |
| RNF-02 | Integridad de manuscritos y memoria | Restricciones, checksums, versionado, restauración probada |
| RNF-03 | Disponibilidad degradada controlada | Si un nodo falla: no declarar escrituras exitosas, conservar operación, informar, reintentar, sin duplicados |
| RNF-04 | Rendimiento de arranque y búsqueda | Medible; sin bloquear la interfaz en operaciones largas |
| RNF-05 | Privacidad por defecto | Sin telemetría de contenido; conexiones remotas explícitas y desactivables |
| RNF-06 | Mantenibilidad | Monolito modular con límites de dominio; preparado para separación en servicios |
| RNF-07 | Documentación | Arquitectura, API, módulos, datos, seguridad y desarrollo documentados |
| RNF-08 | Accesibilidad | Navegación por teclado, foco visible, etiquetas, contraste |
| RNF-09 | Reproductibilidad | Entorno reproducible; migraciones desde base vacía |
| RNF-10 | Independencia de proveedor | Ningún componente fundamental depende de un proveedor concreto |

## 6. Dependencias entre módulos

```text
Multi-DB (Control DB + Nodos + Router)
   └── Historias (unidad de asignación y de aislamiento)
          ├── Conversaciones → Mensajes
          ├── Memoria (alcances Historia/Conversación)
          │      └── Context Builder ─┐
          ├── Fandoms → Personajes base → Adaptaciones → Relaciones
          ├── Manuscritos (libro/capítulo/escena) → Versiones
          ├── Cronología y continuidad
          └── Archivos y referencias
AI Gateway → Modelos/Proveedores → Chat
   └── Multiagente (requiere Memoria + Context Builder)
Backups y seguridad (transversal; previo a distribuir versiones con obras reales)
```

Reglas de orden (roadmap §15, ampliadas):

1. Modelo de datos y aislamiento de Historias **preceden** a la memoria.
2. Multi-DB operativo **precede** a cualquier módulo narrativo persistente.
3. AI Gateway **precede** a agentes y proveedores estables.
4. Memoria y Context Builder **preceden** a la colaboración multiagente.
5. Fichas base de fandom **preceden** a adaptaciones reutilizables.
6. Editor y versiones **preceden** a la integración avanzada chat–manuscrito.
7. Procesamiento de archivos **precede** a la recuperación documental.
8. Backups **deben** estar listos antes de distribuir una versión que almacene obras reales.
9. Pruebas de aislamiento y restauración **deben** pasar antes del lanzamiento estable.

## 7. Restricciones y prohibiciones

- Prohibido SQLite, IndexedDB o almacenamiento local del navegador como fuente de verdad
  narrativa.
- Prohibido asumir que una transacción SQL abarca varias instancias PostgreSQL.
- Prohibido que un módulo narrativo conozca la conexión física de un nodo.
- Prohibido convertir sugerencias, inferencias o propuestas en hechos confirmados
  automáticamente.
- Prohibido mezclar información entre Historias.
- Prohibido mezclar fandom base con adaptaciones de AU.
- Prohibido enviar documentos o contexto a proveedores externos sin autorización.
- Prohibido confirmar a la interfaz que un dato está guardado sin confirmación de
  persistencia en PostgreSQL.
- Prohibido exponer el servicio a la red por defecto sin control de acceso.
- Prohibido eliminar un nodo sin comprobar qué datos contiene y cómo se conservarán.

## 8. Trazabilidad requisito → fase

| Requisito | Fase roadmap |
| --- | --- |
| RF-01 Multi-DB | Fases 0, 1, 10 |
| RF-02 Historias | Fase 2 |
| RF-03 Conversaciones | Fase 2 |
| RF-08 AI Gateway | Fase 3 |
| RF-05 Memoria, RF-06 Context Builder | Fase 4 |
| RF-04 Fandoms | Fase 5 |
| RF-07 Editor | Fase 6 |
| Herramientas y mejorador de prompts | Fase 7 |
| RF-08.6 Multiagente, RF-08.7 Perfiles | Fase 8 |
| RF-09 Archivos | Fase 9 |
| RF-10 Backups y seguridad | Fase 10 |
| RNF (todas) | Fase 11 |
| Distribución | Fases 12, 13 |
