-- Inicialización de la Control Database de OpenBum.
--
-- Las tablas las crea Alembic al arrancar el backend
-- (OPENBUM_AUTO_MIGRATE=true) o al ejecutar:
--   alembic -c migrations/control/alembic.ini upgrade head
--
-- Aquí solo se asegura que las extensiones necesarias estén disponibles.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
