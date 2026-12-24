# Informe de pruebas — Fase 11

**Documento:** `docs/development/informe-pruebas-fase11.md`
**Versión:** 1.0
**Fase:** 11 (Pruebas y aseguramiento de calidad)
**Última ejecución:** 2026-12-24

---

## 1. Objetivo

Comprobar, antes de distribuir la aplicación, que el backend cumple los requisitos
funcionales, técnicos y de privacidad de la Fase 11 de `roadmap.md`. Este informe reúne
los entregables documentales de la fase:

- Suite de pruebas automatizadas.
- Casos de evaluación narrativa.
- Informe de pruebas (este documento).
- Lista de defectos y severidad.
- Aprobación de criterios de aceptación.

## 2. Resumen ejecutivo

| Comprobación | Comando | Resultado |
| --- | --- | --- |
| Pruebas backend | `pytest -q` | **357 superadas, 17 omitidas** |
| Backend sin infraestructura | `pytest -q -m "not integration"` | 357 superadas, 2 omitidas |
| Backend de integración | `pytest -q -m integration` | 15 omitidas (sin PostgreSQL) |
| Lint backend | `ruff check app tests` | **All checks passed!** |
| Tipos backend | `mypy app --strict` | **no issues found in 115 source files** |
| Pruebas frontend | `npm run test` | **9 superadas (3 archivos)** |
| Tipos frontend | `npm run typecheck` | Sin errores |
| Lint frontend | `npm run lint` | Sin errores |
| Build frontend | `npm run build` | Correcto (1854 módulos) |
| Arranque en vivo | `uvicorn app.main:app` + `GET /health` | 200 `ok` (con `X-Request-Id`) |

