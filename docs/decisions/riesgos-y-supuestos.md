# Riesgos y supuestos

**Documento:** `docs/decisions/riesgos-y-supuestos.md`
**Versión:** 1.0
**Fase:** 0 — Preparación

---

## 1. Riesgos

Escala: Probabilidad (A alta / M media / B baja) · Impacto (A alto / M medio / B bajo).

| ID | Riesgo | Prob. | Impacto | Mitigación | Fase de vigilancia |
| --- | --- | --- | --- | --- | --- |
| R-01 | Pérdida o corrupción de manuscritos y memoria | M | A | Autoguardado confirmado, versiones con checksum, backups cifrados probados, restauración verificada | 6, 10, 11 |
| R-02 | Mezcla de datos entre Historias | M | A | Aislamiento por `story_id`, router único, pruebas obligatorias del roadmap §11.3 | 2, 11 |
| R-03 | Fallo de un nodo con escrituras en curso | A | A | `pending_operations`, idempotencia, no declarar éxito sin persistencia, reintentos con backoff | 1, 10 |
| R-04 | Deriva de esquema entre nodos | M | M | `schema_versions`, migraciones versionadas, bloqueo de escrituras incompatibles | 1, 10 |
| R-05 | Fuga de credenciales (nodos o proveedores de IA) | B | A | AES-256-GCM, clave maestra externa, redacción de logs, nunca devolver secretos por API | 1, 10 |
| R-06 | Envío no autorizado de contenido a proveedores remotos | M | A | Consentimiento explícito previo, indicación de proveedor/modelo, desactivación de conexiones | 3, 10 |
| R-07 | Cold start y latencia de proveedores serverless | A | M | Timeouts ampliados, reintentos, aviso en UI, afinidad de Historia a nodo | 1, 11 |
| R-08 | Coste inesperado de APIs externas | M | M | Modelos locales, límites configurables, registro de uso | 3 |
| R-09 | Memoria narrativa incorrecta (contradicciones) | A | M | Procedencia, estados, propuestas con aprobación, detección de contradicciones | 4 |
| R-10 | Dependencia de un proveedor concreto | B | M | AI Gateway + adaptadores; PostgreSQL estándar; sin funciones propietarias en el núcleo | 1, 3 |
| R-11 | Procesamiento erróneo de documentos | M | M | Validación de tipo real, límites de tamaño, estado de extracción y trazabilidad de origen | 9 |
| R-12 | Respuestas inconsistentes al cambiar de modelo | A | M | Contexto normalizado, pruebas de evaluación narrativa, registro del modelo usado | 11 |
| R-13 | Exposición accidental del servicio a la red | B | A | Escucha en loopback por defecto, token de propietario, auditoría al exponer | 1, 10 |
| R-14 | Rendimiento insuficiente en hardware modesto | M | M | Límites configurables, operaciones fuera del bucle de eventos, perfiles de hardware | 11 |
| R-15 | Complejidad y latencia del modo multiagente | M | B | Modo de un modelo como predeterminado, límite de iteraciones de revisión | 8 |
| R-16 | Ejecución de instrucciones maliciosas halladas en documentos importados | M | M | El contenido importado es datos, nunca instrucciones de sistema; saneado y aislamiento | 9, 10 |
| R-17 | Pérdida de la clave maestra de cifrado | B | A | Documentación explícita, procedimiento de respaldo de la clave fuera de la base de datos | 1, 10 |
| R-18 | Alcance excesivo y retrasos | M | M | Construcción por fases con criterios de salida verificables | Transversal |
| R-19 | Dependencia copyleft fuerte (EbookLib, AGPL-3.0-or-later) incompatible con la distribución MIT | M | A | Documentada en `THIRD_PARTY_NOTICES.md`; evaluar sustitución del exportador EPUB o decisión de licencia antes de distribuir públicamente | 12 |

## 2. Supuestos

| ID | Supuesto | Consecuencia si es falso |
| --- | --- | --- |
| S-01 | El usuario dispone de al menos una instancia PostgreSQL (local o de proveedor) | Sin nodo activo no se pueden crear Historias; el sistema debe informarlo con claridad |
| S-02 | Los proveedores PostgreSQL soportan TLS y conexiones normales | Se admite conexión sin TLS solo con advertencia explícita y nunca por defecto |
| S-03 | El backend se ejecuta en un entorno controlado por el propietario | Exponerlo a Internet exige TLS y revisión de acceso (R-13) |
| S-04 | Los modelos de IA se consumen por HTTP, no embebidos | Un modelo no accesible por API requiere un adaptador específico |
| S-05 | Los formatos TXT, Markdown, PDF y DOCX pueden procesarse de forma fiable | El formato se marca como no soportado y se conserva el original |
| S-06 | El número de nodos es moderado (unidades a decenas) | Consultas globales escalan mal; se requiere particionado del catálogo |
| S-07 | No se requiere multi-tenant con exposición pública | El modelo de propietario único simplifica el control de acceso |
| S-08 | Las obras del usuario son privadas | No se diseña publicación ni compartición (fuera de alcance permanente) |

## 3. Decisiones pendientes

| ID | Pendiente | Fase |
| --- | --- | --- |
| P-01 | Residencia definitiva de fichas base de fandom (ADR-0011) | 5 |
| P-02 | Almacenamiento de objetos: S3 compatible vs directorio gestionado | 9 |
| P-03 | Umbrales concretos de capacidad por proveedor | 10 |
| P-04 | Política de retención por defecto de backups | 10 |
| P-05 | Empaquetado de escritorio | 12 |
| P-06 | Búsqueda semántica (pgvector) como mejora | 9 (posterior) |
| P-07 | Licencia definitiva si se decide reciprocidad (ADR-0015); revisar la incompatibilidad de EbookLib (AGPL-3.0-or-later, R-19) antes de distribuir | Antes del lanzamiento |
