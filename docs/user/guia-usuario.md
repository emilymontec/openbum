# Guía de usuario

**Documento:** `docs/user/guia-usuario.md`
**Versión:** 1.1
**Fase:** 12 — Despliegue y distribución (12.3, guía de usuario)

Esta guía explica cómo usar OpenBum desde el navegador: crear una cuenta, iniciar
sesión, recuperar el acceso, entender los límites de uso y, sobre todo, **usar la
aplicación de principio a fin**: crear Historias, asociar fandoms, conversar con
la IA, trabajar la memoria, importar referencias, escribir el manuscrito, hacer
copias de seguridad y exportar tus obras. Está pensada para una persona que **no
participó en el desarrollo**.

---

## 1. Requisitos

- Un navegador web actualizado (Chrome, Edge, Firefox o Safari).
- Conexión a Internet.
- Una dirección de correo electrónico válida (para la cuenta y la recuperación).

No hace falta instalar nada ni configurar bases de datos, servidores o claves de
API: la aplicación se opera en la infraestructura de OpenBum (Fase 12.1).

## 2. Crear una cuenta (registro)

1. Abre la dirección de la aplicación en el navegador.
2. Elige **Crear cuenta**.
3. Introduce tu correo electrónico y una contraseña.
4. Confirma.

Al crear la cuenta, la sesión se abre automáticamente y entras a la aplicación.

Reglas de la contraseña:

- Longitud mínima: **8 caracteres** (configurable por quien administra el servicio).
- Se guarda siempre cifrada (hash con *scrypt*); nadie, ni el propio servicio,
  puede leerla en claro.

El correo debe ser único: si ya existe una cuenta con esa dirección, el registro
se rechaza.

## 3. Iniciar sesión

1. Elige **Iniciar sesión**.
2. Introduce tu correo y tu contraseña.

Si las credenciales son correctas, recibes una **sesión** (un token opaco) que tu
navegador usa para las siguientes operaciones. La sesión dura **30 días
(configurable)**; pasado ese plazo, o si cierras sesión, hay que volver a
iniciar sesión.

Por seguridad, los mensajes de error de acceso **no distinguen** entre «correo
inexistente» y «contraseña incorrecta»: en ambos casos verás el mismo aviso.

## 4. Tu cuenta y tu sesión

Tu cuenta aparece en dos sitios de la interfaz:

- Al **pie de la barra lateral** (abajo a la izquierda), donde ves tu nombre o
  correo y un botón **Salir**.
- En **Ajustes → Cuenta**, con el detalle completo.

Desde ahí puedes consultar:

- Tu **correo** y **nombre visible**.
- Si la cuenta está **activa**.
- Fecha de **alta** y del **último acceso**.

Para salir, usa **Cerrar sesión** (botón **Salir**): la sesión se revoca de
inmediato y el token deja de ser válido (aunque alguien lo hubiera copiado).

## 5. Recuperar la contraseña

Si olvidaste tu contraseña:

1. En la pantalla de acceso, elige **¿Olvidaste tu contraseña?**.
2. Introduce tu correo.
3. Recibirás un **enlace de recuperación** por correo (caduca en **30 minutos**).
4. Abre el enlace y elige una contraseña nueva.

Detalles de seguridad:

- El enlace es de **un solo uso**: tras usarlo deja de funcionar.
- Por privacidad, la aplicación **siempre** responde igual ante una solicitud de
  recuperación, exista o no la cuenta: no revela si un correo está registrado.
- Si no recibes el correo, revisa la carpeta de *spam* y vuelve a solicitarlo tras
  unos minutos.

## 6. Límites de uso y cuotas

Para mantener el servicio estable, las operaciones que consumen modelos de IA
(por ejemplo, conversar en el chat) pueden estar sujetas a una **cuota por
cuenta y por mes natural** (configurable por quien administra el servicio).

- Si superas la cuota del periodo, las operaciones de IA responden con el error
  **`QUOTA_EXCEEDED`** (HTTP 429) hasta el inicio del siguiente periodo.
- Las operaciones que **no** consumen IA (consultar tus Historias, leer
  manuscritos, exportar, etc.) no están limitadas por esta cuota.
- El resto de la aplicación sigue disponible aunque agotes la cuota de IA.

## 7. Privacidad y transferencia de datos