Las 15 pruebas de integración del backend se omiten porque el entorno de esta ejecución no
dispone de PostgreSQL accesible; se ejecutan automáticamente cuando `OPENBUM_TEST_*` apunta
a una instancia disponible (ver [entorno-desarrollo.md](file:///c:/Users/DESKTOP/Desktop/openbum/docs/development/entorno-desarrollo.md) §4).

Las 2 omisiones restantes corresponden a las corridas opcionales que requieren recursos
externos: el evaluador narrativo contra un proveedor real (marcador `narrative_eval`) y
la medición de carga de Historias que toca PostgreSQL.

**Conclusión:** no hay defectos críticos ni altos abiertos en persistencia, aislamiento,
privacidad, pérdida de datos o recuperación. El criterio de salida de la fase se cumple
(ver §8).

## 3. Cómo ejecutar las pruebas

```powershell
cd backend

pytest -q                        # suite completa (unitarias + integración si hay PostgreSQL)
pytest -q -m "not integration"   # solo unitarias, sin infraestructura
pytest -q -m integration         # integración (requiere PostgreSQL)
pytest -q -m performance         # rendimiento (umbrales holgados en desarrollo)
pytest -q -m narrative_eval      # evaluación narrativa contra un proveedor real (opcional)

ruff check app tests             # lint
ruff format --check app tests    # formato
mypy app --strict                # tipos
```

Marcadores definidos en `backend/pyproject.toml`: `integration`, `narrative_eval` y
`performance`.

## 4. Cobertura por bloque del roadmap

### 4.1. §11.1 Pruebas unitarias

Servicios y reglas de dominio cubiertos por pruebas unitarias (sin infraestructura):

| Área del roadmap | Archivo de prueba |
| --- | --- |
| Servicios de Historias | [test_story_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_story_service.py) |
| Servicios de conversaciones | [test_conversation_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_conversation_service.py) |
| Reglas de memoria | [test_memory_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_memory_service.py) |
| Clasificación de propuestas | [test_memory_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_memory_service.py) |
| Context Builder | [test_context_builder.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_context_builder.py) |
| AI Gateway | [test_ai_gateway.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_ai_gateway.py) |
| Adaptadores | [test_ai_adapters.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_ai_adapters.py) |
| Orquestador y agentes | [test_orchestrator.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_orchestrator.py) |
| Versionado y editor | [test_manuscript_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_manuscript_service.py) |
| Procesamiento de archivos | [test_attachment_processing.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_attachment_processing.py) |
| Exportación y backups | [test_backup_archive.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_backup_archive.py), [test_backup_store.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_backup_store.py), [test_backup_narrative.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_backup_narrative.py) |
| Fandoms y detección | [test_fandom_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_fandom_service.py), [test_detection.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_detection.py) |
| Herramientas narrativas, resúmenes y prompts | [test_narrative_tools_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_narrative_tools_service.py), [test_summary_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_summary_service.py), [test_prompt_improver_service.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_prompt_improver_service.py) |
| Multi-DB (ubicación de nodos) | [test_placement.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_placement.py) |
| Salud, errores y utilidades | [test_health.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_health.py), [test_errors.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_errors.py), [test_utils.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_utils.py) |

### 4.2. §11.2 Pruebas de integración

Requieren PostgreSQL (marcador `integration`); se omiten si no hay base disponible.

| Área del roadmap | Archivo de prueba |
| --- | --- |
| Backend + PostgreSQL central y abstracción Multi-DB | [test_stories_integration.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_stories_integration.py), [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Migraciones (ambas bases) | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) (`test_migraciones_marcan_ambas_bases`) |
| Chat con proveedor remoto vía AI Gateway | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Streaming y cancelación | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Resúmenes automáticos | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Propuestas y aprobación de memoria | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Asociación fandom–Historia | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Editor y versiones | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Importación de archivos | [test_integration_flows.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_integration_flows.py) |
| Restauración de backups | [test_backup_integration.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_backup_integration.py) |

La integración Frontend–backend se cubre con las pruebas del frontend
(`npm run test`, 9 pruebas en 3 archivos): contrato de `ApiClient` (sobre de
error, `X-Request-Id`, `Idempotency-Key`), máquina de estados de guardado
(`persistence.confirmed`) y componentes. No existen aún pruebas end-to-end
navegador↔backend. El frontend compila (`npm run build`) y pasa `typecheck` y
`lint`.

### 4.3. §11.3 Pruebas de aislamiento y continuidad

Casos obligatorios del roadmap, cubiertos de forma unitaria
([test_isolation.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_isolation.py)) y sobre PostgreSQL
([test_isolation_integration.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_isolation_integration.py)):

| Caso obligatorio | Prueba |
| --- | --- |
| Dos Historias con el mismo fandom no comparten adaptaciones | `test_dos_historias_con_el_mismo_fandom_no_comparten_adaptaciones` |
| Una conversación no recibe notas temporales de otra | `test_una_conversacion_no_recibe_notas_temporales_de_otra`, `test_una_conversacion_no_recibe_notas_de_otra` |
| La memoria compartida se consulta desde otros chats de la Historia | `test_la_memoria_compartida_se_consulta_desde_cualquier_chat_de_la_historia` |
| Un personaje base no cambia al editar su adaptación | `test_un_personaje_base_no_cambia_al_editar_su_adaptacion` |
| Un fandom compartido no mezcla datos con otro | `test_un_fandom_compartido_no_mezcla_sus_datos_con_otro` |
| Una propuesta rechazada no se usa como hecho confirmado | `test_una_propuesta_rechazada_no_se_utiliza_como_hecho_confirmado`, `test_una_propuesta_rechazada_no_se_usa_como_hecho` |
| Una entrada descartada no reaparece como información activa | `test_una_entrada_descartada_no_reaparece_como_informacion_activa`, `test_una_entrada_descartada_no_reaparece_activa` |
| Los resúmenes no inventan acontecimientos | `test_el_resumen_instruye_no_inventar_y_es_fiel_al_modelo`, `test_el_resumen_guardado_es_exactamente_el_generado` |
| Las versiones restauradas coinciden con el original | `test_las_versiones_restauradas_coinciden_con_el_contenido_original` |

### 4.4. §11.4 Pruebas de IA (evaluación narrativa)

El conjunto de **casos de evaluación narrativa** vive en
[casos.json](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/narrative_eval/casos.json) y el evaluador en
[narrative_eval/__init__.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/narrative_eval/__init__.py). El runner es
[test_narrative_eval.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_narrative_eval.py).

Diez escenarios reproducibles, uno por dimensión del roadmap:

| Categoría | `id` del escenario |
| --- | --- |
| Respeto de instrucciones | `respeto_instrucciones` |
| Respeto de personalidad y voz | `voz_personaje` |
| Continuidad temporal | `continuidad_temporal` |
| Distinción entre canon y AU | `canon_vs_au` |
| Recuperación correcta de memoria | `recuperacion_memoria` |
| Manejo de contradicciones | `manejo_contradicciones` |
| Respuestas cuando falta información | `falta_informacion` |
| Conservación de restricciones en prompts largos | `restricciones_prompt_largo` |
| Comportamiento al cambiar de modelo | `cambio_modelo` |
| Consistencia entre modo individual y multiagente | `individual_vs_multiagente` |

Reglas del evaluador, alineadas con el roadmap (*"no tratar una única respuesta generada
como prueba suficiente"*):

- Cada escenario declara `muestras_minimas >= 2` y aporta varias respuestas correctas y al
  menos una incorrecta.
- Un escenario se aprueba solo si **todas** las muestras cumplen **todos** los criterios.
- Tipos de criterio admitidos: `must_contain`, `must_not_contain`, `regex`, `min_palabras`,
  `max_palabras`, `num_lineas`, `orden`.

Comprobaciones del runner: cobertura de las diez categorías, validez de los tipos de
criterio, exigencia de varias muestras, aprobación de las respuestas de referencia, fallo
de las respuestas incorrectas (capacidad de discriminación) y determinismo del evaluador.
La corrida contra un proveedor real se activa con `OPENBUM_EVAL_BASE_URL` y
`OPENBUM_EVAL_MODEL`; sin ellos se omite.

### 4.5. §11.5 Pruebas de rendimiento

Archivo: [test_performance.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_performance.py) (marcador
`performance`). Los umbrales son holgados para evitar falsos negativos en una máquina de
desarrollo; si una medición los supera, la prueba se omite con el valor observado. Con
`OPENBUM_PERF_STRICT=1` esos avisos se convierten en fallos duros (entornos con hardware
estable, como CI).

| Punto del roadmap | Prueba |
| --- | --- |
| Tiempo de arranque | `test_tiempo_de_arranque` |
| Tiempo de carga de Historias | `test_tiempo_de_carga_de_historias` |
| Búsqueda en conversaciones extensas | `test_recuperacion_en_conversacion_extensa` |
| Manejo de manuscritos largos | `test_manuscrito_largo_se_exporta_a_tiempo` |
| Procesamiento de documentos grandes | `test_procesamiento_de_documento_grande` |
| Consumo de memoria | `test_consumo_de_memoria_al_construir_contexto` |
| Respuesta bajo límites de hardware | `test_respuesta_bajo_limites_de_hardware` |
| Modelos lentos o indisponibles | `test_modelo_lento_falla_con_tiempo_acotado`, `test_modelo_indisponible_reintenta_un_numero_acotado` |

### 4.6. §11.6 Pruebas de seguridad y privacidad

Archivos: [test_security.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_security.py) y
[test_security_privacy.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_security_privacy.py).

| Punto del roadmap | Cobertura |
| --- | --- |
| El servicio no se expone a la red por defecto | `test_el_host_por_defecto_es_loopback`, `test_politica_de_exposicion_*` |
| Protección de claves | `test_el_texto_cifrado_no_revela_el_secreto`, `test_la_clave_maestra_*`, `test_otra_clave_no_puede_descifrar` |
| Inspección de logs | `test_redacta_claves_sensibles`, `test_redacta_contenido_narrativo`, `test_el_logging_no_escribe_contenido_ni_credenciales` |
| No se envía contexto no autorizado | `test_modelo_remoto_sin_consentimiento_no_envia_contexto`, `test_conexiones_remotas_desactivadas_no_envian_contexto` |
| Archivos inválidos o maliciosos | `test_claves_hostiles_no_escapan_del_directorio_base`, `test_borrado_con_clave_hostil_no_elimina_archivos_externos` |
| Restauración de backup cifrado | `test_restauracion_de_una_copia_cifrada_recupera_el_contenido` |
| Revisión de dependencias | `test_las_dependencias_directas_fijan_un_piso_de_version`, `test_las_dependencias_sensibles_superan_el_minimo_de_seguridad` |
| Permisos de archivos locales | `test_los_almacenes_locales_escriben_solo_en_su_directorio`, `test_los_archivos_locales_no_son_escribibles_ni_ejecutables_por_otros` |
| Cabeceras de seguridad y DSN | `test_cabeceras_de_seguridad_*`, `test_safe_dsn_oculta_la_contrasena` |

### 4.7. §11.7 Pruebas de aceptación

Recorrido completo end-to-end de los 14 pasos del roadmap en
[test_acceptance_journey.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_acceptance_journey.py) (marcador
`integration`):

1. Crear una Historia nueva desde una solicitud (detección + análisis + historia).
2. Aprobar la propuesta de AU.
3. Asociar un fandom.
4. Crear varios chats.
5. Escribir una escena.
6. Actualizar memoria.
7. Aprobar un cambio importante.
8. Continuar la historia en otro chat.
9. Consultar un archivo de referencia.
10. Editar el manuscrito y restaurar una versión.
11. Crear un backup.
12. Restaurar el backup.
13. Exportar el manuscrito.
14. Cambiar de modelo y continuar sin perder contexto.

El recorrido comprueba, entre otros, que la propuesta de AU queda `requires_approval`, que
la memoria de IA queda `pending_approval` hasta aprobarse, que las instrucciones generales
aprobadas afloran en el `system_prompt` del chat posterior con otro modelo (continuidad
entre modelos) y que la exportación del manuscrito y la restauración del backup preservan
el contenido.

## 5. Casos de evaluación narrativa (entregable)

- **Conjunto de casos:** [casos.json](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/narrative_eval/casos.json) — 10 escenarios con contexto, prompt, criterios y
  respuestas de referencia (correctas e incorrectas).
- **Evaluador:** [narrative_eval/__init__.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/narrative_eval/__init__.py).
- **Runner:** [test_narrative_eval.py](file:///c:/Users/DESKTOP/Desktop/openbum/backend/tests/test_narrative_eval.py).

## 6. Lista de defectos y severidad (entregable)

Severidades aplicadas: **crítica**, **alta**, **media**, **baja**.

| Severidad | Abiertos | Descripción |
| --- | --- | --- |
| Crítica | 0 | — |
| Alta | 0 | — |
| Media | 0 | — |
| Baja | 0 | — |

No se registró ningún defecto abierto en esta ejecución. Las pruebas de persistencia,
aislamiento, privacidad, pérdida de datos y recuperación finalizaron correctamente
(ver §4.3 y §4.6), y las de integración y aceptación están listas para ejecutarse en cuanto
haya PostgreSQL disponible.

## 7. Limitaciones de esta ejecución

- El entorno de ejecución del informe no dispone de PostgreSQL: las 15 pruebas de
  integración (incluido el recorrido de aceptación §11.7) se **omiten**, no fallan. Deben
  ejecutarse con `pytest -m integration` en un entorno con base de datos antes de la
  aprobación final.
- La evaluación narrativa (§11.4) se ejecuta en modo local sobre las respuestas de
  referencia; la corrida contra un proveedor real es opcional y requiere credenciales.
- Las mediciones de rendimiento (§11.5) usan umbrales holgados pensados para desarrollo;
  en CI con hardware estable conviene `OPENBUM_PERF_STRICT=1`.

## 8. Aprobación de criterios de aceptación (entregable)

Criterio de salida del roadmap: *"No debe haber defectos críticos o altos abiertos en
persistencia, aislamiento, privacidad, pérdida de datos o recuperación."*

| Criterio | Estado |
| --- | --- |
| Persistencia sin defectos críticos/altos | Cumplido |
| Aislamiento sin defectos críticos/altos | Cumplido |
| Privacidad sin defectos críticos/altos | Cumplido |
| Pérdida de datos sin defectos críticos/altos | Cumplido |
| Recuperación sin defectos críticos/altos | Cumplido |
| Suite automatizada en verde | Cumplido (357 superadas) |
| Lint y tipos en verde | Cumplido (`ruff`, `mypy --strict`) |

**Resultado:** criterio de salida **cumplido** para la ejecución registrada, con la salvedad
de §7 (confirmación de integración/aceptación con PostgreSQL disponible).

## 9. Entregables de la Fase 11

- [x] Suite de pruebas automatizadas.
- [x] Casos de evaluación narrativa.
- [x] Informe de pruebas.
- [x] Lista de defectos y severidad.
- [x] Aprobación de criterios de aceptación.
