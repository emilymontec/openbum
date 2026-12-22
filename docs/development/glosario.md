# Glosario

**Documento:** `docs/development/glosario.md`
**Versión:** 1.0
**Fase:** 0 — Preparación

Términos estables del proyecto. Su significado no debe variar entre módulos,
documentación e interfaz.

## Términos narrativos

| Término | Definición |
| --- | --- |
| **Historia** | Unidad principal del producto. Representa un AU/contexto narrativo independiente, con sus reglas, personajes, relaciones, cronología, memoria, conversaciones y manuscritos. Es también la unidad de aislamiento y de asignación de almacenamiento. |
| **AU** | «Universo alternativo»: conjunto de reglas y circunstancias que definen una Historia. Una Historia equivale a un AU. |
| **Fandom** | Conjunto de información base reutilizable sobre una obra o universo (datos de obras, fuentes, fichas base de personajes, relaciones canónicas). Se comparte entre Historias sin mezclar adaptaciones. |
| **Personaje base** | Ficha de personaje perteneciente al fandom, con información de referencia. No se modifica al editar una adaptación. |
| **Adaptación** | Versión de un personaje dentro de una Historia concreta. Puede sobrescribir datos del personaje base sin alterarlo. |
| **Personaje original** | Personaje creado dentro de una Historia; pertenece a esa Historia salvo que el usuario decida incorporarlo al fandom. |
| **Relación** | Vínculo entre personajes. Admite perspectivas asimétricas (una perspectiva por personaje) y evolución temporal. |
| **Conversación** | Hilo de diálogo dentro de una Historia, con su propio propósito, notas y memoria de alcance «conversación». |
| **Mensaje** | Turno individual dentro de una conversación, del usuario o de la IA, con estado explícito. |
| **Memoria narrativa** | Conocimiento persistente que OpenBum conserva independientemente del modelo de IA. Tiene dos alcances: Historia y conversación. |
| **Evento** | Acontecimiento de la cronología, con fecha y estado de confirmación. |
| **Versión** | Copia identificable y recuperable de un texto. Puede ser **sucesiva** (evolución del mismo texto) o **alternativa** (rama narrativa distinta). |
| **Propuesta de memoria** | Cambio de memoria sugerido por la IA que requiere aprobación antes de convertirse en hecho confirmado. |
| **Procedencia** | Origen de un dato: introducido por el usuario, importado, extraído de una fuente, sugerido por IA, inferido por IA o verificado por el usuario. |
| **Canon** | Información confirmada y estable dentro de su ámbito (canon de fandom o canon confirmado de la Historia). |
| **Fanon** | Interpretación no confirmada. Nunca debe presentarse como canon. |
| **Continuidad** | Coherencia de hechos, cronología, relaciones y personajes a lo largo de una Historia. |
| **Contexto** | Subconjunto pertinente de memoria, reglas, personajes, eventos y mensajes que se entrega al modelo en una solicitud. |

## Términos técnicos

| Término | Definición |
| --- | --- |
| **Control Database** | Base de datos PostgreSQL de administración. Contiene metadatos de infraestructura y configuración; nunca manuscritos ni conversaciones. |
| **Storage Node** | Instancia PostgreSQL independiente que contiene datos narrativos. |
| **Storage Router** | Componente único que resuelve dónde están los datos y a qué nodo se dirige cada operación. |
| **Asignación** | Vínculo entre una Historia y su nodo de almacenamiento principal. |
| **Política de asignación** | Estrategia que decide el nodo de una Historia nueva: capacidad, carga, manual, prioridad o automática. |
| **Operación pendiente** | Operación que afecta a más de un componente y no puede completarse de forma atómica; se registra para reintento seguro. |
| **Idempotencia** | Propiedad por la cual repetir una operación con la misma clave no produce efectos duplicados. |
| **Proveedor** | Servicio de IA externo o local (por ejemplo, Ollama o un servicio compatible con la API de OpenAI). |
| **Modelo** | Modelo concreto dentro de un proveedor, con capacidades verificadas y ventana de contexto conocida. |
| **AI Gateway** | Punto único de comunicación con modelos. Ningún módulo narrativo llama directamente a un proveedor. |
| **Agente** | Componente especializado que participa en una tarea: razonamiento, escritura o revisión. |
| **Context Builder** | Componente que construye el contexto de cada solicitud respetando límites y aislamiento. |
| **Adjunto** | Archivo de referencia vinculado a una Historia, fandom o conversación. Sus binarios pueden residir en almacenamiento de objetos; sus metadatos viven en el nodo narrativo. |
| **Almacenamiento de objetos** | Servicio externo para binarios grandes (compatible con S3 o equivalente). Nunca es fuente de verdad narrativa. |
| **Guardado confirmado** | Estado que solo se declara cuando el nodo ha confirmado la persistencia. |
| **Schema version** | Revisión Alembic aplicada en un nodo, registrada también en la Control Database. |