- Tu contraseña nunca se almacena en claro y tu sesión solo se guarda como un
  *hash* irreversible.
- El contenido narrativo (Historias, conversaciones, manuscritos) pertenece a tu
  cuenta y **no se comparte** con otras cuentas: cada cuenta solo ve sus propias
  Historias.
- Cuando conectas un modelo remoto, el texto solo se envía tras tu autorización
  explícita; los proveedores locales no salen de la infraestructura.

## 8. Recorrido básico de la aplicación

Una vez dentro, las áreas principales de OpenBum son:

1. **Historias.** Crea una Historia (título e idioma) para empezar. Cada Historia
   es independiente y vive en su propio espacio narrativo.
2. **Fandoms.** Asocia personajes y relaciones de referencia a la Historia.
3. **Conversaciones.** Abre conversaciones con el modelo de IA para explorar
   ideas; el **Context Builder** aporta las reglas del AU y la memoria pertinente.
4. **Memoria.** Revisa y aprueba la información narrativa que la IA propone; lo
   aprobado se reutiliza en las siguientes respuestas.
5. **Manuscritos.** Redacta y versiona el texto final con guardado automático y
   puntos de control.
6. **Adjuntos.** Importa documentos de referencia para consultarlos desde el chat.
7. **Backups y exportación.** Genera copias de seguridad y exporta tus obras.

Cada uno de estos pasos se detalla en las secciones siguientes.

## 9. Primer acceso a la aplicación web

Al abrir la dirección de la aplicación **por primera vez**, esto es lo que verás:

- Si tu instalación ya dispone de una sesión activa (o te la han facilitado),
  entras directamente al área de trabajo. Si no, accede con tu cuenta: créala
  (**sección 2**) e inicia sesión (**sección 3**); si olvidaste la contraseña,
  recupérala (**sección 5**).
- A la izquierda aparece la **barra lateral de navegación** con estas secciones,
  que son el mapa de toda la aplicación:

| Sección | Para qué sirve |
| --- | --- |
| **Historias** | Crear y abrir tus universos alternativos. Es la pantalla de inicio. |
| **Fandoms** | Gestionar las fichas base (fandoms, personajes, relaciones). |
| **Detección** | Comprobar el estado del servicio y de los nodos. |
| **Modelos de IA** | Registrar conexiones con proveedores y activar modelos. |
| **Nodos de almacenamiento** | Ver y administrar dónde se guardan los datos narrativos. |
| **Enrutamiento** | Consultar la política de asignación de almacenamiento. |
| **Copias de seguridad** | Crear, verificar y restaurar copias. |
| **Ajustes** | Configuración general de la aplicación. |

- En la cabecera superior verás el estado de la conexión con el servicio: **API
  conectada**, **Comprobando conexión…** o **API no disponible**, además de un
  botón para alternar entre **tema claro y oscuro** (icono de sol/luna).
- Al **pie de la barra lateral** encontrarás el bloque de tu cuenta (nombre o
  correo) y el botón **Salir**; el detalle completo está en **Ajustes → Cuenta**
  (**sección 4**).

**No necesitas configurar nada técnico**: no hay que instalar programas, ni
indicar bases de datos, ni introducir direcciones de servidor. Todo se opera desde
el navegador. Si aparece **API no disponible**, la interfaz sigue a la vista pero
los cambios no se guardarán: espera unos segundos y vuelve a intentarlo.

La primera vez, los listados (Historias, Fandoms, conexiones, copias) aparecerán
vacíos; es lo normal. Los apartados siguientes explican cómo ir creando contenido.

## 10. Elegir y activar los modelos de IA disponibles

Para que la IA pueda generar texto necesitas **al menos una conexión registrada y
un modelo activo**. Todo esto se hace en la sección **Modelos de IA**.

1. Entra en **Modelos de IA** y pulsa **Registrar conexión**.
2. Rellena el formulario:

| Campo | Obligatorio | Notas |
| --- | --- | --- |
| **Nombre** | Sí | Un nombre para reconocer la conexión (p. ej. «Ollama local»). |
| **Proveedor** | Sí | **Compatible con OpenAI (remoto)** u **Ollama (local)**. |
| **URL base** | Sí | Dirección del servicio, p. ej. `http://127.0.0.1:11434`. |
| **Credencial (API key)** | No | Opcional para proveedores locales; se guarda **cifrada** y no se vuelve a mostrar. |
| **Es una conexión local** | — | Marca que los datos no salen del equipo. |
| **Conexión activa** | — | Deja la conexión disponible para el chat. |

