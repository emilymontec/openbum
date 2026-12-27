"""Copias de seguridad portables y restaurables (Fase 10.3).

Separa dos responsabilidades, igual que ``app.modules.attachments.blob_store``:
el **formato** de la copia (manifiesto, archivos empaquetados, checksum y
cifrado) vive en :mod:`app.modules.backups.archive` y es determinista y
verificable sin base de datos; el **destino** de la copia (dónde se escriben
los bytes) vive en :mod:`app.modules.backups.store` detrás del protocolo
``BackupStore``. La orquestación (leer de PostgreSQL, empaquetar, cifrar,
retener y restaurar) es responsabilidad de la capa de servicio.
"""

from __future__ import annotations

__all__: list[str] = []
