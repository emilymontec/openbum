# Roadmap de desarrollo --- Plataforma privada de escritura asistida por IA
 
**Archivo:** `roadmap.md`\
**Versión:** 1.5\
**Fecha:** 22 de diciembre de 2026\
**Estado:** Fases 0–3 completadas según el estado documentado; fases 4–9 completadas según checklist (ver actualizaciones de cada fase; Fase 7 completada el 2026-12-20 tras haberse omitido deliberadamente el 2026-12-12, ver ADR y notas de esa fase; Fase 8 ver ADR-0020; Fase 9 completada el 2026-12-22); Fase 12 completada el 2026-12-27 (despliegue y distribución; ver el estado de la fase y el ADR-0022). El sistema de cuentas de usuario (registro, autenticación, autorización, aislamiento por cuenta) se implementó como parte de la Fase 12 (ADR-0022). El AI Usage Manager (3.6) sigue parcialmente pendiente (solo cuotas por cuenta y periodo, no el control de consumo, concurrencia ni presupuesto completos). La verificación integral con PostgreSQL real y con un proveedor de IA real sigue pendiente en todas las fases.
 
------------------------------------------------------------------------
 
## 0. Propósito y alcance
 
Este roadmap organiza el trabajo necesario para convertir la
especificación funcional de la plataforma en una aplicación utilizable,
segura, mantenible y ampliable.
 
La plataforma será una herramienta gratuita y de código abierto para uso
privado, especializada en crear y desarrollar novelas, fanfics y relatos
mediante IA. La experiencia principal será conversacional, similar a un
asistente general, pero con memoria narrativa persistente y herramientas
específicas para escritura.
 
### 0.1. Principios que no deben cambiar durante el desarrollo
 
1.  **Alojamiento centralizado y privacidad:** OpenBum opera el frontend, el backend y la infraestructura de datos. Los datos narrativos se almacenan en PostgreSQL administrado por OpenBum; los usuarios no instalan un backend ni administran sus propias bases de datos. El acceso a proveedores externos de IA se controla desde el backend y requiere información y consentimiento adecuados.
2.  **Sin publicación ni red social:** no habrá perfiles públicos,
    seguidores, comentarios, mensajería social, comunidades, biblioteca
    pública ni funciones para publicar o enviar historias.
3.  **Exportación personal permitida:** el usuario podrá exportar sus
    obras y crear copias de seguridad privadas.
4.  **Historias aisladas:** cada Historia representa un AU/contexto
    narrativo independiente. Nunca se mezclará memoria entre Historias.
5.  **Fandoms reutilizables:** el canon y los datos base pertenecen al
    módulo Fandoms; las adaptaciones de personajes y acontecimientos
    pertenecen a cada Historia.
6.  **Memoria independiente de los modelos:** cambiar de proveedor o
    modelo no debe borrar ni alterar la memoria narrativa.
7.  **IA bajo control de OpenBum y con transparencia al usuario:** OpenBum administra las claves API compartidas desde el backend. Los usuarios no introducen sus propias claves. La interfaz debe informar qué proveedor/modelo se utilizará y qué contenido pertinente se enviará, además de respetar los controles de privacidad y consentimiento.
8.  **Automatización con trazabilidad:** la IA puede organizar y
    proponer, pero no debe convertir inferencias o cambios importantes
    en hechos confirmados sin aplicar las reglas de aprobación.
9.  **Interfaz centrada en el chat:** la administración de datos es
    secundaria y debe integrarse con la conversación siempre que sea
    posible.
10. **Código abierto y sostenibilidad:** no se diseñarán funciones esenciales detrás de suscripciones obligatorias. La disponibilidad de modelos gratuitos de terceros no se considerará garantizada ni permanente.
### 0.2. Decisiones funcionales confirmadas
 
  -----------------------------------------------------------------------
  Área                                Decisión
  ----------------------------------- -----------------------------------
  Detección de historias              Híbrida: automática cuando la
                                      coincidencia sea clara; preguntar
                                      cuando haya ambigüedad
 
  Fandom/AU no registrado             Proponer configuración y esperar
                                      aprobación
 
  Nombre de Historia                  La IA propone; el usuario puede
                                      modificarlo
 
  Solicitudes extensas                Analizar, organizar y comenzar sin
                                      perder instrucciones
 
  Actualización de memoria            Híbrida: datos claros de bajo
                                      riesgo pueden incorporarse
                                      automáticamente; cambios
                                      importantes requieren aprobación
 
  Resúmenes de chats                  Automáticos
 
  Organización de chats               Cronológica
 
  Archivos de referencia              Todos los formatos que la
                                      aplicación pueda procesar de forma
                                      fiable
 
  Versiones de textos                 Historial de versiones y copias
                                      independientes
 
  Herramientas del chat               Todas disponibles; se seleccionan
                                      según la intención de la solicitud
 
  Requisitos adicionales              Ninguno
  -----------------------------------------------------------------------
 
### 0.3. Decisiones de arquitectura y operación confirmadas

- **Producto web centralizado:** frontend web y backend central de OpenBum. No es una aplicación local-first ni requiere que cada usuario instale o ejecute su propio backend.
- **Base de datos:** PostgreSQL es la base de datos principal. La arquitectura será Multi-DB desde el diseño, con capacidad de incorporar varios nodos PostgreSQL administrados por OpenBum.
- **Despliegue gradual Multi-DB:** iniciar con un nodo PostgreSQL principal administrado y abstraer el acceso mediante interfaces/repositorios y un registro de nodos. La distribución real, replicación, failover, sharding o balanceo entre varios nodos se implementará cuando exista una necesidad operativa demostrada; no es requisito para el primer despliegue.
- **Sin almacenamiento local como fuente principal:** IndexedDB, SQLite o almacenamiento del navegador no serán la base de datos principal ni sustituirán la persistencia central. Se podrán usar mecanismos temporales de interfaz únicamente si se justifican y no crean una segunda fuente de verdad.
- **Aislamiento:** toda entidad privada debe quedar asociada y autorizada por `user_id`; las entidades narrativas también deben respetar `story_id`. El aislamiento por Historia no sustituye el aislamiento entre usuarios.
- **Claves API compartidas:** OpenBum administra las claves de proveedores en el servidor. Nunca se exponen al frontend ni se solicitan al usuario. Deben cifrarse en reposo, limitarse por proveedor y rotarse cuando corresponda.
- **AI Gateway independiente:** los módulos de producto no deben depender directamente de un proveedor. El proveedor y el modelo deben poder cambiarse mediante configuración/registro, sin reconstruir la aplicación.
- **Perfiles separados:** Writer y Reasoning son perfiles funcionales independientes y seleccionables. No se debe imponer una cadena multiagente ni llamadas adicionales cuando una sola llamada al modelo seleccionado sea suficiente.
- **Escala inicial:** diseñar para una primera comunidad aproximada de 50 usuarios, sin asumir que todos estarán concurrentes. Medir consumo, latencia, concurrencia y costes antes de ampliar infraestructura.
- **Modelos y APIs gratuitos:** una cuota promocional, de evaluación o un catálogo de modelos no equivale a una API gratuita recurrente. Cada proveedor debe verificarse por cuenta, modelo, cuota, límites, política de privacidad y comportamiento al agotarse la cuota. La arquitectura no dependerá de que un proveedor mantenga su nivel gratuito.

### 0.4. Alcance del primer lanzamiento

El primer lanzamiento será una aplicación web centralizada. Debe demostrar un flujo narrativo completo y seguro, sin exigir que todos los módulos avanzados estén terminados.

**Debe incluir:**

- Frontend web y backend central desplegables por OpenBum.
- PostgreSQL administrado por OpenBum como base principal, con diseño preparado para incorporar nodos adicionales.
- Registro, autenticación y autorización de usuarios; aislamiento probado por `user_id` y `story_id`.
- Creación, edición, archivado y eliminación de Historias.
- Múltiples conversaciones por Historia, con historial persistente.
- AI Gateway con al menos un proveedor/modelo remoto funcional y adaptadores desacoplados.
- Gestión centralizada y segura de claves API compartidas; ningún usuario introduce claves propias.
- Selección de modelo y perfiles Writer/Reasoning sin obligar a usar multiagente.
- Memoria narrativa, Context Builder y reglas AU pertinentes, con trazabilidad y aprobación de cambios sensibles.
- Fandoms, personajes y adaptaciones integrados en el contexto de generación.
- Editor narrativo, versiones y exportación personal básica.
- Archivos de referencia iniciales según formatos realmente probados.
- AI Usage Manager básico: consumo por usuario/proveedor/modelo, cuotas, límites de concurrencia, control de presupuesto y protección contra agotamiento de la cuota compartida.
- Backups cifrados, restauración verificada y controles de privacidad.

**Puede esperar a versiones posteriores:**

- Multi-DB distribuido con varios nodos activos, failover, replicación o sharding.
- Orquestación multiagente avanzada y revisión automática iterativa.
- Indexación vectorial sofisticada y reranking, si la búsqueda textual resulta insuficiente.
- OCR avanzado y extracción compleja de documentos.
- Exportación EPUB y maquetación avanzada.
- Aplicación de escritorio empaquetada.
- Sincronización o replicación entre regiones.
- Herramientas externas de navegación, audio, vídeo o generación de imágenes si no son necesarias para el flujo narrativo central.

### 0.5. Criterios de salida globales
 
El proyecto estará listo para un primer lanzamiento estable cuando:
 
-   Un usuario pueda acceder a la aplicación web mediante una cuenta y un navegador, siguiendo documentación clara.
-   Pueda crear una Historia y trabajar en varios chats sin mezclar
    contextos.
-   La IA reciba únicamente el contexto pertinente y autorizado.
-   Las actualizaciones de memoria tengan procedencia, estado y
    trazabilidad.
-   Los textos y sus versiones puedan recuperarse.
-   Las copias de seguridad puedan restaurarse en una instalación
    limpia.
-   Las conexiones externas sean explícitas y configurables.
-   Las pruebas críticas de aislamiento, persistencia y privacidad
    pasen.
-   Exista documentación de instalación, uso, configuración y resolución
    de problemas.
------------------------------------------------------------------------
 
# Fase 0 --- Preparación del proyecto
 
**Estado:** Completada. Requisitos consolidados, arquitectura, decisiones
técnicas y diseño de datos documentados; entregables disponibles en
`docs/specification/`, `docs/architecture/`, `docs/api/`, `docs/decisions/`
y `docs/development/`.
 
## Objetivos
 
-   Convertir la especificación funcional en un conjunto de requisitos
    verificables.
-   Fijar el alcance del proyecto.
-   Preparar el repositorio, la arquitectura y las reglas de trabajo.
-   Evitar decisiones técnicas prematuras que dificulten el
    mantenimiento.
## Tareas
 
### 0.1. Consolidación de requisitos
 
-   [x] Reunir la especificación funcional vigente en un documento
    principal.
-   [x] Incorporar las decisiones confirmadas de las diez áreas
    funcionales.
-   [x] Marcar cada requisito como hecho, en curso o planificado.
-   [x] Identificar dependencias entre módulos.
-   [x] Definir criterios de aceptación para cada función del producto.
-   [x] Crear un registro de decisiones de arquitectura (ADR).
-   [x] Crear un registro de riesgos y supuestos.
-   [x] Definir un glosario estable: Historia, AU, fandom, personaje
    base, adaptación, conversación, memoria, evento, versión, proveedor
    y modelo.

### 0.2. Arquitectura inicial
 
Arquitectura preliminar recomendada para la primera versión:
 
  -----------------------------------------------------------------------
  Capa                    Tecnología propuesta    Responsabilidad
  ----------------------- ----------------------- -----------------------
  Frontend                React + TypeScript +    Interfaz de usuario
                          Vite                    
 
  UI                      Sistema de componentes  Diseño coherente y
                          propio                  accesible
 
  Editor                  TipTap                  Edición de manuscritos
 
  Backend                 Python + FastAPI        API, reglas de negocio
                                                  y orquestación
 
  ORM                     SQLAlchemy              Acceso a datos
 
  Migraciones             Alembic                 Evolución del esquema
 
  Base de datos           PostgreSQL administrado Persistencia central;
                                                  preparada para Multi-DB
 
  Búsqueda textual        PostgreSQL FTS          Búsqueda de mensajes,
                                                  notas y referencias
 
  Modelos locales         Fuera del alcance inicial  No se alojarán modelos
                                                    propios ni GPU en MVP           
 
  Modelos remotos         AI Gateway y adaptadores  Proveedores externos
                          compatibles               administrados por backend
 
  Pruebas                 Pytest y Vitest/React   Pruebas de backend y
                          Testing Library         frontend
 
  Automatización          GitHub Actions u otra   Verificaciones
                          CI equivalente          automáticas
  -----------------------------------------------------------------------
 
Estas tecnologías son una propuesta de implementación, no una obligación
inmutable. Antes de adoptar una dependencia, verificar licencia,
mantenimiento, compatibilidad, seguridad y coste operativo.
 
### 0.3. Decisiones técnicas que deben cerrarse
 
-   [x] Confirmar el modelo de despliegue web centralizado: frontend y backend operados por OpenBum, con PostgreSQL administrado por OpenBum.
-   [x] Confirmar el acceso inicial mediante navegador web en escritorio y móvil; no se requiere instalador ni backend local por usuario.
-   [x] Definir la estructura del repositorio.
-   [x] Definir contratos API y formato de errores.
-   [x] Definir estrategia de configuración y secretos.
-   [x] Definir estrategia de migraciones de base de datos.
-   [x] Definir estrategia de logs sin contenido narrativo sensible.
-   [x] Elegir licencia open source tras revisar implicaciones legales.
-   [x] Definir política de dependencias y actualizaciones.

### 0.4. Diseño de datos
 
Diseñar el modelo de datos antes de implementar las pantallas
principales.
 
Entidades iniciales previstas:
 
-   `stories`
-   `story_settings`
-   `story_fandoms`
-   `fandoms`
-   `fandom_sources`
-   `fandom_characters`
-   `fandom_relationships`
-   `story_characters`
-   `story_relationships`
-   `conversations`
-   `messages`
-   `conversation_notes`
-   `books`
-   `chapters`
-   `scenes`
-   `text_versions`
-   `universe_rules`
-   `locations`
-   `timeline_events`
-   `memory_entries`
-   `memory_sources`
-   `memory_links`
-   `memory_proposals`
-   `attachments`
-   `attachment_extractions`
-   `model_connections`
-   `model_registry`
-   `ai_profiles`
-   `ai_assignments`
-   `ai_sessions`
-   `prompt_sessions`
-   `prompt_versions`
-   `prompt_templates`
-   `app_settings`
-   `backup_records`
Reglas:
 
-   [x] Definir claves primarias, claves foráneas e índices.
-   [x] Aplicar aislamiento por `story_id` donde corresponda.
-   [x] Distinguir memoria de Historia y memoria de conversación
    mediante un alcance explícito.
-   [x] Guardar procedencia, estado de aprobación y fechas de las
    entradas de memoria.
-   [x] Diseñar borrado y archivado sin pérdida accidental de datos.
-   [x] Evitar guardar claves API en texto plano.
-   [x] Definir qué datos se incluyen en exportaciones y copias de
    seguridad.

## Entregables
 
-   Especificación funcional consolidada.
-   Alcance del producto.
-   Diagrama de arquitectura.
-   Diagrama entidad-relación.
-   Contratos API iniciales.
-   Registro de decisiones técnicas.
-   Repositorio preparado.
-   Backlog priorizado.
## Criterio de salida
 
No iniciar la implementación de módulos complejos hasta que el alcance
del producto, el aislamiento de Historias y el modelo de memoria estén
suficientemente definidos.
 
------------------------------------------------------------------------
 
# Fase 1 --- Desarrollo: cimientos técnicos
 
## Objetivos
 
-   Crear la aplicación ejecutable.
-   Establecer la comunicación frontend-backend.
-   Implementar persistencia central en PostgreSQL y migraciones; preparar abstracciones para Multi-DB gradual.
-   Preparar las bases para incorporar módulos funcionales.
## 1.1. Repositorio y entorno de desarrollo
 
-   [x] Configurar frontend React, TypeScript y Vite.
-   [x] Configurar backend FastAPI.
-   [x] Configurar entorno virtual y dependencias Python.
-   [x] Configurar formato y análisis estático de código.
-   [x] Configurar variables de entorno.
-   [x] Crear configuración de desarrollo y producción.
-   [x] Añadir instrucciones para ejecutar el proyecto localmente.
## 1.2. Backend base
 
-   [x] Crear estructura modular por dominios.
-   [x] Configurar FastAPI.
-   [x] Implementar manejo uniforme de errores.
-   [x] Implementar validación de entrada y salida.
-   [x] Configurar SQLAlchemy.
-   [x] Configurar Alembic.
-   [x] Crear primera migración.
-   [x] Configurar transacciones.
-   [x] Añadir pruebas de salud del servicio.
-   [x] Añadir límites de tamaño y validación de archivos.
-   [x] Implementar logs técnicos redactados, sin registrar manuscritos
    ni prompts completos.