3. Guarda la conexión. Aparecerá en la tabla **Conexiones**.
4. En la fila de la conexión, pulsa **Probar conexión** para que OpenBum descubra
   sus modelos. Si la conexión es remota, antes debes otorgar el
   **consentimiento** con **Autorizar envío** (y puedes **Revocar consentimiento**
   en cualquier momento).
5. Baja hasta **Modelos registrados**: los modelos aparecen tras comprobar la
   conexión. Pulsa **Activar** en los que quieras usar. **Solo los modelos
   activos se ofrecen como "modelos seleccionables"** en las conversaciones.
6. Opcional: con **Editar** puedes asignar un **Nombre visible** o indicar la
   **Ventana de contexto** del modelo.

En la misma página, la sección **Perfiles de escritura** permite definir estilos
(tono, punto de vista, ritmo…) reutilizables en la generación.

La tabla **Conexiones** indica, por cada una, su proveedor (**Local**/**Remoto**),
si tiene **Credencial** guardada, si el **Envío remoto** está **Autorizado** o
**Requiere consentimiento**, y su **Estado** (**Activa**/**Desactivada**).

> Recuerda: los proveedores **locales** no sacan tus datos del equipo; a un
> proveedor **remoto** solo se envía el contexto necesario, y nunca sin tu
> autorización.

## 11. Crear una Historia

Cada Historia es un universo alternativo independiente y aislado en tu cuenta.

1. Entra en **Historias** y pulsa **Crear Historia**.
2. Completa el formulario:

| Campo | Obligatorio | Límite / opciones |
| --- | --- | --- |
| **Título** | Sí | Máximo **200 caracteres**. |
| **Descripción** | No | Resumen breve del AU; máximo **5000 caracteres**. |
| **Idioma** | Sí | Español, Inglés, Francés, Alemán o Portugués (por defecto, Español). |
| **Nodo de almacenamiento** | No | Si no eliges uno, se aplica la **política de enrutamiento**; la opción por defecto es **Asignar automáticamente**. |

3. Pulsa **Crear Historia**.

Al crearse verás un aviso confirmando que la Historia se guardó en el nodo
asignado. Aparecerá en el listado **Historias**, donde puedes:

- **Buscar por título** y **filtrar** por estado (Todas / Activas / Archivadas).
- Abrir el detalle con el título o con **Ver detalle**.
- **Archivar**, **Restaurar** o **Eliminar** una Historia.

Dentro del detalle, la Historia se organiza en **pestañas**:

| Pestaña | Contenido |
| --- | --- |
| **Información general** | Estado, versión, fechas, nodo asignado y edición de título/descripción/idioma. |
| **Conversaciones** | Chats con la IA (sección 13). |
| **Fandoms** | Fandoms asociados (sección 12). |
| **Personajes** | Personajes adaptados dentro de la Historia. |
| **Memoria** | Memoria narrativa compartida (sección 14). |
| **Manuscrito** | Editor narrativo del texto final (sección 16). |
| **Archivos y referencias** | Adjuntos de referencia (sección 15). |
| **Ajustes** | Instrucciones generales, preferencias de escritura y configuración de IA. |
| **Datos y privacidad** | Exportar y eliminar la Historia (sección 18). |
| **Actividad reciente** | Últimas conversaciones de la Historia. |

En la cabecera del detalle puedes marcar la Historia como **activa** (**Definir
como activa**) o quitarla (**Quitar como activa**), y **Volver al listado**.

**Nota:** los **Ajustes** de la Historia (pestaña **Ajustes**) reúnen las
**Instrucciones generales** del AU, las **Preferencias de escritura** y la
**Configuración de IA**; esta información es la que el **Context Builder** añade
a las conversaciones.

## 12. Asociar fandoms

Los fandoms son **fichas de referencia base** (fandom, personajes, relaciones) que
viven en el repositorio común y se **asocian** a cada Historia. Se gestionan en la
sección **Fandoms**.

1. Si todavía no existe el fandom, créalo antes: entra en **Fandoms** y pulsa
   **Crear fandom**. El formulario pide **Nombre** (obligatorio, máx. 200
   caracteres), **Descripción** y **Notas**.
