# Contribuir a OpenBum

Gracias por tu interés. OpenBum es una aplicación privada de escritura narrativa
asistida por IA. Antes de contribuir, revisa la especificación y las decisiones ya
tomadas para no contradecirlas.

## Antes de empezar

1. Lee `docs/specification/requisitos.md` (qué debe hacer el producto).
2. Lee `docs/architecture/arquitectura-general.md` y
   `docs/architecture/modelo-datos.md`.
3. Revisa `docs/decisions/registro-adr.md`: las decisiones cerradas no se reabren sin
   un nuevo ADR que las sustituya.
4. Consulta `docs/development/entorno-desarrollo.md` para el entorno y las
   convenciones.

## Reglas del proyecto (no negociables)

- Aplicación privada: **sin** funciones sociales ni de publicación.
- **Sin datos narrativos ni secretos en el navegador.**
- **Nunca** se declara «guardado» sin confirmación de persistencia del backend.
- Todo el texto de la interfaz, los comentarios y la documentación, **en español**.
- Aislamiento estricto por `story_id` en toda consulta narrativa.
- Los secretos se cifran en reposo; nunca se registran en logs ni se devuelven completos.

## Flujo de trabajo

1. Crea una rama descriptiva a partir de la rama principal.
2. Realiza cambios pequeños y enfocados en una sola cosa.
3. Ejecuta las comprobaciones antes de proponer el cambio (ver abajo).
4. Abre un *pull request* explicando el qué y el porqué, y referencia el requisito
   (`RF-xx.y`) o la fase del `roadmap.md` afectados.

## Comprobaciones

```powershell
# Backend
cd backend
ruff check .
mypy app
pytest

# Frontend
cd apps/web
npm run typecheck
npm run lint
npm test
```

## Estilo

- **Backend:** Python 3.12, tipado estricto (mypy), Ruff, líneas de hasta 100 columnas.
- **Frontend:** TypeScript estricto, ESLint + Prettier, componentes propios.
- Mensajes de *commit* en imperativo y en español, con una descripción breve del
  cambio y su motivo.

## Licencia

Al contribuir aceptas que tus aportaciones se distribuyan bajo la licencia
[MIT](LICENSE) del proyecto.