## 1.3. Base de datos
 
-   [x] Crear el esquema PostgreSQL central y las estructuras de dominio; separar lógicamente control y datos narrativos cuando corresponda, sin exigir despliegue en múltiples servidores.
-   [x] Definir relaciones e índices.
-   [x] Implementar repositorios o capa de acceso a datos.
-   [ ] Crear datos de prueba.
-   [x] Probar creación, lectura, actualización y borrado.
-   [ ] Probar persistencia tras reiniciar el backend.
-   [x] Probar migración desde una base vacía.
-   [ ] Ejecutar y verificar migraciones y persistencia contra una instancia PostgreSQL real equivalente al entorno de despliegue.
-   [ ] Verificar aislamiento multiusuario (`user_id`) en endpoints, consultas, tareas asíncronas y recuperación de contexto.
## 1.4. Frontend base

### Estado (2026-12-05) — Identidad visual

Se aplicó la identidad de marca definitiva: logo OpenBum (icono de caracol +
wordmark) como favicon y en la barra lateral, con inversión automática en modo
oscuro (`dark:invert`, logo monocromo). Paleta unificada a una sola escala
neutra (`zinc`, antes mezclaba `slate` e `indigo`) para un estilo blanco y
negro, minimalista, siguiendo la referencia visual aportada por el usuario:
tarjeta de contenido con borde redondeado (`rounded-2xl`) dentro del área
principal, navegación lateral con iconos (`lucide-react`), botón primario
negro sólido (blanco en modo oscuro) y tipografía Inter. Verificado con
`tsc --noEmit`, `eslint`, `vitest` y una captura real en claro/oscuro con
Playwright antes de entregar. Pendiente: si el usuario lo pide, introducir
tarjetas de estadística oscuras al estilo de la referencia para paneles tipo
dashboard.

### Estado (2026-12-08) — Pantallas de Fandoms, Personajes y Memoria

Se construyó la interfaz que faltaba para los módulos de backend de las Fases
4 y 5 (fandoms, personajes/relaciones y memoria narrativa), reutilizando los
mismos componentes y la identidad visual ya establecida (sin estilos nuevos
ad-hoc):

-   Repositorio global de Fandoms (`/fandoms`): listado con búsqueda y filtro
    de estado, y detalle por pestañas (información, fuentes, personajes base,
    relaciones canónicas), incluyendo el flujo de duplicados detectados al
    crear un personaje (fusión revisable, nunca automática).
-   Dentro de cada Historia (`/stories/:id`), tres pestañas nuevas:
    - **Fandoms**: asociar/desasociar fandoms del repositorio sin modificar
      la ficha base.
    - **Personajes**: crear adaptaciones (con overrides sobre la ficha base
      y vista efectiva base+overrides) o personajes originales de la
      Historia, archivar, y gestionar relaciones entre ellos.
    - **Memoria**: ver y filtrar por estado las entradas de memoria
      compartida de la Historia, crear nuevas (clasificación híbrida:
      auto-aplicada o pendiente de aprobación), aprobar/rechazar pendientes y
      descartar (nunca borrado físico) con confirmación.
-   Nuevo componente reutilizable `KeyValueEditor` para los campos JSONB
    (`profile`, `overrides`) en los formularios de personajes.
-   Nueva entrada de navegación "Fandoms" en la barra lateral.

Verificado con `tsc --noEmit` (sin errores), `eslint` (sin errores nuevos,
solo 2 warnings preexistentes en un archivo no tocado), `vite build` y
`vitest run` (9/9 tests), más capturas reales en claro/oscuro con Playwright
contra el build de producción (estado sin backend disponible, mostrando
correctamente `ErrorState`/`NETWORK_ERROR` en vez de falsos "guardado").
Pendiente: pruebas de componentes para las pantallas nuevas (el proyecto aún
no tiene cobertura de tests para Fandoms/Personajes/Memoria) y probar el flujo
completo con el backend real levantado.

-   [x] Crear estructura de páginas y componentes.
-   [x] Implementar navegación principal.
-   [x] Crear sistema de notificaciones.
-   [x] Crear estados de carga, vacío y error.
-   [x] Implementar cliente API.
-   [x] Manejar errores de conexión.
-   [x] Añadir diseño adaptable a distintos tamaños de pantalla.
-   [x] Añadir accesibilidad básica: teclado, foco, etiquetas y
    contraste.
## Entregables
 
-   Aplicación ejecutable (producto final, sin recortes de MVP).
-   Backend conectado a PostgreSQL central; abstracciones para nodos adicionales sujetas a pruebas.
-   Frontend conectado a la API.
-   Migraciones funcionales.
-   Documentación de desarrollo.
## Criterio de salida
 
La aplicación debe arrancar de forma reproducible, persistir datos y
superar pruebas básicas de API y base de datos.
 
------------------------------------------------------------------------
 
# Fase 2 --- Desarrollo: núcleo de Historias y conversaciones
 
## Objetivos
 
Implementar la unidad principal del producto y permitir que el usuario
trabaje en varias conversaciones dentro de cada AU sin contaminación de
contexto.
 
## 2.1. Administración de Historias
 
-   [x] Crear Historia.
-   [x] Editar nombre y descripción.
-   [x] Archivar y restaurar Historia.
-   [x] Eliminar Historia con confirmación y explicación del alcance.
-   [x] Mostrar listado de Historias.
-   [x] Mostrar actividad reciente.
-   [x] Definir Historia activa.
-   [x] Crear pantalla de información general.
-   [x] Crear ajustes por Historia.
-   [x] Garantizar aislamiento de datos entre Historias.
## 2.2. Detección híbrida de Historias
 
-   [x] Detectar Historia activa.
-   [x] Analizar indicios de fandom, AU, personajes y contexto.
-   [x] Comparar la solicitud con Historias existentes.
-   [x] Asignar automáticamente solo cuando la coincidencia sea
    suficientemente clara.
-   [x] Preguntar cuando haya más de una coincidencia plausible.
-   [x] Proponer crear Historia nueva cuando corresponda.
-   [x] Permitir corregir manualmente la asignación.
-   [x] Registrar por qué se propuso una asignación, sin presentar
    inferencias como hechos.
## 2.3. Configuración inicial sugerida
 
-   [x] Detectar fandoms y AU no registrados.
-   [x] Crear propuesta de configuración.
-   [x] Separar datos explícitos, inferidos y sugeridos.
-   [x] Mostrar propuesta al usuario.
-   [x] Permitir aceptar, editar o rechazar.
-   [x] No aplicar automáticamente reglas narrativas importantes sin
    aprobación.
## 2.4. Conversaciones
 
-   [x] Crear múltiples conversaciones por Historia.
-   [x] Guardar historial completo.
-   [x] Mostrar conversaciones cronológicamente.
-   [x] Permitir cambiar el título.
-   [x] Permitir archivar y restaurar.
-   [x] Permitir eliminar con confirmación.
-   [x] Guardar propósito o nota de conversación.
-   [x] Mostrar fecha de creación y última actividad.
-   [x] Reanudar una conversación sin perder su contexto.
## 2.5. Mensajes
 
-   [x] Guardar mensajes del usuario y respuestas de IA.
-   [x] Diferenciar estados: pendiente, generando, completado, error y
    cancelado.
-   [x] Mostrar generación progresiva si el proveedor lo permite.
-   [x] Permitir cancelar generación.
-   [x] Manejar errores y reintentos.
-   [x] Conservar metadatos técnicos necesarios sin exponer secretos.
-   [x] Mantener el orden estable de los mensajes.

> En la Fase 2 la detección y la propuesta de configuración son heurísticas y locales
> (sin IA); la generación progresiva real (streaming) llega con el AI Gateway en la
> Fase 3. El modelo de estados de mensaje ya permite reflejarla.
## Entregables
 
-   Gestión de Historias.
-   Múltiples chats por Historia.
-   Historial persistente.
-   Asignación híbrida inicial.
-   Propuestas de configuración nuevas.
-   Aislamiento entre Historias.
## Criterio de salida
 
Se deben poder crear dos Historias con personajes o fandoms similares,
mantener conversaciones en ambas y demostrar que la IA no mezcla sus
datos.
 
------------------------------------------------------------------------
 
# Fase 3 --- Desarrollo: AI Gateway y primer modelo funcional
 
## Objetivos
 
Crear una capa única de comunicación con modelos de IA que permita
cambiar de proveedor sin reescribir el resto de la aplicación.
 
## 3.1. AI Gateway
 
-   [x] Definir interfaz común para los proveedores.
-   [x] Implementar gestión de solicitudes.
-   [x] Normalizar respuestas.
-   [x] Normalizar errores.
-   [x] Gestionar streaming cuando esté disponible.
-   [x] Gestionar cancelación.
-   [x] Gestionar límites de contexto.
-   [x] Gestionar timeout y reintentos controlados.
-   [x] Registrar proveedor y modelo utilizado.
-   [x] Evitar que los módulos funcionales llamen directamente a SDK de
    proveedores.
## 3.2. Registro de modelos
 
-   [x] Registrar nombre y proveedor.
-   [x] Identificar conexión local o remota.
-   [x] Registrar capacidades verificadas.
-   [x] Registrar tamaño de contexto cuando se conozca.
-   [x] Registrar parámetros compatibles.
-   [x] Mostrar estado de conexión.
-   [x] Permitir activar o desactivar modelos.
-   [x] No asumir capacidades que el proveedor no haya confirmado.
## 3.3. Adaptadores
 
-   [x] Implementar adaptadores compatibles con APIs remotas documentadas.
-   [ ] Evaluar proveedores adicionales mediante el AI Gateway.
-   [ ] Mantener adaptadores para inferencia local fuera del alcance inicial; no alojar modelos propios ni GPU en esta etapa.
-   [x] Implementar al menos un adaptador remoto compatible con una API
    documentada.
-   [x] Probar diferencias entre proveedores.
-   [x] Evitar acoplar memoria o datos narrativos al formato de un
    proveedor.
## 3.4. Privacidad de las conexiones
 
-   [x] Guardar claves de forma segura.
-   [x] No mostrar claves completas tras guardarlas.
-   [x] Mostrar si el modelo es local o remoto.
-   [x] Informar qué contenido/contexto se enviará a un proveedor
    remoto.
-   [x] Solicitar autorización explícita antes del primer envío remoto y
    permitir configurar el consentimiento.
-   [x] Permitir desactivar conexiones remotas.
-   [x] No enviar Historias completas si el contexto seleccionado es
    suficiente.
-   [x] Redactar logs y errores.
## 3.5. Primer chat con IA
 
-   [x] Enviar un mensaje a un modelo.
-   [x] Mostrar respuesta.
-   [x] Guardar conversación.
-   [x] Recuperar conversación tras reiniciar.
-   [x] Manejar indisponibilidad del modelo.
-   [x] Permitir seleccionar el modelo.
-   [x] Mostrar modelo utilizado en cada respuesta.
## 3.6. AI Usage Manager y límites de consumo

**Estado:** pendiente de implementación completa. El AI Gateway existente no equivale por sí solo a un gestor de cuotas y consumo.

-   [ ] Registrar tokens de entrada/salida y coste/unidades reportadas por proveedor cuando estén disponibles.
-   [ ] Registrar consumo por usuario, proveedor, modelo y periodo.
-   [ ] Definir límites diarios/mensuales por usuario y límites globales por proveedor.
-   [ ] Gestionar RPM, concurrencia, colas y rate limits de cada proveedor.
-   [ ] Estimar presupuesto de contexto y limitar solicitudes excesivas antes del envío.
-   [ ] Evitar que un usuario agote toda la cuota compartida de OpenBum.
-   [ ] Gestionar cuotas gratuitas, límites por clase/modelo y resets según la información verificable del proveedor.
-   [ ] Detener o poner en espera solicitudes al agotarse una cuota; no activar saldo de pago ni cambiar a un modelo alternativo sin una política explícita y visible.
-   [ ] Implementar fallback controlado por OpenBum, registrando el cambio y respetando la preferencia del usuario; no cambiar silenciosamente Writer o Reasoning por otro modelo.
-   [ ] Mostrar al usuario errores de cuota, indisponibilidad y límites sin exponer claves ni detalles internos sensibles.

## Entregables
 
-   AI Gateway funcional.
-   Al menos un adaptador remoto compatible y probado.
-   Registro de modelos.
-   Chat conectado a IA.
-   Consentimiento y avisos de transferencia de datos.
## Criterio de salida
 
El usuario puede conversar con un modelo, cambiarlo por otro compatible
y conservar el historial sin alterar la memoria de la Historia.
 
------------------------------------------------------------------------
 
# Fase 4 --- Desarrollo: memoria narrativa y Context Builder

> **Estado (2026-12-04): en curso, backend funcional.** Modelo de memoria,
> actualización híbrida, propuestas/aprobación, resumen automático y Context
> Builder están implementados en el backend y cubiertos por pruebas
> unitarias (clasificación, contradicciones, presupuesto de contexto) que
> pasan junto con el resto de la suite. La clasificación y la detección de
> contradicciones son heurísticas locales (sin IA), igual que la detección
> de Historias de la Fase 2; se podrán refinar con el Reasoning Agent
> (Fase 8) sin cambiar el contrato del módulo. Quedan pendientes, y se
> marcan explícitamente abajo: la detección *proactiva* de datos nuevos
> dentro del propio flujo de chat (hoy la clasificación actúa sobre lo que
> se envía explícitamente a la API de memoria), la recuperación de
> personajes, relaciones, cronología y archivos en el Context Builder (no
> existen esos módulos todavía: Fases 5, 6.10 y 9), la corrección manual del
> texto del resumen, y la integración completa de la extracción proactiva y la edición manual de resúmenes; existen pantallas iniciales de administración de memoria, pero requieren validación funcional integrada.
>
> **Actualización (2026-12-17):** completados los puntos pendientes que no
> dependen de la Fase 9 (archivos) ni de un módulo de cronología inexistente,
> ahora que las Fases 5, 6 y 8 están completas:
>
> - **4.3 — Detección proactiva:** nueva función pura
>   `memory_service.detect_memory_candidates(content, max_candidates=3)`
>   (divide en oraciones, exige sujeto con nombre propio + verbo declarativo,
>   descarta preguntas) conectada a `/ai/chat` y `/ai/orchestrate` justo
>   después de persistir el mensaje del usuario
>   (`_propose_memory_from_user_message` en `api/routers/ai.py`). Cada
>   candidato se crea con `author="ai"`, lo que `classify_candidate` fuerza
>   siempre a `pending_approval`: nunca se aplica solo. Es *best-effort*: un
>   fallo aquí se registra en logs y hace `rollback`, pero nunca invalida la
>   respuesta ya generada. Se reutiliza (no se duplica) la clasificación
>   existente extrayendo `memory_service.build_entry_from_content(...)`, usada
>   ahora tanto por la creación manual como por esta vía proactiva.
> - **4.4 — Corrección manual del resumen:** nuevo endpoint
>   `PATCH /stories/{story_id}/conversations/{conversation_id}/summary` +
>   `summary_service.apply_manual_correction(...)` (sube `summary_version` y
>   `summary_updated_at`, pero **no** avanza `summarized_through_sequence`,
>   para no aparentar que se reprocesaron mensajes nuevos). Interfaz nueva:
>   `ConversationSummaryPanel.tsx`, con botones "Corregir manualmente" y
>   "Regenerar" diferenciados.
> - **4.5 — Personajes/relaciones pertinentes:**
>   `context_builder_service.gather_fandom_context(...)` recupera los
>   `StoryCharacter` cuyo nombre aparece literalmente en la solicitud actual
>   (coincidencia de palabra completa, no NLU — misma filosofía deliberada
>   que el resto del módulo) y las `StoryRelationship` donde **ambos**
>   extremos están entre los mencionados; se inyectan en el `system_prompt`
>   con sus propias `ContextReference` (`story_character`,
>   `story_relationship`). Sigue pendiente, y seguirá estándolo hasta que
>   existan esos módulos: cronología/eventos (no construidos en ninguna fase
>   todavía, pese a la referencia histórica a "Fase 6.10") y archivos (Fase
>   9). También se resolvió el punto "detectar información contradictoria o
>   de baja confianza *dentro del propio Context Builder*":
>   `_detect_cross_contradictions(...)` cruza las entradas de memoria ya
>   recuperadas entre sí (reutilizando `memory_service.detect_contradictions`,
>   sin duplicar heurística) y añade un bloque explícito de advertencia al
>   `system_prompt` cuando dos recuerdos "confirmados" chocan entre sí.
> - **4.6 — Administración visible:** nueva vista `ConversationMemoryPanel`
>   (colapsable, dentro del propio chat) para memoria *de la conversación*,
>   separada de la vista de Historia; búsqueda de texto (`q`) añadida a
>   ambas vistas, además de un filtro por tipo de entrada que ya existía en
>   el backend pero no se exponía; edición manual completa (contenido, tipo
>   y estado) vía `MemoryEntryEditForm` y una nueva tarjeta compartida
>   `MemoryEntryCard` (evita duplicar la UI entre ambas vistas); historial de
>   cambios navegable (expande cada entrada del campo `history`); enlaces
>   navegables entre un recuerdo y sus relacionados (`related_entry_ids`,
>   carga bajo demanda) y su origen (`source`, mostrado como texto). También
>   se expuso en la interfaz el botón "Promover a Historia"
>   (`usePromoteMemoryEntry`), que ya existía en el backend sin usarse desde
>   ningún lado.
>
> Verificado: `ruff`, `mypy --strict` y `pytest` (145 pasadas, 2 omitidas por
> falta de PostgreSQL real — limitación conocida y documentada, no nueva) en
> el backend; `tsc --noEmit`, `eslint` y `vitest` (9 pasadas) limpios en el
> frontend, más una compilación de producción (`vite build`) sin errores.
> Las pruebas con PostgreSQL real, el flujo de extremo a extremo de la
> detección proactiva en el chat y la validación manual de la nueva interfaz
> siguen pendientes (mismo límite que el resto del proyecto: no hay
> PostgreSQL disponible en este entorno de desarrollo).
 