2. Abre tu Historia y ve a la pestaña **Fandoms**.
3. Pulsa **Asociar fandom**, elige uno en el desplegable y confirma con
   **Asociar**. Solo aparecen los fandoms **activos** que aún no están asociados.
4. Para desvincularlo, en la fila del fandom pulsa **Desasociar** y confirma.

**Desasociar no borra nada**: el fandom y sus fichas siguen en el repositorio. Los
fandoms asociados aportan personajes y relaciones base que puedes **adaptar** en
la Historia (pestaña **Personajes**) **sin modificar la ficha original**.

## 13. Crear conversaciones

Las conversaciones viven **dentro de cada Historia**, en la pestaña
**Conversaciones**.

1. Abre tu Historia y ve a la pestaña **Conversaciones**.
2. Pulsa **Nueva conversación**.
3. Rellena **Título** (obligatorio, máx. 500 caracteres) y **Propósito o nota**
   (opcional, para recordar para qué sirve) y confirma con **Crear conversación**.
4. En el listado, selecciona la conversación para ver y continuar su historial.
5. Escribe tu mensaje y elige un **Modo de envío**:

| Modo de envío | Qué hace |
| --- | --- |
| **Sin IA (entrada manual)** | Guarda tu propio mensaje. Eliges **Autor** (Usuario / IA / Sistema) y **Estado**. |
| **Modelo único (sin orquestar)** | Elige un modelo y envía; guarda tu mensaje y la respuesta del modelo. |
| **Orquestación automática** | Varios agentes (razonamiento → escritura → revisión) usando el **modelo de escritura**. |
| **Orquestación manual** | Eliges **modelo de escritura**, **de razonamiento** y **de revisión** por separado. |
| **Herramienta narrativa** | Aplica una herramienta concreta (por ejemplo, escritura de escena o reescritura). |

6. Según el modo, el botón cambia: **Añadir mensaje**, **Enviar a la IA**,
   **Orquestar respuesta** o **Aplicar herramienta**. También tienes el
   **Mejorador de prompts** para refinar lo que escribes.
7. En los modos de orquestación puedes marcar **Razonamiento previo** y
   **Revisión de continuidad**.
8. En cada respuesta de la IA puedes: **Insertar en manuscrito** (llevar el texto
   al editor), cambiar su **Estado**, **Editar** el contenido o **Eliminar** el
   mensaje.

Detalles a tener en cuenta:

- Se muestran hasta **200 mensajes** por conversación.
- Si no hay ningún modelo activo, verás un aviso con un enlace a **Modelos de IA**.
- El **Context Builder** aporta a cada respuesta las **reglas del AU** (pestaña
  **Ajustes** de la Historia) y la **memoria pertinente**.
- Gestiona la conversación con **Editar** (cambiar título/propósito),
  **Archivar**/**Restaurar** y **Eliminar**; puedes **buscar** por título y
  **filtrar** por estado (Todas / Activas / Archivadas).
- Dentro del chat, el panel **Memoria y resumen de esta conversación** agrupa las
  notas y el resumen **propios de esa conversación**, separados de la memoria
  compartida de la Historia.

## 14. Utilizar la memoria

La **memoria narrativa** guarda la información que la IA debe respetar en todas
las conversaciones de una Historia. Se gestiona en la pestaña **Memoria** de la
Historia.

1. Abre tu Historia y ve a la pestaña **Memoria**.
2. Pulsa **Añadir a la memoria**.
3. Elige el **Tipo** y escribe el **Contenido** (obligatorio); confirma con
   **Guardar en memoria**.

OpenBum **clasifica** automáticamente cada entrada: si la clasificación propone
un cambio importante, la entrada quedará **pendiente de tu aprobación**;
apruébala, recházala o descártala desde su tarjeta.

**Tipos disponibles:**

| Tipo | Uso |
| --- | --- |
| **Regla del AU** | Reglas del universo alternativo. |
| **Personaje** | Rasgos o datos de un personaje. |
| **Relación** | Vínculos entre personajes. |
| **Acontecimiento** | Hechos que ocurren en la historia. |
| **Hecho confirmado** | Datos dados por ciertos. |
| **Instrucción general** | Indicaciones para la IA. |
| **Nota** | Anotaciones sueltas. |
| **Otro** | Cualquier otra cosa. |

**Estados de una entrada** (útiles para filtrar y ordenar la revisión):

| Estado | Significado |
| --- | --- |
| **Pendientes de aprobación** | La IA la propuso; espera tu decisión. |
| **Canon confirmado** | Verdad establecida del AU. |
| **Estable** | Dato asentado. |
| **Temporal** | Válido solo en un momento concreto. |
| **Contextual** | Válido en cierto contexto. |
| **Hipótesis** | Posibilidad sin confirmar. |
| **Descartado** | Se marcó como no válido. |

Puedes **filtrar por estado y por tipo** y **buscar** dentro de la memoria. Las
acciones de cada entrada incluyen **aprobar**, **rechazar**, **descartar** y
**editar**. **Descartar no borra** la entrada: se marca como descartada y puedes
seguir consultándola.

## 15. Importar referencias (adjuntos)

Las referencias (documentos de consulta) se suben en la pestaña **Archivos y
referencias** de la Historia.

1. Abre tu Historia y ve a la pestaña **Archivos y referencias**.
2. *(Opcional)* Marca la casilla **«Autorizar el envío de fragmentos de adjuntos
   de esta Historia a un proveedor de IA»** si quieres que la IA pueda usar su
   contenido. Sin esta autorización, el asistente **nunca** recibe texto de tus
   adjuntos.
3. Pulsa **Subir adjunto** y elige un archivo. Se admiten documentos **TXT,
   Markdown, PDF, DOCX, RTF y EPUB**.
4. Sigue el **Estado** en la tabla: **Subido** → **Procesando…** →
   **Procesado** (o **Falló la extracción**).
5. Usa el campo **Buscar en el texto extraído de los adjuntos…** para localizar
   fragmentos ya procesados (con su página, si procede).
6. Por cada adjunto: **Descargar**, **Reemplazar** (subir una nueva versión) o
   **Eliminar**.

**Nota:** los adjuntos de los **fandoms** se suben desde la ficha del fandom y no
se envían a la IA por esta vía, solo mediante la búsqueda explícita.

## 16. Editar manuscritos

El manuscrito se redacta en la pestaña **Manuscrito** de la Historia (el **Editor
narrativo**). Se organiza de mayor a menor: **libro → capítulo → escena**.

1. Abre tu Historia y ve a la pestaña **Manuscrito**.
2. *(Opcional)* Pulsa **Nuevo libro** y dale un título para agrupar capítulos.
3. En **Nuevo capítulo…**, escribe un título y pulsa **Añadir**. Con el
   desplegable inferior puedes asignar ese capítulo a un libro (**Sin libro** o un
   libro concreto).
4. Selecciona un capítulo y, en **Nueva escena…**, crea una escena con **Añadir**.
5. Selecciona la escena para escribir en el editor. El contenido **se autoguarda**
   a los pocos segundos.
6. Usa la barra de herramientas: **B** (negrita), **I** (cursiva), **H2**
   (encabezado), **cita** y **lista**.
7. **Guardar versión** crea un punto de control manual. **Historial** muestra las
   versiones y permite **comparar** y **restaurar**.
8. Con texto seleccionado, **Herramientas de IA** aplica acciones sobre él.
9. Cada escena tiene **Notas privadas** (ideas, recordatorios): **nunca se
   exportan ni se envían a la IA**.
10. Puedes **reordenar** capítulos y escenas **arrastrándolos** y **Archivar** un
    capítulo o una escena (se conserva el historial; no se elimina).

Otras utilidades:

- **Buscar dentro del manuscrito de esta Historia…** encuentra escenas por su
  texto.
- Si el navegador se cerró de forma inesperada, al volver a abrir la escena se te
  ofrecerá **Recuperar** o **Descartar** el borrador local guardado.
- Desde una conversación (pestaña **Conversaciones**) puedes usar **Insertar en
  manuscrito** para llevar una respuesta de la IA al editor.

## 17. Crear y restaurar copias de seguridad

Las copias se gestionan en la sección **Copias de seguridad**.

**Crear una copia:**

1. Entra en **Copias de seguridad**.
2. En **Crear copia manual**, elige el **Alcance**: **toda la instalación** o
   **una Historia**. Si eliges una Historia, selecciónala en el desplegable.
3. Marca, si quieres, **«Incluir también memoria y fichas en formato legible
   (Markdown)»**.
4. Pulsa **Crear copia**.

**Copias automáticas (opcional):** en **Política de copias automáticas** puedes
activar **«Crear copias automáticas periódicamente»**, fijar el **Intervalo
(horas)**, cuántas **Copias a conservar** y el **Alcance**, y guardar con
**Guardar política**. Con **Ejecutar copia automática** (arriba) las lanzas a
demanda.

**Verificar y restaurar:**

5. En **Copias recientes** verás cada copia (creación, alcance, estado, tamaño y
   si está **cifrada**).
6. **Verificar** comprueba la integridad de la copia y muestra su manifiesto.
7. **Restaurar** pide confirmación e importa las Historias de la copia. **No
   sobrescribe Historias existentes**: las ya presentes se **omiten**.
8. **Eliminar** borra definitivamente la copia.

**Notas importantes:**

- Las copias se **cifran** con la clave maestra del servidor y se guardan fuera de
  la base de datos narrativa.
- **Ninguna copia incluye credenciales** de proveedores de IA.

## 18. Exportar obras

OpenBum **no publica ni comparte** Historias: todo lo que exportes **se descarga a
tu dispositivo** para uso personal. Puedes exportar desde dos sitios:

**A) El manuscrito** (pestaña **Manuscrito** → **Exportar manuscrito**):

1. Elige el **Formato**:

| Formato | Extensión |
| --- | --- |
| Markdown | `.md` |
| Texto plano | `.txt` |
| Word | `.docx` |
| PDF | `.pdf` |
| EPUB | `.epub` |

2. Elige el **Alcance**: **Historia completa**, **Solo el capítulo seleccionado**
   o **Solo la escena abierta**.
3. Pulsa **Descargar**.

**B) Los datos de la Historia** (pestaña **Datos y privacidad** → **Exportar**):

1. Opcionalmente marca **«Incluir los archivos adjuntos originales (aumenta el
   tamaño del ZIP)»**.
2. Pulsa **Exportar Historia (ZIP)**: descarga un archivo con los datos
   estructurados (JSON) y una versión legible en Markdown de la memoria, los
   personajes y las relaciones.
3. **Exportar manuscrito** descarga el manuscrito directamente desde aquí.

En esta misma pestaña (**Datos y privacidad**) puedes **Eliminar Historia**: se
borran sus datos narrativos y su registro, pero **las copias de seguridad ya
creadas se conservan** y permiten restaurar el contenido.

## 19. Problemas frecuentes

| Síntoma | Qué revisar |
| --- | --- |
| «Correo o contraseña incorrectos» | Comprueba mayúsculas y el correo; prueba a **recuperar la contraseña**. |
| No llega el correo de recuperación | Revisa *spam*; espera unos minutos y vuelve a solicitarlo. El enlace caduca en 30 minutos. |
| La sesión se cerró sola | La sesión caducó (30 días) o se revocó; inicia sesión de nuevo. |
| Las operaciones de IA fallan con «cuota» | Agotaste la cuota del mes; espera al siguiente periodo o contacta con quien administra el servicio. |
| No veo una Historia que esperaba | Verifica que estás en la cuenta que la creó: las Historias están aisladas por cuenta. |
| No puedo generar respuestas de IA | Entra en **Modelos de IA** y comprueba que hay una conexión **activa** y un modelo **Activo** en **Modelos registrados**; si la conexión es remota, autoriza el envío. |
| Un adjunto queda en «Falló la extracción» | Comprueba que el formato está admitido (TXT, Markdown, PDF, DOCX, RTF, EPUB) y vuelve a subirlo o **Reemplazarlo**. |
| «Conflicto de versión» al guardar una escena | La escena cambió en otro lugar; **recarga** la página para ver la versión más reciente antes de seguir escribiendo. |
| No aparecen fandoms al asociar | Solo se ofrecen los fandoms **activos** que aún no están asociados; créalos antes en **Fandoms**. |
| Aparece «API no disponible» | El servicio no responde; espera unos segundos y reintenta. Los cambios no se guardarán hasta recuperar la conexión. |

Para cualquier otro problema, usa el canal de reporte de errores indicado en la
página de la aplicación.