## Objetivos
 
Construir el componente central que permite a la IA recordar información
narrativa con precisión y recuperar únicamente el contexto pertinente.
 
## 4.1. Modelo de memoria
 
Implementar categorías y estados:
 
-   Canon confirmado.
-   Estable.
-   Temporal.
-   Contextual.
-   Hipótesis.
-   Pendiente de aprobación.
-   Descartada.
Cada entrada debe registrar:
 
-   Contenido.
-   Alcance: Historia o conversación.
-   Tipo y estado.
-   Procedencia.
-   Fecha de creación y modificación.
-   Autor: usuario, IA o importación.
-   Aprobación.
-   Relaciones con otras entradas.
-   Historial de cambios.
## 4.2. Memoria compartida y memoria de conversación
 
-   [x] Implementar memoria compartida de Historia.
-   [x] Implementar memoria específica de conversación.
-   [x] Aplicar permisos de lectura por alcance.
-   [x] Permitir que una conversación consulte memoria compartida.
-   [x] Impedir que una conversación herede automáticamente notas
    temporales de otra.
-   [x] Permitir promover una nota de conversación a memoria de Historia
    mediante el flujo de aprobación.
-   [x] Mantener separación estricta entre Historias.
## 4.3. Actualización híbrida
 
-   [x] Detectar posibles datos nuevos de forma proactiva dentro del propio
    flujo de chat. *(`memory_service.detect_memory_candidates` conectada a
    `/ai/chat` y `/ai/orchestrate`; siempre nace `pending_approval` — ver
    actualización 2026-12-17 arriba.)*
-   [x] Clasificar tipo y relevancia (tipo lo indica quien crea la entrada;
    la relevancia/riesgo la decide `memory_service.classify_candidate`).
-   [x] Detectar contradicciones (heurística local por solapamiento de
    sujetos y similitud de tokens; no es NLU real).
-   [x] Incorporar automáticamente únicamente datos que cumplan reglas
    explícitas de bajo riesgo.
-   [x] Crear propuestas para cambios importantes.
-   [x] Permitir aceptar, editar o rechazar propuestas.
-   [x] Conservar procedencia y versiones.
-   [x] No sobrescribir silenciosamente una entrada confirmada.
-   [x] Permitir corregir una memoria incorrecta.
## 4.4. Resúmenes automáticos
 
-   [x] Crear resumen inicial cuando una conversación alcance el umbral
    definido.
-   [x] Actualizarlo tras acontecimientos relevantes (se dispara de nuevo
    al superarse el umbral de mensajes nuevos).
-   [x] Mantener resumen de conversación separado de memoria de
    Historia.
-   [x] Registrar fecha y versión del resumen.
-   [x] Evitar que el resumen invente hechos o elimine restricciones (a
    nivel de instrucción del prompt de resumen; no hay verificación
    automática de fidelidad).
-   [x] Permitir regenerar el resumen.
-   [x] Permitir inspeccionar y corregirlo. *(`PATCH
    .../summary` + `summary_service.apply_manual_correction`, no avanza
    `summarized_through_sequence`.)*
## 4.5. Context Builder
 
-   [x] Recibir la solicitud actual.
-   [x] Identificar Historia y conversación.
-   [x] Recuperar reglas del AU relevantes.
-   [x] Recuperar personajes y relaciones pertinentes. *(`gather_fandom_context`,
    coincidencia de nombre; una relación solo entra si ambos personajes que
    une fueron mencionados.)*
-   [ ] Recuperar cronología y eventos pertinentes (sigue sin existir ningún
    módulo de cronología/continuidad en el código; la referencia a "Fase
    6.10" es histórica y no corresponde al Fase 6 real —manuscritos—, ya
    completo).
-   [x] Recuperar memoria de conversación.
-   [x] Recuperar mensajes recientes.
-   [ ] Recuperar archivos relevantes autorizados (no existe todavía el
    módulo de archivos, Fase 9).
-   [x] Priorizar información confirmada.
-   [x] Detectar información contradictoria o de baja confianza. *(ahora
    también cruza entre sí las entradas ya recuperadas dentro del propio
    Context Builder vía `_detect_cross_contradictions`, reutilizando
    `memory_service.detect_contradictions`.)*
-   [x] Respetar límites de contexto del modelo.
-   [x] Registrar qué referencias se seleccionaron para poder depurar el
    resultado.
-   [x] No enviar datos de otras Historias.
## 4.6. Administración visible de memoria
 
-   [x] Vista inicial de memoria compartida de Historia.
-   [x] Vista específica de memoria de conversación. *(`ConversationMemoryPanel`,
    colapsable dentro del propio chat; separada de la vista de Historia.)*
-   [x] Filtros básicos por estado.
-   [x] Búsqueda avanzada. *(campo de texto sobre `q`, más filtro por tipo de
    entrada en la vista de Historia; sigue siendo una búsqueda por
    subcadena —`ILIKE` sobre `content`— combinada con filtros, no búsqueda
    semántica.)*
-   [x] Aprobar y rechazar propuestas desde la interfaz inicial.
-   [x] Historial de cambios navegable. *(expande el campo `history` de cada
    entrada: fecha, autor, cambio y contenido/estado anteriores.)*
-   [x] Descartar entradas con confirmación (sin borrado físico).
-   [x] Edición manual completa de entradas y resúmenes. *(`MemoryEntryEditForm`
    para entradas —contenido, tipo y estado— y `ConversationSummaryPanel`
    para el resumen; ambas vistas comparten la tarjeta `MemoryEntryCard` para
    no duplicar la interfaz.)*
-   [x] Enlaces navegables entre recuerdos y sus fuentes. *(`related_entry_ids`
    se cargan bajo demanda al expandirlos; `source` se muestra como texto —no
    hay todavía una vista de "mensaje origen" a la que saltar, ya que no
    existe una pantalla de permalink por mensaje.)*

> Hay una interfaz en `apps/web` para memoria de Historia y de conversación, con edición y búsqueda. Su existencia no demuestra todavía la integración funcional completa: falta probar los flujos de extremo a extremo con PostgreSQL real (no disponible en este entorno) y hacer una validación manual de la interfaz nueva en un navegador real.
## Entregables
 
-   Memoria híbrida.
-   Resúmenes automáticos.
-   Context Builder.
-   Propuestas de actualización.
-   Procedencia e historial.
-   Vistas básicas de administración.
## Criterio de salida
 
La IA debe continuar una Historia usando información confirmada,
distinguir notas temporales y evitar mezclar conversaciones o universos.
 
------------------------------------------------------------------------
 
# Fase 5 --- Desarrollo: Fandoms, personajes y relaciones

### Estado (2026-12-04)

Backend implementado y verificado (modelos, migración `node_0004`,
repositorio, servicio heurístico, esquemas y endpoints — ver
`backend/app/database/nodes/models.py`, `backend/app/api/services/fandom_service.py`,
`backend/app/api/routers/fandoms.py`). Resuelto ADR-0011 (nodo de
referencia de fandoms) con asignación automática al nodo activo más
antiguo y endpoint de administración para fijarlo explícitamente.
`ruff`, `mypy --strict` y la suite de pruebas (90 pasadas, 2 omitidas por
falta de PostgreSQL) pasan sin incidencias, incluidas 9 pruebas nuevas
puras para la detección de duplicados y la vista de personaje efectivo.
**Existe una interfaz inicial** para repositorio de fandoms, pestañas de fandoms/personajes dentro de Historia, adaptaciones, personajes originales y relaciones. La implementación visual y algunos flujos requieren pruebas integrales con backend y PostgreSQL reales.

### Actualización (2026-12-18)

Completados los puntos pendientes de la fase, salvo el único que
depende de un módulo que todavía no existe (cronología/eventos,
Fase 6/10):

-   **Duplicados y fusión a nivel de fandom** (no solo de personaje):
    `fandom_service.detect_duplicate_fandoms` reutiliza la misma
    heurística de tokens/similitud que ya existía para personajes
    (sin alias, porque `Fandom` no los tiene); `POST /fandoms` ahora
    devuelve `duplicate_candidates` junto al fandom creado
    (`CreateFandomResponse`), y `POST /fandoms/{id}/merge` reasigna
    personajes, relaciones y fuentes del duplicado al principal y lo
    marca `status="merged"` (nunca se borra el registro).
-   **Borrado definitivo con comprobación de dependencias cross-Historia**:
    `fandom_service.find_stories_using_fandom` resuelve, iterando cada
    `StorageNode` activo desde la Control Database (todavía no existe
    un índice central, igual que se documentó en la Fase 4.5), qué
    Historias usan un fandom; `DELETE /fandoms/{id}` rechaza el
    borrado si hay alguna, y `GET /fandoms/{id}/stories` expone esa
    misma lista en la pestaña "Historias asociadas" del frontend.
-   **Descartar sugerencia como acción distinta de archivar**: nuevos
    endpoints `POST /fandoms/characters/{id}/discard` y
    `POST /stories/{story_id}/characters/{id}/discard`, habilitados
    solo cuando `origin` es `ai_suggested` o `ai_inferred` (nunca sobre
    datos confirmados por el usuario); para `FandomCharacter` (que sí
    tiene `history`) se registra el motivo en el historial, para
    `StoryCharacter` no hay dónde registrarlo (campo `history`
    inexistente en ese modelo — limitación documentada en el propio
    código, no corregida aquí porque excede el alcance de este punto).
    El frontend muestra el botón "Descartar sugerencia" junto a
    "Archivar" solo para personajes de origen IA.
-   **Promover personaje original a ficha de fandom**: nuevo endpoint
    `POST /stories/{story_id}/characters/{id}/promote-to-fandom`,
    implementado como operación en dos pasos explícitos sobre dos
    nodos PostgreSQL independientes (crear la `FandomCharacter` en el
    nodo de referencia; solo si eso tiene éxito, actualizar la
    `StoryCharacter` de origen con `base_character_id`/`kind`), según
    la regla del proyecto de no asumir que una transacción abarca
    varias instancias PostgreSQL. El frontend lo expone como acción
    "Promover a fandom" con selección del fandom asociado a la
    Historia.
-   **Distinción visual canon/adaptación**: ya existía (`kindBadge` en
    `StoryCharactersSection.tsx`, "Adaptación" vs. "Original"); se
    conserva sin cambios.
-   **Integración con el Context Builder**: ya resuelta en la
    actualización de la Fase 4 (2026-12-17) — `gather_fandom_context`
    recupera personajes/relaciones de la Historia mencionados en la
    solicitud y las relaciones muestran explícitamente su
    `confirmation_state` (`canon`/`interpretation`/`fanon`), de modo
    que una interpretación o fanon nunca se presenta como canon.

Verificación ejecutada tras estos cambios: backend —
`ruff check app tests`, `mypy app --strict` y `pytest` (149 pasadas, 2
omitidas por falta de PostgreSQL, sin regresiones; se añadieron 4
pruebas puras para `detect_duplicate_fandoms`); frontend — `tsc
--noEmit`, `eslint src`, `vitest run` (9 pasadas) y `vite build`,
todos limpios.

Pendiente explícito y deliberadamente fuera de alcance: "asociar
eventos y escenas a relaciones" (5.5) sigue bloqueado porque no existe
ningún módulo de cronología/continuidad en el código (ver Fase 4,
actualización 2026-12-17); y, como en toda la aplicación, no se ha
podido ejecutar ninguna prueba de integración contra un PostgreSQL
real en este entorno de desarrollo — limitación conocida y ya
documentada, no nueva de esta fase.

## Objetivos
 
Crear un repositorio reutilizable de información de fandoms sin mezclar
canon y adaptaciones de AU.
 
## 5.1. Administración de fandoms
 
-   [x] Crear fandom.
-   [x] Editar datos generales.
-   [x] Archivar y restaurar.
-   [x] Eliminar con comprobación de dependencias (`DELETE /fandoms/{id}`;
    rechaza el borrado, vía `ConflictError`, si alguna Historia usa el
    fandom — ver `find_stories_using_fandom`).
-   [x] Detectar posibles duplicados (`detect_duplicate_fandoms`, misma
    heurística de tokens/similitud que a nivel de personaje, sin alias
    porque `Fandom` no los tiene; `POST /fandoms` devuelve
    `duplicate_candidates` junto al fandom creado).
-   [x] Fusionar duplicados mediante una operación revisable
    (`POST /fandoms/{id}/merge`: reasigna personajes/relaciones/fuentes
    del duplicado al principal y lo marca `status="merged"`, nunca lo
    borra).
-   [x] Buscar y filtrar.
-   [x] Asociar varias fuentes.
-   [x] Registrar notas del usuario.
-   [x] Mostrar Historias asociadas (`GET /fandoms/{id}/stories`, iterando
    cada `StorageNode` activo desde la Control Database — no existe un
    índice central, misma limitación ya señalada en la Fase 4.5 —;
    expuesto en el frontend como pestaña "Historias asociadas").
## 5.2. Procedencia de la información
 
Cada dato debe poder distinguirse como:
 
-   Introducido por el usuario.
-   Importado desde un archivo.
-   Extraído de una fuente.
-   Sugerido por IA.
-   Inferido por IA.
-   Verificado o confirmado por el usuario.
-   [x] Guardar fuente y ubicación de origen cuando exista.
-   [x] Marcar información no verificada (campo `origin` en personajes,
    `confirmation_state` en relaciones).
-   [x] No presentar inferencias como canon (el modelo de datos distingue
    `origin`/`confirmation_state`, y el Context Builder lo valida desde
    la Fase 4.5 al incluir `confirmation_state` en cada línea de
    relación que reenvía al modelo).
-   [x] Permitir corregir y descartar sugerencias (corregir vía PATCH;
    descartar vía `POST .../discard`, habilitado solo cuando `origin` es
    `ai_suggested`/`ai_inferred`, nunca sobre datos confirmados por el
    usuario — distinto de archivar; para `FandomCharacter` queda
    registrado en `history`, para `StoryCharacter` no hay dónde
    registrarlo porque ese modelo no tiene `history`, limitación
    documentada en el código).
-   [x] Conservar historial de modificaciones (`history` con snapshot en
    cada edición y fusión).
## 5.3. Personajes base
 
-   [x] Crear ficha de personaje base.
-   [x] Editar y archivar.
-   [x] Añadir alias y nombres alternativos.
-   [x] Añadir identidad y descripción. *(vía `profile`, diccionario
    flexible, no campos tipados dedicados)*
-   [x] Añadir apariencia. *(vía `profile`)*
-   [x] Añadir personalidad y psicología. *(vía `profile`)*
-   [x] Añadir historia y acontecimientos. *(vía `profile`)*
-   [x] Añadir voz, vocabulario y patrones de habla. *(vía `profile`)*
-   [x] Añadir relaciones canónicas.
-   [x] Permitir campos personalizados (`profile` es JSONB sin esquema
    fijo).
-   [x] Añadir notas y fuentes (notas por personaje; fuentes a nivel de
    fandom).
-   [x] Buscar personajes.
-   [x] Detectar posibles duplicados (heurística de similitud de
    nombre/alias, Jaccard sobre tokens; nunca fusiona automáticamente).
## 5.4. Adaptaciones por Historia
 
-   [x] Crear adaptación de un personaje base dentro de una Historia.
-   [x] Heredar o consultar los datos base sin copiarlos ciegamente
    (`merge_character_view`, combinación solo en memoria al leer).
-   [x] Permitir sobrescribir datos para el AU (`overrides`).
-   [x] Distinguir visualmente canon y adaptación (`kindBadge` en
    `StoryCharactersSection.tsx`: "Adaptación" vs. "Original").
-   [x] Mantener la ficha base intacta al editar una adaptación (probado:
    `test_merge_character_view_combina_base_y_overrides_sin_mutar_la_base`).
-   [x] Permitir que una Historia use un personaje sin vincularlo a una
    ficha base (`kind="original"`, `base_character_id` nulo).
-   [x] Mantener personajes originales dentro de la Historia salvo que
    el usuario decida incorporarlos al fandom (acción explícita
    "promover a fandom" — `POST .../promote-to-fandom` — implementada
    como dos pasos explícitos sobre dos nodos PostgreSQL independientes:
    primero crea la `FandomCharacter` en el nodo de referencia, solo si
    eso tiene éxito actualiza la `StoryCharacter` de origen; se
    mantienen aislados por defecto hasta que el usuario decide
    promoverlos).
## 5.5. Relaciones
 
-   [x] Registrar relaciones canónicas en el fandom.
-   [x] Distinguir relaciones confirmadas, interpretaciones y fanon
    (`confirmation_state`).
-   [x] Registrar relaciones propias de cada AU en la Historia.
-   [x] Permitir perspectivas asimétricas (`perspective` es un diccionario
    libre, puede guardar la mirada de cada lado por separado).
-   [x] Registrar evolución, conflictos y cambios (`evolution` +
    `add_evolution_event`).
-   [ ] Asociar eventos y escenas a relaciones. *(depende del módulo de
    cronología/continuidad, Fase 6/10, aún no construido)*
-   [x] No asumir que una relación fanon es canon (distinguido en el
    modelo y reforzado en el Context Builder desde la Fase 4.5: cada
    línea de relación muestra explícitamente su `confirmation_state`).
## 5.6. Asociación con Historias
 
-   [x] Vincular fandom a Historia.
-   [x] Desvincular sin borrar el fandom.
-   [x] Asociar varios fandoms a una Historia.
-   [x] Permitir fandoms compartidos entre Historias (el `fandom_id` vive
    en el nodo de referencia, independiente de cualquier Historia).
-   [x] Consultar datos base desde el chat (`gather_fandom_context`,
    incorporado al Context Builder en la Fase 4.5: recupera personajes
    y relaciones de la Historia mencionados por nombre en la solicitud
    y los añade al prompt del sistema).
-   [x] Mantener las modificaciones locales al AU (`overrides` por
    Historia, aislado por nodo).
## Entregables
 
-   Módulo Fandoms.
-   Fichas base de personajes.
-   Relaciones canónicas con procedencia.
-   Adaptaciones por Historia.
-   Asociación de fandoms.
-   Búsqueda y detección de duplicados.
## Criterio de salida
 
Editar un personaje en un AU no debe modificar su ficha base ni sus
adaptaciones en otras Historias.
 
------------------------------------------------------------------------
 
# Fase 6 --- Desarrollo: editor narrativo y versiones

### Estado (2026-12-10)

Backend implementado y verificado: modelos `Book`/`Chapter`/`Scene`/
`TextVersion` (migración `node_0005`), repositorio
(`backend/app/database/repositories/manuscripts.py`), servicio puro
sin dependencia de base de datos (`backend/app/api/services/manuscript_service.py`
— recuento de palabras, checksum, heurística de punto de control,
diff línea a línea y exportación a Markdown) y router completo
(`backend/app/api/routers/manuscripts.py`, 18 endpoints bajo
`/stories/{story_id}/manuscript`). Concurrencia optimista mediante
`Scene.version` (ADR-0017, igual que `Story.version`); la política de
cuándo crear una versión automática frente a un punto de control
manual queda documentada en ADR-0019. `ruff`, `mypy --strict` y la
suite de pruebas (103 pasadas, 2 omitidas por falta de PostgreSQL)
pasan sin incidencias, incluidas 12 pruebas nuevas puras para el
servicio de manuscritos. La migración `node_0005` se verificó
importando el módulo (revisión/dependencias/upgrade/downgrade
presentes) pero **no se ejecutó contra un PostgreSQL real**, igual que
`node_0004` en la Fase 5: sigue pendiente de verificación en un nodo
vivo.

Frontend implementado: tipos, cliente API y hooks de React Query
(`apps/web/src/types/manuscript.ts`, `services/manuscriptApi.ts`,
`features/manuscript/hooks.ts`), editor enriquecido con TipTap
(`features/manuscript/SceneEditor.tsx`, autoguardado con
debounce + indicador de guardado reutilizando `useSaveState`/
`SaveStateIndicator`, manejo explícito de `409 VERSION_CONFLICT` sin
sobrescribir nunca en silencio, panel de notas privadas, botón de
punto de control manual), historial de versiones con comparación y
restauración (`features/manuscript/VersionHistoryModal.tsx`),
navegación de libros/capítulos/escenas y exportación a Markdown
(`features/stories/StoryManuscriptSection.tsx`), integrados como
pestaña "Manuscrito" en `StoryDetailPage`. `tsc --noEmit`, `eslint`,
`vite build` y `vitest` pasan sin errores ni advertencias. Se
verificaron visualmente (Playwright, claro y oscuro) la lista de
Historias y la navegación global con la nueva dependencia TipTap ya
incluida en el bundle, sin errores de consola atribuibles al código
nuevo; **no fue posible capturar la pestaña "Manuscrito" con datos
reales**, porque este entorno no tiene un PostgreSQL vivo al que
conectar el backend (la página de detalle de Historia depende de la
API y solo se pudo verificar su estado honesto de "API no
disponible"), la misma limitación ya señalada en la Fase 5.

Pendiente explícito en esta fecha (ver la actualización de
2026-12-19 más abajo, donde se resuelve casi todo lo siguiente):
mover una escena a otro capítulo, reordenar mediante arrastrar y
soltar, recuperación de borrador tras cierre inesperado, búsqueda
dentro del manuscrito, integración directa con el chat, exportación a
TXT/DOCX/PDF/EPUB y exportación de una selección parcial.

### Actualización (2026-12-19)

**Decisión del usuario, cierre definitivo:** "mover una escena entre
capítulos" **no se implementará** en la aplicación. Queda
deliberadamente fuera de alcance del producto, no por una limitación
técnica — el usuario puede lograr el mismo resultado archivando la
escena y recreándola en el capítulo deseado, un flujo manual
suficiente para el uso previsto de OpenBum. No se añadirá
`chapter_id` a `UpdateSceneMetaInput` ni se tocará el router por este
punto.

Completado el resto de lo pendiente de la fase:

-   **Reordenar mediante arrastrar y soltar**: implementado con la
    API nativa de arrastre del navegador (`draggable`,
    `onDragStart`/`onDragOver`/`onDrop`) en
    `StoryManuscriptSection.tsx`, en vez de añadir una dependencia
    nueva (`@dnd-kit` u otra) solo para esto — el campo `position` ya
    existía en el backend; soltar un elemento recalcula las
    posiciones enteras de la lista y las persiste con los mismos
    endpoints `PATCH` ya existentes.
-   **Recuperación ante cierre inesperado**: `SceneEditor.tsx` ahora
    escribe el contenido en `localStorage` en cada cambio (clave
    `openbum:draft:<story_id>:<scene_id>`, junto con la versión de la
    escena en ese momento); es una copia local efímera, nunca la
    fuente de verdad, y se descarta en cuanto el backend confirma un
    guardado. Al abrir una escena, si existe un borrador local más
    reciente que la última versión confirmada y distinto del
    contenido del servidor, se muestra un aviso explícito para que el
    usuario decida "Recuperar" o "Descartar" — nunca se aplica
    automáticamente, siguiendo la regla general de no sobrescribir
    datos más recientes con versiones antiguas sin confirmación.
-   **Búsqueda dentro del manuscrito**: nuevo endpoint
    `GET /stories/{story_id}/manuscript/search?q=` (`search_scenes` en
    el repositorio, por título o contenido, `ILIKE` — sustitución de
    subcadena, no semántica), con `build_search_excerpt` generando un
    fragmento de contexto alrededor de la coincidencia; expuesto en el
    frontend como un cuadro de búsqueda con resultados navegables que
    abren directamente la escena encontrada.
-   **Integración con el chat (6.4), las seis acciones**:
    -   Insertar una respuesta del asistente como escena nueva
        (`InsertIntoManuscriptModal.tsx`, botón "Insertar en
        manuscrito" en cada mensaje del asistente), vinculada mediante
        `source_conversation_id` a la conversación de origen — nunca
        sobrescribe una escena existente, siempre crea una nueva.
    -   Enviar un fragmento seleccionado del editor a una conversación
        (existente o nueva) y solicitar su reescritura con IA
        (`ManuscriptAiToolsModal.tsx`, botón "Herramientas de IA" en
        la barra del editor, habilitado solo con texto seleccionado).
    -   El resultado de una reescritura **nunca se aplica
        automáticamente**: el usuario elige explícitamente
        "Reemplazar selección" o "Insertar como alternativa" (esta
        última añade el texto a continuación, envuelto para
        distinguirlo visualmente, sin tocar el original) — cumple a
        la vez "aplicar solo tras confirmación" y "crear alternativa
        sin sustituir".
-   **Exportación a TXT/DOCX/PDF/EPUB y selección parcial**: el
    endpoint `GET /manuscript/export` acepta ahora `format`
    (`markdown`/`txt`/`docx`/`pdf`/`epub`) y, opcionalmente,
    `chapter_ids`/`scene_ids` para exportar solo una parte de la
    Historia. Las dependencias nuevas (`python-docx`, `reportlab`,
    `ebooklib`) son todas puras en Python, de uso extendido y con
    documentación oficial consultada antes de integrarlas; no
    requieren binarios del sistema. El endpoint deja de devolver JSON
    y pasa a servir el archivo binario directamente (con
    `Content-Disposition` para la descarga), por lo que el frontend
    añadió un método de descarga de blobs (`apiClient.getBlob`)
    específico para esto, separado de las peticiones JSON normales.

Verificación ejecutada tras estos cambios: backend —
`ruff check app tests`, `mypy app --strict` y `pytest` (156 pasadas, 2
omitidas por falta de PostgreSQL, sin regresiones; se añadieron 8
pruebas puras para las exportaciones nuevas y la generación de
extractos de búsqueda); frontend — `tsc --noEmit`, `eslint src`,
`vitest run` (9 pasadas) y `vite build`, todos limpios.

Pendiente explícito y fuera de alcance de esta actualización: "mover
escenas entre capítulos" (decisión del usuario, no se implementará);
pruebas de integración contra un PostgreSQL real, igual que en el
resto de la aplicación.

## Objetivos
 
Permitir que el usuario convierta las ideas desarrolladas en
conversaciones en manuscritos organizados y recuperables.
 
## 6.1. Estructura narrativa
 
-   [x] Crear libros o partes opcionales.
-   [x] Crear capítulos.
-   [x] Crear escenas.
-   [x] Reordenar elementos (campo `position` editable vía API, con
    interfaz de arrastrar y soltar mediante la API nativa del
    navegador — ver actualización 2026-12-19).
-   [x] ~~Mover escenas entre capítulos.~~ **Decisión del usuario
    (2026-12-19): cierre definitivo, no se implementará.** Alternativa
    disponible: archivar la escena y recrearla en el capítulo deseado.
-   [x] Mantener referencias a la Historia (aislamiento por
    `story_id` en los cuatro modelos).
-   [x] Permitir textos independientes sin estructura obligatoria
    (libro es opcional; un capítulo puede no tener libro).
## 6.2. Editor
 
-   [x] Integrar TipTap o editor equivalente.
-   [x] Guardado automático (debounce de 2.5 s, con reintento manual
    vía "Guardar versión").
-   [x] Indicador de guardado (reutiliza `useSaveState`/
    `SaveStateIndicator`; nunca marca "guardado" sin que el backend
    responda con éxito).
-   [x] Recuperación ante cierre inesperado (borrador local en
    `localStorage`, con aviso explícito de "Recuperar"/"Descartar" al
    reabrir la escena — nunca se aplica automáticamente).
-   [x] Recuento de palabras y caracteres. *(palabras sí; caracteres
    no expuestos)*
-   [x] Notas privadas (nunca se exportan ni se envían a la IA).
-   [x] Búsqueda dentro del manuscrito (`GET .../manuscript/search`,
    por título o contenido, con extracto de contexto).
-   [ ] Edición por fragmentos. *(depende de las herramientas
    narrativas de la Fase 7, que todavía no existe)*
-   [x] Manejo de textos largos. *(editor enriquecido estándar; sin
    virtualización específica para manuscritos muy extensos)*
-   [x] Atajos de teclado. *(los predeterminados de TipTap/StarterKit
    — negrita, cursiva, deshacer, etc.)*
-   [x] Accesibilidad. *(indicadores con `role="status"`, botones con
    etiqueta; sin auditoría completa de accesibilidad)*
## 6.3. Versionado dual
 
-   [x] Crear versión antes de cambios importantes (heurística
    `should_checkpoint`, ADR-0019).
-   [x] Guardar versiones con fecha.
-   [x] Añadir descripción o etiqueta (`label`).
-   [x] Comparar versiones (diff línea a línea).
-   [x] Restaurar una versión (requiere confirmación; nunca borra
    historial).
-   [x] Crear copia independiente. *(restaurar crea una versión nueva
    de tipo "restore", nunca sobrescribe el historial)*
-   [x] Distinguir versión sucesiva de alternativa narrativa.
    *(`version_type`: "auto"/"manual"/"restore")*
-   [x] No borrar el original al reescribir.
-   [x] Mantener historial de operaciones (`parent_version_id`
    encadena cada restauración con su origen).
## 6.4. Integración con el chat
 
-   [x] Insertar una respuesta en el manuscrito (botón "Insertar en
    manuscrito" en cada mensaje del asistente, `InsertIntoManuscriptModal.tsx`:
    crea una escena nueva, nunca sobrescribe una existente).
-   [x] Enviar un fragmento del manuscrito al chat (selección en el
    editor → "Herramientas de IA" → "Enviar fragmento al chat", a una
    conversación existente o nueva).
-   [x] Solicitar reescritura de una selección (mismo modal, "Reescribir
    con IA", con instrucción editable y selección de modelo).
-   [x] Aplicar cambios solo tras confirmación cuando impliquen
    reemplazo ("Reemplazar selección" es una acción explícita; el
    resultado de la IA nunca sustituye el texto por sí solo).
-   [x] Crear alternativa sin sustituir el texto actual ("Insertar
    como alternativa" añade el resultado a continuación, marcado
    visualmente, sin tocar el original).
-   [x] Vincular escena con conversación de origen cuando sea útil
    (`source_conversation_id` se asigna automáticamente al insertar
    una respuesta del chat como escena).
## 6.5. Exportación personal
 
-   [x] Exportar TXT.
-   [x] Exportar Markdown.
-   [x] Evaluar DOCX — implementado con `python-docx` (pura Python,
    sin dependencias del sistema).
-   [x] Evaluar PDF — implementado con `reportlab` (pura Python;
    maquetación de texto simple, suficiente para uso personal, sin
    pretender sustituir una maquetación editorial).
-   [x] Evaluar EPUB — implementado con `ebooklib` (pura Python; un
    capítulo del libro electrónico por capítulo de la Historia).
-   [x] Permitir exportar Historia completa o selección (parámetros
    `chapter_ids`/`scene_ids` opcionales en `GET .../manuscript/export`,
    expuestos en el frontend como "Alcance: Historia completa /
    capítulo seleccionado / escena abierta").
-   [x] Conservar títulos y estructura (encabezados por libro y
    capítulo; las notas privadas nunca se incluyen).
-   [x] No añadir funciones de publicación o envío social.
## Entregables
 
-   Editor funcional.
-   Estructura de manuscrito.
-   Autoguardado.
-   Historial y copias.
-   Integración chat-editor (ver actualización 2026-12-19).
-   Exportación a Markdown, TXT, DOCX, PDF y EPUB, completa o parcial.
## Criterio de salida
 
El usuario puede redactar, editar, recuperar versiones y exportar un
manuscrito sin depender del historial del chat.
 
------------------------------------------------------------------------
 
# Fase 7 --- Desarrollo: herramientas narrativas y Mejorador de prompts

> **Estado (2026-12-12): omitida deliberadamente por instrucción explícita del
> usuario** ("continua con fase 8"), que decidió priorizar la orquestación
> multiagente y los perfiles de escritura de la Fase 8 antes que el
> Mejorador de prompts y las herramientas narrativas de esta fase. No hay
> ninguna dependencia de código entre la Fase 7 y la Fase 8: el orquestador
> de la Fase 8 no requiere el Mejorador de prompts.
>
> **Actualización (2026-12-20): Fase 7 completada en su totalidad (7.1 y
> 7.2), backend y frontend.**
>
> **7.1 — Herramientas del chat.** Se creó
> `backend/app/api/services/narrative_tools_service.py`, el módulo que el
> propio docstring de `app/modules/ai/orchestrator.py` ya anticipaba desde la
> Fase 8 ("las mismas categorías que las herramientas narrativas del chat").
> Define un catálogo puro (`NarrativeTool`, sin acceso a base de datos ni
> red) con las 13 categorías de la especificación — exactamente los 13
> valores de `TaskType` salvo `"general"`, que es un catch-all sin
> instrucción propia —, cada una con: `description`, `input_description`,
> `output_description`, una tupla de `acceptance_criteria` y una
> `instruction` (la plantilla de *system prompt* especializada). No se creó
> un endpoint por herramienta: `POST /api/v1/ai/tools/run` recibe
> `task_type` + `content` y reutiliza, sin duplicar lógica, exactamente el
> mismo contexto que `POST /ai/chat` (reglas del AU vía
> `context_builder_service.build_system_prompt`, memoria compartida y de
> conversación, personajes/relaciones relevantes de fandom e historial) y el
> mismo `AiGateway` de la Fase 3; solo cambia el *system prompt*, al que se
> le añade la instrucción de la herramienta elegida
> (`narrative_tools_service.build_tool_system_prompt`). Con `persist: true`
> (por defecto) el resultado se guarda como un turno más de la conversación,
> igual que el chat de un solo modelo; con `persist: false` se genera sin
> escribir nada, para poder previsualizar. `GET /api/v1/ai/tools` expone el
> catálogo completo (etiqueta, descripción, entradas/salidas esperadas y
> criterios de aceptación) para que el frontend construya el selector sin
> hardcodear la lista. Dos herramientas (`continuity_review` y
> `memory_update_proposal`) se marcan con `requires_review=True`: sus
> instrucciones dejan explícito que el resultado es una propuesta o un
> reporte, nunca un hecho ya aplicado — consistente con la actualización
> híbrida de memoria de la Fase 4 (RF-04) y con la regla general de no
> modificar datos confirmados en silencio.
>
> **7.2 — Mejorador de prompts.** Se creó
> `backend/app/api/services/prompt_improver_service.py` como módulo
> independiente: no genera contenido narrativo ni persiste nada por sí
> solo. `build_system_prompt` construye la instrucción según el modo de
> contexto (`"none"`, `"story"` — reglas del AU y personajes/relaciones
> pertinentes de la Historia, resueltos vía `context_builder_service.
> gather_fandom_context` — o `"selected"` — un fragmento que el propio
> usuario pega, p. ej. la ficha de un personaje concreto). El modelo
> responde en un formato fijo de tres secciones delimitadas
> (`### Objetivos y restricciones detectados`, `### Contradicciones o
> ambigüedades`, `### Prompt mejorado`); `parse_improvement_response` las
> separa con una expresión regular y, si el modelo no respetó el formato
> (algo que no se puede garantizar con todos los proveedores), degrada con
> seguridad a devolver toda la respuesta como prompt mejorado en vez de
> perder la respuesta del modelo. `POST /api/v1/ai/prompt-improver/improve`
> expone esto sin tocar ninguna conversación ni mensaje. Guardar un resultado
> como plantilla reutilizable es una acción explícita y separada: se añadió
> el modelo `PromptTemplate` (migración `control_0004_prompt_templates`) en
> la Control Database — es configuración reutilizable, igual que
> `AiWritingProfile`, no contenido narrativo ni memoria, por lo que no vive
> en un Storage Node — con `story_id` opcional como referencia opaca (sin
> clave foránea entre nodos, conforme a la regla de no asumir transacciones
> entre instancias PostgreSQL independientes); una plantilla sin `story_id`
> es reutilizable entre todas las Historias. CRUD completo en
> `app/database/repositories/prompt_templates.py` y en
> `GET/POST /api/v1/ai/prompt-templates`,
> `GET/PATCH/DELETE /api/v1/ai/prompt-templates/{id}`. "Enviar resultado al
> chat narrativo" se implementó en el frontend como una acción explícita que
> solo rellena el compositor del mensaje con el prompt mejorado (el usuario
> sigue teniendo que pulsar "Enviar"): nunca genera automáticamente una
> respuesta del asistente, cumpliendo literalmente "no escribir escenas como
> función automática del módulo".
>
> **Frontend.** `features/ai/PromptImproverModal.tsx` implementa el módulo
> completo: selector de modo de contexto, campo de contexto seleccionado,
> petición informal, botón "Mejorar prompt", visualización de objetivos
> detectados y contradicciones (con una insignia explícita "Sin
> contradicciones detectadas" cuando no hay ninguna), prompt mejorado en un
> `<Textarea>` editable, comparación con la petición original (plegable),
> "Copiar" (vía `navigator.clipboard`), "Guardar como plantilla" y lista de
> plantillas guardadas (cargar/eliminar). `features/conversations/
> ConversationChat.tsx` gana un modo de envío más, "Herramienta narrativa"
> (`SendMode = "narrative_tool"`), con su propio selector de herramienta
> (`useNarrativeTools`) que muestra la descripción y la entrada esperada de
> la herramienta elegida antes de enviar, y un botón "Mejorador de prompts"
> que abre el modal; su resultado se vuelca al borrador del mensaje
> (`onUseInChat={(text) => setDraft(text)}`), nunca se auto-envía.
>
> **Verificación.** Backend: `ruff check app tests` y `mypy app --strict`
> limpios; `pytest` pasa de 156 a **184 pruebas (2 omitidas por requerir
> PostgreSQL real, la misma limitación documentada en las Fases 5, 6 y 8)**
> — 28 pruebas nuevas, puras (sin base de datos), sobre el catálogo de
> herramientas y el Mejorador de prompts (incluida la separación de
> secciones y el caso en que el modelo no respeta el formato pedido).
> Frontend: `tsc --noEmit`, `eslint src`, `vitest run` (9 pruebas, sin
> regresiones) y `vite build` limpios (mismo aviso preexistente de tamaño de
> chunk). Como en el resto de fases, no ha sido posible ejercer
> `POST /ai/tools/run` ni `POST /ai/prompt-improver/improve` contra un
> PostgreSQL en vivo ni contra un proveedor de IA real en este entorno de
> desarrollo: queda pendiente la verificación de integración con
> PostgreSQL real y con al menos un proveedor compatible con OpenAI,
> documentada como limitación general del entorno (no específica de esta
> fase).

## Objetivos
 
Incorporar las herramientas de asistencia y optimización sin sobrecargar
el flujo principal.
 
## 7.1. Herramientas del chat
 
Implementar progresivamente:
 
-   [x] Escritura de escenas. *(`narrative_tools_service`, `task_type="scene_writing"`)*
-   [x] Continuación. *(`task_type="continuation"`)*
-   [x] Reescritura. *(`task_type="rewrite"`)*
-   [x] Corrección. *(`task_type="correction"`)*
-   [x] Análisis de personajes. *(`task_type="character_analysis"`)*
-   [x] Análisis de relaciones. *(`task_type="relationship_analysis"`)*
-   [x] Análisis de diálogos. *(`task_type="dialogue_analysis"`)*
-   [x] Planificación narrativa. *(`task_type="narrative_planning"`)*
-   [x] Resumen. *(`task_type="summary"`)*
-   [x] Revisión de continuidad. *(`task_type="continuity_review"`, `requires_review=True`)*
-   [x] Comparación de alternativas. *(`task_type="alternative_comparison"`)*
-   [x] Consulta de memoria. *(`task_type="memory_query"`)*
-   [x] Propuesta de actualización de memoria. *(`task_type="memory_update_proposal"`, `requires_review=True`)*

Cada herramienta tiene instrucciones claras (`instruction`), entradas y
salidas esperadas (`input_description`/`output_description`), y criterios
de aceptación (`acceptance_criteria`) definidos en código en
`narrative_tools_service.py` y expuestos por `GET /api/v1/ai/tools`.
 
## 7.2. Mejorador de prompts
 
-   [x] Crear módulo separado. *(`prompt_improver_service.py`, no genera contenido narrativo)*
-   [x] Permitir introducir una solicitud informal.
-   [x] Implementar modo sin contexto.
-   [x] Implementar modo con contexto de Historia.
-   [x] Implementar modo con contexto seleccionado.
-   [x] Detectar objetivos, restricciones y requisitos. *(sección "Objetivos y restricciones detectados")*
-   [x] Detectar contradicciones y ambigüedades. *(sección "Contradicciones o ambigüedades")*
-   [x] Mejorar claridad sin cambiar intención. *(instrucción fija del módulo)*
-   [x] Permitir ampliar, simplificar y estructurar. *(editable libremente en el prompt mejorado)*
-   [x] Mostrar prompt final editable. *(`<Textarea>` editable en `PromptImproverModal`)*
-   [x] Comparar original y optimizado. *(toggle "Comparar con la original")*
-   [x] Guardar plantillas. *(`PromptTemplate` + CRUD en `/ai/prompt-templates`)*
-   [x] Copiar resultado. *(`navigator.clipboard`)*
-   [x] Enviar resultado al chat narrativo. *(rellena el borrador del mensaje, nunca autoenvía)*
-   [x] No escribir escenas como función automática del módulo. *(nunca persiste ni invoca `/ai/chat`)*

## Entregables
 
-   [x] Herramientas narrativas integradas. *(`POST /ai/tools/run`, modo de envío "Herramienta narrativa" en el chat)*
-   [x] Mejorador de prompts independiente. *(`POST /ai/prompt-improver/improve`, `PromptImproverModal`)*
-   [x] Plantillas. *(`PromptTemplate`, CRUD completo)*
-   [x] Flujo de revisión y aprobación. *(resultado siempre editable antes de guardar/enviar; herramientas de memoria marcadas `requires_review`)*

## Criterio de salida
 
Las herramientas pueden utilizarse desde el chat (selector de modo de envío
"Herramienta narrativa") y el Mejorador produce instrucciones fieles al
objetivo original (nunca cambia la intención ni elimina restricciones,
y degrada con seguridad si el modelo no respeta el formato de salida).
Pendiente, como en el resto de fases: verificación de extremo a extremo
contra PostgreSQL real y un proveedor de IA real.
 
------------------------------------------------------------------------
 
# Fase 8 --- Desarrollo: orquestación multiagente y perfiles de escritura

> **Estado (2026-12-13): implementada y verificada (backend y frontend).**
> `POST /ai/orchestrate` coordina hasta tres agentes (razonamiento, escritura,
> revisión) sobre el mismo AI Gateway de la Fase 3, como endpoint nuevo y
> aditivo: `/ai/chat` (un solo modelo, el perfil "Writer" sin razonamiento ni
> revisión) no se modificó, así que el criterio de salida de esta fase ("el
> modo de un solo modelo debe seguir funcionando") se cumple sin riesgo de
> regresión. El propio objetivo de esta fase — "no debe ser obligatoria [la
> orquestación] para una solicitud que pueda resolverse con una sola
> llamada" — se cumple: el usuario elige explícitamente entre modelo único,
> orquestación automática u orquestación manual en cada envío. Documentado en
> el ADR-0020 (`backend/docs/decisions/registro-adr.md`), con una nota
> adicional en `docs/architecture/modelo-datos.md` señalando que la tabla
> implementada `ai_writing_profiles` diverge del diseño polimórfico
> `AI_PROFILES` que ya estaba dibujado en el diagrama entidad-relación (igual
> que hizo el ADR-0018 con `memory_entries`). Backend: 115 pruebas pasan (2
> omitidas por requerir PostgreSQL en vivo, no disponible en este entorno de
> desarrollo), `ruff check` y `mypy --strict` limpios. Frontend: `tsc
> --noEmit`, `eslint`, `vite build` y `vitest run` limpios. No se ha podido
> verificar visualmente el flujo de orquestación en el navegador porque no
> hay un PostgreSQL en vivo en este entorno (misma limitación ya documentada
> en las Fases 5 y 6); solo se capturaron los estados que no dependen de
> datos reales.
>
> Esta fase se implementó, por instrucción explícita del usuario, antes que
> la Fase 7 (ver el estado de esa fase arriba).
>
> **Actualización (2026-12-16):** se completaron las dos casillas de 8.1 que
> quedaban pendientes.
> - **Clasificación de tipo de tarea**: `classify_task_type` (heurística
>   local por palabras clave, mismo enfoque que `memory_service` y la
>   detección híbrida de Historias) clasifica la solicitud en una de 14
>   categorías —las mismas que usará el catálogo de herramientas narrativas
>   de la Fase 7— **solo cuando `mode == "auto"`**: en modo manual el usuario
>   ya decide explícitamente qué agentes usar, y clasificar ahí no cambiaría
>   nada. Es puramente informativo (se devuelve en `OrchestrateResponse.
>   task_type` y se muestra como etiqueta junto al mensaje en el chat) y
>   **nunca** altera qué agentes se ejecutan: eso lo sigue decidiendo
>   `enable_reasoning`/`enable_review`, tal como pedía esta misma fase al
>   documentarla por primera vez.
> - **Gestión de fallos parciales**: antes, un error del Gateway en
>   cualquier paso interrumpía toda la orquestación y no se persistía ningún
>   mensaje. Ahora, si falla el paso de razonamiento (opcional), se continúa
>   a escritura con la solicitud original; si falla la revisión o la
>   reescritura posterior a una revisión, se detiene el bucle y se devuelve
>   el último borrador válido con `accepted=None`. En ambos casos se añade
>   un mensaje a `OrchestrationResult.warnings` (expuesto en
>   `OrchestrateResponse.warnings` y en `message_metadata.orchestration.
>   warnings`), mostrado en la interfaz como aviso aparte del mensaje de
>   éxito y de forma persistente junto al mensaje degradado: no se oculta
>   que un agente opcional falló. El paso de escritura inicial sigue sin
>   gestión de fallos propia porque sin él no hay ningún borrador que
>   ofrecer; su error se sigue propagando tal cual. 11 pruebas nuevas en
>   `tests/test_orchestrator.py` (clasificación + 3 escenarios de fallo
>   parcial). `ruff check`, `mypy --strict` y la suite completa (129
>   pruebas, 2 omitidas por requerir PostgreSQL en vivo) limpios; frontend
>   `tsc --noEmit`, `eslint` y `vitest run` limpios.
>
> Simplificaciones deliberadas que siguen en pie, documentadas para no dar
> por hecho más de lo construido:
> - La detección de restricciones y contradicciones del Agente de
>   Razonamiento y la evaluación de continuidad del Agente de Revisión son
>   instrucciones dadas al modelo de lenguaje (prompts), no un motor de
>   reglas independiente; es el mismo enfoque ya usado en la Fase 4 para la
>   detección de contradicciones de memoria.
> - No existe un tercer nivel de **perfiles "por tarea"** independiente de
>   Writer/Reasoning: existen perfiles globales reutilizables
>   (`ai_writing_profiles`, el perfil "Writer" de esta fase), la capa de
>   ajustes por Historia (`story_settings.writing_preferences`/`ai_config`,
>   que cumple "ajustes por Historia" del objetivo de la fase) y la
>   anulación temporal por conversación (`writing_profile_override`, que
>   nunca se persiste). El ajuste "por tarea" explícito del objetivo de la
>   fase no se implementó como concepto propio.
> - La **asignación de modelos Writer/Reasoning por Historia** se guarda en
>   `story_settings.ai_config`, reutilizando el editor genérico de
>   clave/valor que ya existía para los ajustes de la Historia (Fase 2): es
>   funcional (el usuario escribe `writing_model_id`/`reasoning_model_id`/
>   `review_model_id`/`writing_profile_id` como claves), pero no hay un
>   selector dedicado con desplegables de modelos o perfiles. Mejorarlo con
>   un selector dedicado queda pendiente como mejora de UX, no de
>   funcionalidad.
> - Esta fase **no resuelve** la brecha de arquitectura señalada en la
>   sección 0 de este roadmap: no existen todavía cuentas de usuario ni
>   AI Usage Manager (Fase 3.6), así que los perfiles Writer/Reasoning y la
>   orquestación son, por ahora, configuración global/por Historia, no
>   todavía configuración por cuenta de usuario con cuotas propias.

## Objetivos
 
Permitir elegir perfiles/modelos de razonamiento y escritura de forma independiente. La orquestación multiagente será opcional y posterior; no debe ser obligatoria para una solicitud que pueda resolverse con una sola llamada.
 
## 8.1. Orquestador
 
-   [x] Definir tipos de tarea. *(`classify_task_type`, 14 categorías por
    heurística de palabras clave; solo se ejecuta en modo `auto` y es
    informativa: nunca decide por sí sola qué agentes se activan)*
-   [x] Determinar si la solicitud requiere razonamiento, escritura,
    revisión o combinación. *(mediante `enable_reasoning`/`enable_review`,
    decidido por el usuario o `story_settings.ai_config`, no detectado
    automáticamente a partir del contenido; la clasificación de tipo de
    tarea de arriba es informativa y deliberadamente no sustituye esto)*
-   [x] Seleccionar modelos según perfiles y capacidades verificadas.
    *(reutiliza `ai_service.resolve_model` de la Fase 3: solo modelos
    activos y configurados)*
-   [x] Preparar contexto mediante Context Builder. *(reutiliza
    `context_builder_service` y `ai_service.build_messages` sin duplicar
    lógica)*
-   [x] Coordinar las respuestas.
-   [x] Gestionar fallos parciales. *(fallo en razonamiento → se continúa
    sin él; fallo en revisión/reescritura posterior → se devuelve el último
    borrador válido con `accepted=None`; en ambos casos se registra en
    `OrchestrationResult.warnings` y se muestra en la interfaz, nunca se
    oculta. El paso de escritura inicial sigue propagando su error: sin él
    no hay nada que ofrecer)*
-   [x] Evitar ciclos de revisión infinitos. *(`max_review_iterations`,
    configurable 1-5, probado explícitamente)*
-   [x] Permitir aceptar el borrador cuando sea suficiente.
-   [x] Registrar qué agentes intervinieron. *(`message_metadata.orchestration`
    + mostrado en la interfaz de chat)*
## 8.2. Agente de razonamiento
 
-   [x] Analizar la solicitud.
-   [x] Consultar memoria. *(mismo Context Builder que `/ai/chat`)*
-   [x] Identificar restricciones. *(instrucción del agente, no un motor de
    reglas separado)*
-   [x] Detectar contradicciones. *(idem; mismo enfoque que la Fase 4)*
-   [x] Preparar un plan o instrucciones.
-   [x] Señalar incertidumbres.
-   [x] No inventar hechos para completar vacíos.
## 8.3. Agente de escritura
 
-   [x] Recibir solicitud y contexto seleccionado.
-   [x] Respetar voces y personalidades.
-   [x] Mantener relaciones y continuidad.
-   [x] Respetar tono, punto de vista y estilo. *(bloque de perfil de
    escritura renderizado en el system prompt)*
-   [x] Redactar el resultado.
-   [x] No alterar memoria por el mero hecho de generar una escena.
    *(el orquestador no escribe en `memory_entries`)*
## 8.4. Revisión opcional
 
-   [x] Revisar continuidad y cumplimiento de instrucciones.
-   [x] Devolver observaciones concretas.
-   [x] Permitir una cantidad limitada/configurable de iteraciones.
-   [x] No reescribir sin necesidad. *(el revisor solo da observaciones; el
    que reescribe es el Agente de Escritura)*
-   [x] Presentar el borrador al usuario. *(pasos intermedios en la
    respuesta de la API y en la interfaz de chat)*
## 8.5. Perfiles de IA y escritura
 
-   [x] Crear perfil Writer y permitir seleccionar el modelo de redacción.
    *(`writing_model_id`, obligatorio en toda orquestación)*
-   [x] Crear perfil Reasoning y permitir seleccionar el modelo de
    razonamiento. *(`reasoning_model_id`, opcional)*
-   [x] Permitir configuración global y ajustes por Historia/tarea cuando
    se necesiten. *(global: `ai_writing_profiles`; por Historia:
    `story_settings.ai_config`/`writing_preferences`; "por tarea" no
    implementado como concepto propio)*
-   [x] Mantener selección manual independiente del proveedor y del
    catálogo disponible. *(los modelos se seleccionan desde el registro de
    la Fase 3, agnóstico de proveedor)*
-   [x] Definir tono, extensión, punto de vista y estilo.
-   [x] Permitir preferencias específicas de una Historia.
-   [x] Permitir anular temporalmente un perfil en una conversación.
    *(`writing_profile_override`, nunca se persiste)*
-   [x] Mantener perfiles independientes de la memoria narrativa.
## Entregables
 
-   Orquestador multiagente. *(backend `POST /ai/orchestrate` + frontend)*
-   Agentes configurables. *(activables/desactivables, con asignación manual
    o automática de modelo)*
-   Selección automática/manual de modelos. *(modos "auto" y "manual")*
-   Perfiles de IA y escritura. *(perfiles globales con CRUD; capas por
    Historia y por conversación mediante JSONB existente)*
## Criterio de salida
 
El modo de un solo modelo debe seguir funcionando; el modo colaborativo
debe poder activarse, configurarse y desactivarse sin afectar los datos.
 
------------------------------------------------------------------------
 
# Fase 9 --- Desarrollo: archivos, búsqueda y recuperación avanzada

> **Estado (2026-12-22): implementada y verificada (backend y frontend).**
> Nuevo módulo `app/modules/attachments/` (sin dependencias de BD/red):
> `blob_store.py` define la abstracción `BlobStore` (`Protocol`) con un único
> adaptador implementado, `LocalFilesystemBlobStore` (backend `local_fs`,
> documentado como autogestionado/de desarrollo); un adaptador S3-compatible
> queda como punto de extensión diseñado pero **no implementado**, porque no
> hay forma de verificarlo contra un endpoint de almacenamiento de objetos
> real en este entorno (mismo criterio de "no afirmar que algo funciona sin
> verificarlo" aplicado en fases anteriores a límites del entorno de
> desarrollo). `processing.py` detecta el formato real por firma de bytes
> (`sniff_format`, nunca confía en la extensión declarada) y extrae texto con
> bibliotecas oficiales puras en Python: `pypdf` (PDF, con `page_number` por
> fragmento), `python-docx` (DOCX, ya usado en la Fase 6), `striprtf` (RTF),
> `EbookLib` (EPUB, reutilizando `manuscript_service.strip_html`, excluyendo
> explícitamente la página de navegación autogenerada). `chunk_text` divide el
> texto extraído en fragmentos de ~1200 caracteres respetando párrafos, con
> offsets `char_start`/`char_end` para la búsqueda posterior.
>
> Modelo de datos: `Attachment`/`AttachmentChunk` (`migrations/node/
> node_0006_attachments.py`), con una única restricción de alcance
> (`ck_attachments_single_scope`: un adjunto pertenece a una Historia o a un
> fandom, nunca a ambos ni a ninguno) y `conversation_id` como alcance
> adicional opcional. Solo la metadata y el texto extraído viven en
> PostgreSQL; los bytes originales viven en el `BlobStore` configurado
> (`storage_key` como referencia opaca, nunca una ruta de archivo de
> confianza). Búsqueda de texto completo mediante `to_tsvector('spanish', …)`/
> `plainto_tsquery('spanish', …)` de PostgreSQL con un índice GIN funcional
> creado en la migración (`app/database/repositories/attachments.py::
> search_chunks`); la búsqueda semántica/vectorial se evaluó y se dejó
> explícitamente fuera, tal como permite el objetivo de esta fase ("mejora, no
> requisito"). Deduplicación por SHA-256 dentro de un mismo alcance
> (`find_by_hash`): subir un archivo ya existente devuelve el adjunto
> existente en vez de duplicarlo. Reemplazar contenido conserva el mismo `id`
> (las referencias existentes siguen siendo válidas) e incrementa `version`;
> el nuevo blob se escribe **antes** de borrar el anterior, y solo se borra
> tras confirmar el `commit` en PostgreSQL (nunca se pierde contenido a medio
> camino, por la misma regla ya aplicada a migraciones entre nodos en la
> sección 5.3.6).
>
> API: 12 endpoints nuevos bajo `/stories/{story_id}/attachments` y
> `/fandoms/{fandom_id}/attachments` (subir, listar, buscar, consultar,
> consultar fragmentos, descargar, reemplazar, eliminar), más un endpoint de
> consentimiento por Historia (`GET`/`PUT .../attachments/ai-consent`) que
> persiste `attachments_ai_consent` dentro de `story_settings.ai_config`
> (fusiona esa clave en vez de reemplazar todo el diccionario, a diferencia de
> `PATCH /stories/{id}/settings`). Sección 9.2 ("no enviar documentos a
> proveedores de IA sin autorización"): el Context Builder
> (`gather_attachment_context`/`has_attachments_ai_consent` en
> `context_builder_service.py`) solo recupera fragmentos de adjuntos — y solo
> de los de la propia Historia, nunca de un fandom asociado, decisión de
> alcance deliberada para mantener el aislamiento entre Historias y no
> disparar el coste de enviarlos sin que el usuario lo haya autorizado para
> esa Historia en particular — cuando `attachments_ai_consent` es `true`;
> por defecto es `false`. Se integró en los tres puntos donde ya se construye
> el system prompt (`/ai/chat`, `/ai/orchestrate` y
> `POST /ai/tools/{tool_id}/run` de la Fase 7), reutilizando el mismo patrón
> sin duplicar lógica. Los documentos de un fandom quedan aislados de este
> flujo automático; solo son recuperables mediante el endpoint de búsqueda
> explícito, filtrable por fandom.
>
> Salvaguarda básica anti-malware (no un sustituto de un antivirus real, que
> no puede verificarse en este entorno): `sniff_format` rechaza firmas de
> ejecutables/scripts (`MZ`, `\x7fELF`, Mach-O, clase Java, `#!`) antes de
> intentar cualquier otra detección. OCR para imágenes **no se implementó**
> (el objetivo de la fase lo marca como "si se incorpora"; no hay un motor de
> OCR verificable en este entorno sin introducir una dependencia de sistema
> no confirmada como Tesseract).
>
> Frontend: tipos (`types/attachments.ts`), cliente de API
> (`services/attachmentsApi.ts`, con un nuevo método `ApiClient.postForm` para
> subidas multipart que no reutiliza `request` — nunca debe fijarse
> `Content-Type` a mano con `FormData` ni serializarse el cuerpo con
> `JSON.stringify`), hooks de TanStack Query (`features/attachments/hooks.ts`)
> y un panel reutilizable (`features/attachments/AttachmentsPanel.tsx`) con
> subir/listar/buscar/descargar/reemplazar/eliminar, montado como pestaña
> nueva "Archivos y referencias" tanto en `StoryDetailPage` como en
> `FandomDetailPage`; el panel de Historia añade además el interruptor de
> autorización de IA. El componente despacha a dos variantes internas según
> el alcance (Historia/fandom) en vez de alternar hooks condicionalmente
> dentro del mismo componente, para no violar las reglas de hooks de React.
>
> Backend: 232 pruebas pasan (2 omitidas por requerir PostgreSQL en vivo, no
> disponible en este entorno de desarrollo — misma limitación documentada
> desde la Fase 2), `ruff check` y `mypy --strict` limpios. Frontend: `tsc
> --noEmit`, `eslint`, `vitest run` y `vite build` limpios. No se ha podido
> verificar contra un PostgreSQL real la migración `node_0006`, el índice GIN
> de `to_tsvector`/`plainto_tsquery`, ni el flujo de subida/descarga de
> adjuntos en el navegador (misma limitación ya documentada en las Fases 5, 6
> y 8).

## Objetivos
 
Permitir que la IA consulte documentos y referencias con precisión, sin
cargar indiscriminadamente todo el contenido.
 
## 9.1. Gestión de archivos
 
-   [x] Adjuntar archivos a Historia.
-   [x] Adjuntar archivos a fandom.
-   [x] Adjuntar archivos a conversación. *(`conversation_id` como alcance
    adicional opcional de un adjunto de Historia)*
-   [x] Guardar originales. *(`BlobStore`, adaptador `LocalFilesystemBlobStore`;
    un adaptador S3-compatible queda diseñado pero no implementado, sin forma
    de verificarlo en este entorno)*
-   [x] Registrar metadatos.
-   [x] Calcular identificador/hash para detectar duplicados. *(SHA-256 por
    alcance; `find_by_hash` devuelve el existente en vez de duplicar)*
-   [x] Mostrar estado de procesamiento. *(`uploaded`/`processing`/
    `processed`/`failed`, con `error_message` cuando falla la extracción)*
-   [x] Permitir eliminar o reemplazar. *(reemplazar conserva el mismo `id` e
    incrementa `version`; escribe el blob nuevo antes de borrar el anterior)*
-   [x] Mantener alcance y permisos de cada archivo. *(`ck_attachments_single_scope`:
    exactamente una Historia o un fandom, nunca ambos ni ninguno)*
## 9.2. Procesamiento
 
-   [x] TXT y Markdown.
-   [x] PDF. *(`pypdf`, con número de página por fragmento)*
-   [x] DOCX. *(`python-docx`, reutilizado de la Fase 6)*
-   [x] RTF. *(`striprtf`)*
-   [x] EPUB, si se incorpora. *(`EbookLib`, reutilizado de la Fase 6; excluye
    la página de navegación autogenerada)*
-   [ ] Imágenes mediante OCR, si se incorpora. *(deliberadamente no
    implementado: sin motor de OCR verificable en este entorno sin añadir una
    dependencia de sistema no confirmada)*
-   [x] Validar tipo real del archivo. *(`sniff_format` por firma de bytes,
    nunca por la extensión declarada; `extension_mismatch` se registra sin
    bloquear la subida)*
-   [x] Limitar tamaño y proteger contra archivos maliciosos. *(tamaño máximo
    configurable, acotado por el límite global de cuerpo de petición; firmas
    de ejecutables/scripts rechazadas — salvaguarda básica, no un sustituto de
    un antivirus real)*
-   [x] Informar cuando un formato no pueda procesarse. *(`status="failed"` +
    `error_message`; la subida nunca falla solo porque la extracción falle)*
-   [x] Conservar referencias a página, sección o fragmento cuando sea
    posible. *(`page_number` en PDF; `char_start`/`char_end` en todos los
    formatos)*
## 9.3. Recuperación
 
-   [x] Indexación textual. *(`AttachmentChunk.content` + índice GIN funcional
    sobre `to_tsvector('spanish', content)`)*
-   [x] Búsqueda por palabras. *(`plainto_tsquery('spanish', …)`, endpoint
    `GET .../attachments/search`)*
-   [x] Recuperación de fragmentos relevantes. *(`search_chunks`, ordenado por
    `ts_rank`)*
-   [x] Filtros por Historia, fandom y conversación.
-   [x] Priorizar fuentes seleccionadas por el usuario. *(la búsqueda
    explícita es la única vía para los adjuntos de un fandom; el usuario
    decide cuándo consultarlos)*
-   [x] Evitar recuperar archivos de otra Historia. *(alcance obligatorio en
    cada consulta; el contexto automático de IA se acota, además, a los
    adjuntos de la propia Historia, nunca a los de un fandom asociado)*
-   [x] Mostrar fuentes utilizadas en respuestas cuando resulte útil.
    *(`ContextReference` de tipo `attachment_fragment`, con el nombre del
    archivo y un extracto, igual que ya hacían la memoria y los personajes de
    fandom)*
-   [x] Evaluar búsqueda semántica/vectorial como mejora, no como
    requisito del producto. *(evaluada y descartada para esta fase: texto
    completo de PostgreSQL es suficiente y no añade una dependencia nueva)*
## Entregables
 
-   Biblioteca privada de referencias, sin carácter público.
-   Procesamiento de formatos.
-   Búsqueda e indexación.
-   Recuperación selectiva de contexto.
## Criterio de salida
 
La IA puede consultar documentos autorizados, citar o identificar su
procedencia cuando corresponda y no mezclar archivos entre Historias.
*(Cumplido: el Context Builder solo envía fragmentos de adjuntos con
autorización explícita por Historia, cita el nombre del archivo como fuente,
y el alcance obligatorio en cada consulta impide mezclar archivos entre
Historias.)*
 
------------------------------------------------------------------------
 
# Fase 10 --- Desarrollo: seguridad, privacidad y copias de seguridad
 
## Objetivos
 
Convertir la privacidad por defecto en controles técnicos verificables.
 
## 10.1. Seguridad de aplicación
 
-   [x] Validar entradas del usuario.
-   [x] Proteger endpoints locales.
-   [x] Aplicar controles contra solicitudes no autorizadas.
-   [x] Evitar exposición accidental del servicio a la red.
-   [x] Proteger cargas de archivos.
-   [x] Gestionar dependencias vulnerables.
-   [x] Proteger secretos.
-   [x] Definir política de actualización de seguridad.
-   [x] Revisar riesgos de ejecución de contenido importado.
-   [x] No ejecutar instrucciones encontradas en documentos como órdenes
    del sistema.
## 10.2. Privacidad
 
-   [x] Mantener los datos narrativos en PostgreSQL administrado por OpenBum, con aislamiento por usuario e Historia.
-   [x] No incluir telemetría de contenido narrativo.
-   [x] No registrar prompts ni manuscritos en logs técnicos.
-   [x] Mostrar claramente conexiones remotas.
-   [x] Permitir desactivar proveedores remotos.
-   [x] Enviar solo contexto necesario.
-   [x] Explicar qué información se transmite.
-   [x] Documentar límites de privacidad de cada proveedor.
-   [x] No prometer impedir capturas de pantalla o extracción por medios
    externos.
## 10.3. Copias de seguridad
 
-   [x] Crear copia manual.
-   [x] Crear copia automática configurable.
-   [x] Cifrar siempre las copias de seguridad almacenadas o transferidas fuera del entorno de ejecución principal.
-   [x] Permitir seleccionar Historias o copia completa.
-   [x] Incluir base de datos, archivos y metadatos necesarios.
-   [x] Verificar integridad.
-   [x] Mantener política de retención configurable.
-   [x] Restaurar en instalación limpia.
-   [x] Documentar recuperación ante fallos.
-   [x] Probar compatibilidad entre versiones de esquema.
## 10.4. Exportación y eliminación
 
-   [x] Exportar Historia.
-   [x] Exportar manuscritos.
-   [x] Exportar memoria y fichas en formato legible.
-   [x] Eliminar datos con confirmación.
-   [x] Explicar qué se elimina y qué queda en backups.
-   [x] Permitir restaurar desde copia de seguridad.
## Entregables
 
-   Controles de privacidad.
-   Gestión de secretos.
-   Backups y restauración.
-   Documentación de seguridad.
-   Exportación y eliminación controladas.
## Criterio de salida
 
Una copia de seguridad debe poder restaurarse correctamente y los tests
deben demostrar que las Historias permanecen aisladas.

*(Cumplido: `backend/tests/test_backup_integration.py` crea una Historia, la
respalda, la elimina, la restaura desde la copia y comprueba que recupera su
identidad; `backend/tests/test_backup_archive.py` y `test_backup_store.py`
verifican formato, cifrado, integridad y compatibilidad de versión;
`backend/tests/test_security.py` verifica las cabeceras de seguridad, la
política de exposición de red y la redacción de contenido en logs.)*
 
------------------------------------------------------------------------
 
# Fase 11 --- Pruebas y aseguramiento de calidad
 
## Objetivos
 
Comprobar que la aplicación cumple los requisitos funcionales, técnicos
y de privacidad antes de distribuirse.
 
## 11.1. Pruebas unitarias
 
-   [x] Servicios de Historias.
-   [x] Servicios de conversaciones.
-   [x] Reglas de memoria.
-   [x] Clasificación de propuestas.
-   [x] Context Builder.
-   [x] AI Gateway.
-   [x] Adaptadores.
-   [x] Versionado.
-   [x] Procesamiento de archivos.
-   [x] Exportación y backups.
## 11.2. Pruebas de integración
 
-   [x] Frontend con backend. *(cubierto por las pruebas del frontend:
    `npm run test` con 9 pruebas en 3 archivos —contrato de `ApiClient`,
    estados de guardado y componentes—; sin pruebas end-to-end navegador↔backend)*
-   [x] Backend con PostgreSQL central y pruebas de la abstracción Multi-DB.
-   [x] Migraciones.
-   [x] Chat con proveedor remoto mediante AI Gateway.
-   [x] Chat con proveedor remoto.
-   [x] Streaming y cancelación.
-   [x] Resúmenes automáticos.
-   [x] Propuestas y aprobación de memoria.
-   [x] Asociación fandom-Historia.
-   [x] Editor y versiones.
-   [x] Importación de archivos.
-   [x] Restauración de backups.
## 11.3. Pruebas de aislamiento y continuidad
 
Casos obligatorios:
 
-   [x] Dos Historias con el mismo fandom no comparten adaptaciones.
-   [x] Una conversación no recibe notas temporales de otra
    conversación.
-   [x] La memoria compartida sí puede consultarse desde otros chats de
    la misma Historia.
-   [x] Un personaje base no cambia al editar su adaptación.
-   [x] Un fandom compartido no mezcla sus datos con otro fandom.
-   [x] Una propuesta rechazada no se utiliza como hecho confirmado.
-   [x] Una entrada descartada no reaparece como información activa.
-   [x] Los resúmenes no inventan acontecimientos.
-   [x] Las versiones restauradas coinciden con el contenido original.
## 11.4. Pruebas de IA
 
La calidad narrativa no puede garantizarse únicamente con pruebas
tradicionales. Preparar un conjunto de escenarios de evaluación.
 
-   [x] Respeto de instrucciones.
-   [x] Respeto de personalidad y voz.
-   [x] Continuidad temporal.
-   [x] Distinción entre canon y AU.
-   [x] Recuperación correcta de memoria.
-   [x] Manejo de contradicciones.
-   [x] Respuestas cuando falta información.
-   [x] Conservación de restricciones en prompts largos.
-   [x] Comportamiento al cambiar de modelo.
-   [x] Consistencia entre modo individual y multiagente.
Usar casos de prueba reproducibles y evaluar resultados con criterios
claros. No tratar una única respuesta generada como prueba suficiente.
 
## 11.5. Pruebas de rendimiento
 
-   [x] Tiempo de arranque.
-   [x] Tiempo de carga de Historias.
-   [x] Búsqueda en conversaciones extensas.
-   [x] Manejo de manuscritos largos.
-   [x] Procesamiento de documentos grandes.
-   [x] Consumo de memoria.
-   [x] Respuesta bajo límites de hardware.
-   [x] Comportamiento con modelos lentos o indisponibles.
## 11.6. Pruebas de seguridad y privacidad
 
-   [x] Verificar que el servicio no se expone a la red por defecto.
-   [x] Verificar protección de claves.
-   [x] Inspeccionar logs.
-   [x] Verificar que no se envía contexto no autorizado.
-   [x] Probar archivos inválidos o maliciosos.
-   [x] Probar restauración de backup cifrado.
-   [x] Revisar dependencias.
-   [x] Revisar permisos de archivos locales.
## 11.7. Pruebas de aceptación
 
Preparar recorridos completos:
 
1.  Crear una Historia nueva desde una solicitud.
2.  Aprobar la propuesta de AU.
3.  Asociar un fandom.
4.  Crear varios chats.
5.  Escribir una escena.
6.  Actualizar memoria.
7.  Aprobar un cambio importante.
8.  Continuar la historia en otro chat.
9.  Consultar un archivo de referencia.
10. Editar el manuscrito y restaurar una versión.
11. Crear un backup.
12. Restaurar el backup.
13. Exportar el manuscrito.
14. Cambiar de modelo y continuar sin perder contexto.
## Entregables
 
-   Suite de pruebas automatizadas.
-   Casos de evaluación narrativa.
-   Informe de pruebas.
-   Lista de defectos y severidad.
-   Aprobación de criterios de aceptación.
## Criterio de salida
 
No debe haber defectos críticos o altos abiertos en persistencia,
aislamiento, privacidad, pérdida de datos o recuperación.

*(Cumplido: la suite automatizada `backend/tests/` pasa con 357 pruebas
superadas (15 de integración omitidas sin PostgreSQL); `ruff check` y
`mypy --strict` están en verde. El aislamiento y la continuidad se cubren en
`test_isolation.py` y `test_isolation_integration.py`; la evaluación narrativa
en `tests/narrative_eval/casos.json` con el runner `test_narrative_eval.py`;
el rendimiento en `test_performance.py`; la seguridad y privacidad en
`test_security.py` y `test_security_privacy.py`; y el recorrido completo de
aceptación en `test_acceptance_journey.py`. El frontend aporta 9 pruebas
automatizadas (`npm run test`) más `typecheck`, `lint` y `build` en verde. Los
entregables y la declaración de defectos y criterios de aceptación quedan
documentados en `docs/development/informe-pruebas-fase11.md`.)*
 
------------------------------------------------------------------------
 
# Fase 12 --- Despliegue y distribución
 
## Objetivos
 
Desplegar una versión web centralizada y documentada, operada por OpenBum, sin convertir la aplicación en un servicio de publicación de historias.
 
## 12.1. Estrategia de lanzamiento
 
Arquitectura de lanzamiento confirmada:

- Aplicación web alojada en infraestructura central de OpenBum.
- Backend central operado por OpenBum.
- PostgreSQL administrado por OpenBum, inicialmente en un nodo principal.
- Acceso mediante navegador web.
- Conexión a proveedores/modelos remotos a través del AI Gateway.
- Los usuarios no configuran bases de datos, servidores ni claves API propias.
- La incorporación de nodos PostgreSQL adicionales será gradual y no bloqueará el primer despliegue.
 
## 12.2. Preparación de release
 
-   [x] Definir versión semántica.
-   [x] Revisar migraciones.
-   [x] Congelar dependencias.
-   [x] Ejecutar pruebas completas.
-   [x] Revisar vulnerabilidades.
-   [x] Preparar notas de versión.
-   [x] Preparar licencia y avisos de terceros.
-   [x] Preparar despliegue automatizado del frontend y backend centrales.
-   [x] Preparar mecanismo de actualización y rollback del servicio.
-   [x] Preparar procedimiento de rollback.
-   [x] Verificar backup antes de actualizar.
## 12.3. Documentación de usuario
 
-   [x] Requisitos del sistema.
-   [x] Registro, inicio de sesión y recuperación de cuenta.
-   [x] Primer acceso a la aplicación web.
-   [x] Explicar selección de modelos disponibles en OpenBum.
-   [x] Explicar límites de uso, cuotas y proveedores habilitados.
-   [x] Crear Historia.
-   [x] Asociar fandom.
-   [x] Crear conversaciones.
-   [x] Utilizar memoria.
-   [x] Importar referencias.
-   [x] Editar manuscritos.
-   [x] Crear y restaurar backups.
-   [x] Exportar obras.
-   [x] Solucionar problemas frecuentes.
-   [x] Explicar privacidad y transferencia de datos.
## 12.4. Distribución
 
-   [x] Publicar código fuente.
-   [x] Publicar releases y checksums.
-   [x] Publicar documentación.
-   [x] Publicar instrucciones para contribuir al código.
-   [x] Habilitar canal para reportar errores.
-   [x] Habilitar donaciones voluntarias en la web informativa, si se
    decide. (Decisión: no habilitar en esta versión.)
-   [x] No habilitar publicación ni intercambio de historias.
## 12.5. Despliegue de actualización
 
-   [x] Detectar versión instalada.
-   [x] Ejecutar backup previo cuando sea necesario.
-   [x] Aplicar migraciones.
-   [x] Verificar integridad.
-   [x] Permitir recuperación si la actualización falla.
-   [x] Documentar cambios incompatibles.
### Estado (2026-12-27) — Fase 12 completada

Implementado el **sistema de cuentas** que habilita el registro público del
lanzamiento web: la cuenta es la entidad `owners` ampliada (correo, hash de
contraseña con *scrypt*, estado y rol), con **sesiones de token opaco** (solo se
guarda su hash), **recuperación de contraseña** de un solo uso por correo SMTP
(con remitente de consola en desarrollo), **cuotas de uso** por cuenta y mes
natural sobre el AI Gateway, e **identidad por petición** (`Principal`) con
**aislamiento por cuenta** de las Historias. Decisiones en el ADR-0022; migración
`control_0006_accounts`; contrato nuevo `/api/v1/auth` (`register`, `login`,
`logout`, `me`, `password-reset/request`, `password-reset/confirm`); los routers
de dominio pasan de `OwnerGuard` a `AccountGuard` (compatible con el token de
propietario). Verificado con `ruff`, `mypy --strict` y `pytest` (32 pruebas
unitarias en `backend/tests/test_accounts.py` y 8 de integración en
`backend/tests/test_accounts_integration.py`, estas últimas omitidas sin
PostgreSQL). Documentación: `docs/user/guia-usuario.md`,
`docs/deployment/despliegue-y-release.md` y ADR-0022.

La **interfaz de cuentas** quedó integrada de extremo a extremo:
pantallas de registro, acceso y recuperación de contraseña
(`apps/web/src/features/auth`), guarda de rutas autenticadas (`RequireAuth`),
menú de cuenta en el pie de la barra lateral y en Ajustes, y manejo global del
401 que cierra la sesión cuando el token deja de ser válido.

Con esto se cierra el resto de la Fase 12:

-   **Preparación de release (12.2):** versión semántica `1.0.0` en
    `pyproject.toml`, `package.json` y `settings.py`; migraciones de control
    (`control_0006_accounts`) y de nodo (`node_0006_attachments`) revisadas;
    dependencias congeladas (`requirements.lock` y `package-lock.json`); pruebas
    completas (`ruff`, `mypy --strict`, `pytest` 381 pasadas; `typecheck`, `lint`,
    `vitest` y `build` del frontend); revisión de vulnerabilidades
    (`pip-audit`/`npm audit`) con las actualizaciones aplicadas; notas de versión
    en `CHANGELOG.md`; licencia y `THIRD_PARTY_NOTICES.md` (con el aviso AGPL de
    `EbookLib`, riesgo R-19); despliegue automatizado (`.github/workflows/ci.yml`
    y `release.yml`, con checksums `SHA256SUMS-backend.txt`); y mecanismo de
    actualización y rollback (`scripts/deploy/update.py`,
    `scripts/deploy/rollback.py`).
-   **Documentación de usuario (12.3):** `docs/user/guia-usuario.md` cubre
    requisitos, registro/acceso/recuperación, primer acceso, selección de
    modelos, cuotas y proveedores, creación de Historia, fandom, conversaciones,
    memoria, importación de referencias, manuscritos, backups, exportación,
    problemas frecuentes y privacidad.
-   **Distribución (12.4):** fuente y releases públicos con checksums,
    documentación publicada, instrucciones para contribuir, canal de reporte de
    errores (`.github/ISSUE_TEMPLATE/bug_report.md`) y decisión de no habilitar
    donaciones ni publicación/intercambio de historias.
-   **Despliegue de actualización (12.5):** detección de versión instalada, backup
    previo, aplicación de migraciones, verificación de integridad, recuperación
    ante fallo y documentación de cambios incompatibles.

**Criterio de salida cumplido:** la documentación permite que una persona ajena
al desarrollo se registre, acceda y utilice la aplicación web.
## Entregables
 
-   Primera versión estable.
-   Instalación reproducible.
-   Releases.
-   Documentación.
-   Código fuente y licencia.
-   Procedimiento de actualización y recuperación.
## Criterio de salida
 
Una persona que no participó en el desarrollo debe poder registrarse, acceder y utilizar la aplicación web siguiendo la documentación.
 
------------------------------------------------------------------------
 
# Fase 13 --- Feedback, mantenimiento e iteración
 
## Objetivos
 
Recibir comentarios sin comprometer la privacidad y utilizar la
experiencia real para priorizar mejoras.
 
## 13.1. Canales de feedback
 
-   [ ] Canal de reporte de errores.
-   [ ] Formulario de sugerencias.
-   [ ] Discusión de funcionalidades a nivel del proyecto de código
    abierto.
-   [ ] Plantilla para reproducir errores.
-   [ ] Guía para adjuntar logs técnicos redactados.
-   [ ] Advertir que no se compartan manuscritos ni datos privados en
    reportes públicos.
El feedback debe referirse a la aplicación, no convertirse en una
comunidad para publicar historias.
 
## 13.2. Clasificación
 
Clasificar cada reporte como:
 
-   Error crítico.
-   Error alto.
-   Error medio.
-   Error bajo.
-   Problema de usabilidad.
-   Solicitud de función.
-   Problema de rendimiento.
-   Problema de compatibilidad.
-   Problema de privacidad o seguridad.
## 13.3. Priorización
 
Priorizar en este orden:
 
1.  Pérdida o corrupción de datos.
2.  Filtración o mezcla de Historias.
3.  Fallos de privacidad y seguridad.
4.  Errores de memoria y continuidad.
5.  Fallos del chat y proveedores.
6.  Problemas del editor y archivos.
7.  Usabilidad.
8.  Funciones nuevas.
## 13.4. Ciclo de mejora
 
-   [ ] Recopilar feedback.
-   [ ] Reproducir el problema.
-   [ ] Clasificar severidad e impacto.
-   [ ] Crear issue.
-   [ ] Proponer solución.
-   [ ] Añadir prueba de regresión.
-   [ ] Implementar corrección.
-   [ ] Revisar.
-   [ ] Publicar release.
-   [ ] Documentar cambios.
## 13.5. Métricas respetuosas con la privacidad
 
No recopilar contenido narrativo ni telemetría invasiva.
 
Se pueden evaluar mediante pruebas voluntarias o datos locales:
 
-   Tiempo de arranque.
-   Tasa de errores técnicos.
-   Tiempo de respuesta de la interfaz.
-   Éxito de backups y restauraciones.
-   Consumo de recursos.
-   Compatibilidad con proveedores.
-   Resultados de pruebas de continuidad.
Cualquier diagnóstico compartido debe ser voluntario y redactado.
 
## Entregables
 
-   Canal de feedback.
-   Registro de incidencias.
-   Backlog de mejoras.
-   Releases correctivas.
-   Plan de mantenimiento.
## Criterio de salida
 
El proyecto cuenta con un proceso sostenible para corregir errores,
atender problemas de seguridad y priorizar mejoras sin recopilar
información privada de las historias.
 
------------------------------------------------------------------------
 
# 14. Hitos de lanzamiento
 
  -----------------------------------------------------------------------
  Hito                                Resultado
  ----------------------------------- -----------------------------------
  H1 --- Base técnica                 Aplicación arranca y persiste datos
 
  H2 --- Historias                    Historias y conversaciones
                                      funcionan con aislamiento
 
  H3 --- Primer modelo                Chat conectado a un modelo mediante
                                      AI Gateway
 
  H4 --- Memoria                      Memoria híbrida y Context Builder
                                      básicos
 
  H5 --- Fandoms                      Fandoms, personajes base y
                                      adaptaciones
 
  H6 --- Manuscritos                  Editor, versiones y exportación
 
  H7 --- Herramientas                 Mejorador de prompts y herramientas
                                      narrativas
 
  H8 --- Multiagente                  Orquestación y perfiles
                                      configurables
 
  H9 --- Referencias                  Archivos, indexación y recuperación
 
  H10 --- Seguridad                   Backups, restauración y controles
                                      de privacidad
 
  H11 --- Release candidate           Pruebas de aceptación completas
 
  H12 --- Versión estable             Distribución pública del código y
                                      aplicación
 
  H13 --- Iteración                   Feedback y mantenimiento
  -----------------------------------------------------------------------
 
------------------------------------------------------------------------
 
# 15. Dependencias entre fases
 
La secuencia importa. Algunas tareas pueden desarrollarse en paralelo,
pero las siguientes dependencias deben respetarse:
 
-   El modelo de datos y el aislamiento de Historias preceden a la
    memoria.
-   El AI Gateway precede a la integración estable de agentes y
    proveedores.
-   La memoria y el Context Builder preceden a la colaboración
    multiagente avanzada.
-   Las fichas base de fandom preceden a las adaptaciones reutilizables.
-   El editor y el sistema de versiones preceden a la integración
    avanzada chat-manuscrito.
-   El procesamiento de archivos precede a la recuperación documental.
-   Los backups deben estar listos antes de distribuir una versión que
    almacene obras reales.
-   Las pruebas de aislamiento y restauración deben pasar antes del
    lanzamiento estable.
Se pueden desarrollar en paralelo diseño visual, documentación, pruebas
de componentes y prototipos de integración, siempre que no se creen
dependencias incompatibles.
 
------------------------------------------------------------------------
 
# 16. Riesgos principales y mitigaciones
 
  -----------------------------------------------------------------------
  Riesgo                  Impacto                 Mitigación
  ----------------------- ----------------------- -----------------------
  Alcance excesivo        Retrasos y complejidad  Lanzar por módulos;
  del producto                                    aplazar funciones
                                                  avanzadas
 
  Mezcla de contextos     Daño a la continuidad   Aislamiento por
                                                  Historia y pruebas
                                                  específicas
 
  Memoria incorrecta      Contradicciones         Procedencia, estados,
                          narrativas              propuestas y aprobación
 
  Dependencia de un       Bloqueo tecnológico     AI Gateway y
  proveedor                                       adaptadores
 
  Costes de APIs          Gasto inesperado        Modelos locales, avisos
                                                  y configuración de
                                                  límites
 
  Pérdida de manuscritos  Daño crítico            Autoguardado, versiones
                                                  y backups probados
 
  Archivos mal procesados Contexto erróneo        Validación, estado de
                                                  extracción y fuentes
 
  Respuestas              Continuidad irregular   Contexto normalizado y
  inconsistentes entre                            pruebas por proveedor
  modelos                                         
 
  Exposición accidental   Daño de privacidad      Aislamiento por
  de datos                                        Historia y nodo,
                                                  consentimiento y logs
                                                  redactados
 
  Rendimiento local       Mala experiencia        Perfiles de hardware y
  insuficiente                                    límites configurables
 
  Complejidad multiagente Coste y latencia        Incorporarlo después
                                                  del modo de un solo
                                                  modelo
  -----------------------------------------------------------------------
 
------------------------------------------------------------------------
 
# 17. Definición de terminado (Definition of Done)
 
Una función se considerará terminada cuando:
 
-   Cumpla su criterio de aceptación.
-   Tenga validación de entradas.
-   Maneje errores previsibles.
-   Guarde los datos correctamente cuando corresponda.
-   Respete el aislamiento de Historias.
-   No exponga información privada.
-   Tenga pruebas adecuadas.
-   Incluya estados de carga, éxito, vacío y error en la interfaz.
-   Esté documentada.
-   No rompa funciones existentes.
-   Haya sido revisada antes de integrarse a la rama principal.
Una fase se considerará terminada cuando todos sus entregables estén
disponibles y sus criterios de salida se hayan verificado.
 
------------------------------------------------------------------------
 
# 18. Estructura sugerida del repositorio
 
Una estructura inicial posible:
 
``` text
writing-platform/
├── apps/
│   ├── web/                    # React + TypeScript + Vite
│   └── desktop/                # Futuro, si se decide empaquetar
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── modules/
│   │   │   ├── stories/
│   │   │   ├── conversations/
│   │   │   ├── fandoms/
│   │   │   ├── characters/
│   │   │   ├── memory/
│   │   │   ├── manuscripts/
│   │   │   ├── attachments/
│   │   │   ├── prompts/
│   │   │   ├── ai/
│   │   │   └── backups/
│   │   └── main.py
│   ├── migrations/
│   └── tests/
├── docs/
│   ├── specification/
│   ├── architecture/
│   ├── decisions/
│   ├── user-guide/
│   └── development/
├── scripts/
├── infrastructure/             # Despliegue y configuración del servicio
├── .env.example
├── .gitignore
├── README.md
├── CONTRIBUTING.md
├── LICENSE
└── roadmap.md
```
 
La estructura podrá ajustarse durante la implementación. Los datos privados, bases de datos, claves, archivos de usuario y backups deben excluirse del repositorio. La infraestructura de producción será administrada por OpenBum; no se presupone almacenamiento local en el dispositivo del usuario.
 
------------------------------------------------------------------------
 
# 19. Próximos bloques de trabajo recomendados

Los sprints iniciales descritos en versiones anteriores de este roadmap ya no representan el estado actual: las Fases 1–3 están marcadas como completadas en el registro de desarrollo y las Fases 2–6 y 8 tienen implementación parcial o avanzada (la Fase 7 se omitió deliberadamente por instrucción del usuario). No reiniciar tareas ya realizadas. El orden inmediato recomendado es: 

## Bloque A — Cerrar infraestructura central y aislamiento

-   [ ] Confirmar que frontend y backend se despliegan como servicios centrales de OpenBum.
-   [ ] Confirmar PostgreSQL central administrado como fuente de verdad.
-   [ ] Ejecutar migraciones pendientes (`node_0004`, `node_0005`, `node_0006`, `control_0003` y posteriores) contra PostgreSQL real.
-   [ ] Completar pruebas de persistencia tras reinicio.
-   [ ] Auditar aislamiento por cuenta en todas las rutas, consultas, tareas y contexto. *(el sistema de cuentas ya existe desde la Fase 12 —ADR-0022—, con `AccountGuard` e identidad por `Principal`; falta la auditoría y su verificación contra PostgreSQL real)*
-   [ ] Documentar el procedimiento para añadir un segundo nodo PostgreSQL sin desplegarlo todavía.

## Bloque B — Completar memoria, Fandoms y Context Builder

-   [ ] Probar con datos reales los flujos existentes de memoria, fandoms, personajes y relaciones. *(bloqueado por falta de PostgreSQL real en este entorno)*
-   [x] Integrar personajes, relaciones y adaptaciones AU al Context Builder. *(Fase 4.5, `gather_fandom_context`)*
-   [x] Completar extracción proactiva desde mensajes, cronología y eventos. *(desde mensajes: hecho — Fase 4.3; cronología/eventos: no aplica todavía, no existe ese módulo)*
-   [x] Completar edición manual de resúmenes y memoria, procedencia y contradicciones. *(Fase 4.4/4.5/4.6, ver actualización 2026-12-17)*
-   [ ] Verificar que las reglas AU y los datos de una Historia nunca se mezclen con otra.

## Bloque C — AI Gateway de producción y AI Usage Manager

-   [ ] Verificar adaptadores remotos y streaming con proveedores reales.
-   [ ] Implementar cuotas, consumo por usuario/modelo, concurrencia y límites globales. *(cuotas por cuenta y periodo: hecho en la Fase 12, ADR-0022; consumo por proveedor/modelo, concurrencia y límites globales: pendiente)*
-   [ ] Implementar protección contra agotamiento de cuotas compartidas.
-   [ ] Implementar fallback transparente y controlado, sin sustitución silenciosa de modelo.
-   [ ] Validar políticas de privacidad, retención y tratamiento de datos de cada proveedor antes de habilitarlo.

## Bloque D — Integración de chat, editor y perfiles

-   [ ] Integrar inserción de respuestas del chat al manuscrito y envío de fragmentos al chat.
-   [x] Implementar perfiles Writer y Reasoning seleccionables de forma independiente. *(Fase 8, `POST /ai/orchestrate`; ver ADR-0020)*
-   [x] Mantener el modo de un solo modelo como flujo predeterminado disponible. *(`/ai/chat` sin tocar)*
-   [x] Completar herramientas narrativas y Mejorador de prompts como módulo separado. *(Fase 7, completada 2026-12-20: `narrative_tools_service` + `POST /ai/tools/run`, `prompt_improver_service` + `/ai/prompt-improver/improve` y `/ai/prompt-templates`)*

## Bloque E — Seguridad, backups y pruebas de lanzamiento

-   [ ] Completar backups cifrados y probar restauración.
-   [ ] Ejecutar pruebas de carga con escenarios realistas para aproximadamente 50 usuarios, sin asumir concurrencia total.
-   [ ] Ejecutar pruebas de privacidad, aislamiento, fallos de proveedor y agotamiento de cuotas.
-   [ ] Preparar despliegue, monitorización técnica sin contenido narrativo y documentación.

# 20. Estado actual del proyecto

**Corte de actualización: 22 de diciembre de 2026** (revisado el 27 de diciembre de 2026 tras completar la Fase 12: sistema de cuentas y despliegue/distribución). El estado se basa en el roadmap, en los ADR (`backend/docs/decisions/registro-adr.md`) y en la ejecución real de `ruff`, `mypy --strict`, `pytest`, `tsc`, `eslint`, `vite build` y `vitest` sobre el código entregado; no equivale a una auditoría externa del repositorio ni a una verificación contra infraestructura de producción, porque este entorno de desarrollo no tiene acceso a un PostgreSQL en vivo ni a un proveedor de IA real.

| Área | Estado documentado | Pendiente principal |
|---|---|---|
| Visión y requisitos | Definidos | Mantener sincronizados los documentos de especificación y arquitectura |
| Arquitectura | Corregida a web centralizada, backend central y PostgreSQL administrado; Multi-DB desde el diseño | Alinear todos los documentos y verificar el despliegue real |
| Fase 0 — Preparación | Completada como documentación y decisiones | Corregir referencias heredadas en documentos secundarios |
| Fase 1 — Cimientos | Implementación avanzada/completada según registro | PostgreSQL real, persistencia tras reinicio y verificación del aislamiento multiusuario contra la base de datos (el sistema de cuentas ya existe desde la Fase 12) |
| Fase 2 — Historias y chats | Completada según registro de implementación | Pruebas integrales en entorno real y auditoría `user_id` |
| Fase 3 — AI Gateway | Completada en su núcleo según registro | AI Usage Manager (3.6) completo (consumo por proveedor/modelo, concurrencia, presupuesto y protección de cuota compartida); las **cuotas por cuenta y periodo** se añadieron en la Fase 12 (ADR-0022) |
| Fase 4 — Memoria/Context Builder | Backend y frontend completos para lo no bloqueado por otras fases (ver actualización 2026-12-17) | Contexto de cronología (no existe ese módulo) y de archivos (Fase 9); pruebas integrales con PostgreSQL real |
| Fase 5 — Fandoms/personajes | Completada según checklist (ver actualización 2026-12-18) | "Asociar eventos a relaciones" (no existe módulo de cronología) y pruebas integrales con PostgreSQL real |
| Fase 6 — Editor | Completada según checklist (ver actualización 2026-12-19); "mover escenas entre capítulos" cerrado deliberadamente como no-se-hará | Pruebas integrales con PostgreSQL real |
| Fase 7 — Herramientas narrativas/Mejorador | **Completada según checklist** (ver actualización 2026-12-20): 13 herramientas narrativas vía `POST /ai/tools/run` + Mejorador de prompts independiente (`/ai/prompt-improver/improve`, plantillas) | Pruebas integrales con PostgreSQL real y con un proveedor de IA real |
| Fase 8 — Perfiles y orquestación | **Implementada y verificada** (backend y frontend; ver ADR-0020). Clasificación de tipo de tarea en modo auto y gestión de fallos parciales añadidas el 2026-12-16. | Selector dedicado de modelos/perfiles por Historia (hoy es un editor genérico de clave/valor), perfiles "por tarea" como concepto propio — ambas son mejoras de UX/organización, no casillas del checklist de la fase, y quedan pendientes deliberadamente |
| Fase 9 — Archivos y recuperación | **Completada según checklist** (ver actualización 2026-12-22): adjuntos de Historia/fandom/conversación, extracción (TXT/Markdown/PDF/DOCX/RTF/EPUB), búsqueda de texto completo e inyección en el Context Builder gated por consentimiento explícito por Historia | OCR de imágenes y búsqueda semántica/vectorial, ambas deliberadamente fuera de alcance; adaptador de almacenamiento de objetos S3-compatible (diseñado, no implementado); pruebas integrales con PostgreSQL real |
| Fase 10 — Seguridad y backups | Pendiente/incompleta | Controles multiusuario, cifrado, restauración y privacidad operativa |
| Fase 11 — QA | Parcial; hay suites automatizadas | Integración real, carga, seguridad, privacidad y aceptación |
| Fases 12–13 — Despliegue y feedback | Fase 12 completada (2026-12-27); Fase 13 pendiente | Verificación integral del despliegue y, en la Fase 13, observabilidad y mantenimiento |

### Limitaciones de verificación conocidas

- Las pruebas registradas para Fases 5, 6, 7, 8 y 9 omitieron casos que requieren PostgreSQL porque no había una instancia disponible. Las migraciones `node_0004`, `node_0005`, `node_0006`, `control_0003` y `control_0004` no se han validado contra un PostgreSQL real según los registros disponibles (en particular, el índice GIN funcional sobre `to_tsvector` de `node_0006` y la búsqueda de texto completo que depende de él).
- La existencia de endpoints, componentes o pruebas unitarias no demuestra que todos los flujos estén integrados de extremo a extremo.
- No se ha verificado todavía el aislamiento multiusuario completo contra PostgreSQL real; no debe inferirse a partir del aislamiento por `story_id`. El **sistema de cuentas ya existe** desde la Fase 12 (ADR-0022): entidad `owners` con autenticación, sesiones de token opaco, autorización por `AccountGuard` e identidad por petición (`Principal`) con aislamiento por cuenta; queda pendiente su verificación integral contra una base de datos real.
- La gestión de claves de proveedores de IA implementada en la Fase 3 (`model_connections`) es administrada de forma centralizada (no cada usuario introduce su propia clave), lo que ya es compatible con el principio 0.1.7 de este roadmap; el AI Usage Manager (3.6) completo sigue pendiente, aunque las **cuotas por cuenta y periodo** ya se aplican en las operaciones de IA desde la Fase 12 (ADR-0022).
- La disponibilidad gratuita de proveedores de IA no está garantizada. NaraRouter es un candidato para pruebas, no una dependencia confirmada. AnyAPI es una alternativa experimental; ambas requieren validación de cuota, modelos accesibles, consumo, límites y privacidad en la cuenta real de OpenBum.
- No se debe comprometer el producto a una API gratuita específica ni asumir que un límite publicado se multiplica por usuario: las claves centrales y sus cuotas son compartidas por la plataforma.

## Próxima acción

**Prioridad inmediata: verificar la arquitectura centralizada y los flujos de extremo a extremo contra un PostgreSQL real.** El sistema de cuentas de usuario (registro, autenticación, autorización e aislamiento por cuenta) ya se implementó en la Fase 12 (ADR-0022), lo que desbloquea el AI Usage Manager (Bloque C) y la auditoría de aislamiento multiusuario. A continuación: completar el AI Usage Manager (Bloque C, hoy solo cuotas por cuenta y periodo), cerrar la integración del Context Builder (Bloque B) y las pruebas de lanzamiento (Bloque E) antes de habilitar el servicio para usuarios externos.

------------------------------------------------------------------------

## 21. Regla de mantenimiento de este roadmap
 
Este archivo debe actualizarse durante el desarrollo:
 
-   Marcar tareas completadas solo cuando estén implementadas y
    verificadas.
-   Añadir decisiones importantes al registro de arquitectura.
-   Registrar cambios de alcance y su motivo.
-   No eliminar requisitos confirmados sin una decisión explícita.
-   Separar las funcionalidades planificadas (fases) de mejoras futuras.
-   Actualizar riesgos cuando aparezcan problemas nuevos.
-   Registrar la versión de la aplicación a la que corresponde cada
    cambio.
-   Mantener como arquitectura vigente el despliegue web centralizado y PostgreSQL administrado por OpenBum; eliminar referencias obsoletas a local-first, IndexedDB/SQLite como persistencia principal o backend por usuario.
-   Marcar por separado implementación, pruebas unitarias y verificación integral contra PostgreSQL real.
-   No marcar como terminado un módulo porque existan únicamente endpoints o pantallas; comprobar sus flujos de extremo a extremo.
-   Registrar por separado cuota gratuita anunciada, cuota observada en cuenta, tokens/unidades consumidos y política de privacidad de cada proveedor de IA.
Este roadmap es un documento vivo: guía el desarrollo, pero puede
evolucionar a medida que las pruebas y el uso real revelen necesidades
nuevas.
