# Plataforma de trámites y servicios de Tuxtla Gutiérrez

Plataforma en desarrollo basada en las historias de usuario, los diagramas y las plantillas Django de `dev_tools`. Incluye un catálogo público Next.js, una API Django REST Framework y una administración interna.

## Documentación de entrega

La [guía de entrega técnica](doc/entrega-tecnica.md) consolida requerimientos, diseño, módulos, desarrollo, automatizaciones, pruebas, despliegue, mantenimiento, preguntas frecuentes y el checklist de aprobación para la primera release oficial. Complementa la documentación funcional existente y mantiene explícitos los pendientes y las validaciones institucionales necesarias.

Diseño institucional y resultados de despliegue: [identidad visual](doc/identidad-visual.md).

## Alcance actual

- Consulta pública, búsqueda textual, filtros y ficha de registros publicados.
- Importación del libro Excel a una bandeja de revisión. Root puede convertir cada registro una sola vez a un borrador, seleccionando explícitamente la dirección y el tipo. Se conserva el vínculo a la fuente y su homoclave original; el borrador recibe una nueva homoclave con el formato `SIGLAS_DEPENDENCIA + SIGLAS_DIRECCION + ID_NUM`.
- Administración Django con perfiles de subenlace, enlace y asesor, permisos por dirección o dependencia, historial, observaciones y flujo de publicación. Los borradores no aparecen en el catálogo público.
- Exportación de todos los trámites, publicados y no publicados, a CSV y Excel para asesores y root. Los registros importados que aún no se han convertido no forman parte de la exportación.
- API interna de consulta, creación, edición, eliminación y revisión de trámites, con los mismos ámbitos y reglas de autorización que la administración.
- Administración de usuarios por API interna para root, con roles, ámbitos, validación de contraseñas y registro de acciones.

**Pendiente:** configuración de dependencias y direcciones por sus responsables, edición de catálogos compartidos por subenlace, administración de organizaciones mediante REST, integración directa con Google Sheets y búsqueda semántica. La conversión de registros importados es individual y requiere revisión humana. SQLite se utiliza para desarrollo; antes de producción se requiere configurar y probar una base de datos apropiada, despliegue y medidas de seguridad. No usar esta versión como sistema de producción.

## Desarrollo local

Requiere Python 3.12+ y Node.js 20+. Desde la raíz:

```bash
python3 -m venv server/.venv
server/.venv/bin/pip install -r server/requirements.txt
cd server
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py importar_excel "../doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx"
.venv/bin/python manage.py runserver
```

En otra terminal:

```bash
cd client
npm install
npm run dev
```

El catálogo está en `http://localhost:3000`, la API en `http://127.0.0.1:8000/api/` y la administración en `http://127.0.0.1:8000/admin/`. El catálogo estará vacío hasta que se publiquen trámites. Para cambiar el servidor de API usado por Next.js, configura `API_URL`, por ejemplo `API_URL=http://127.0.0.1:8000/api`.

La importación es idempotente para un mismo archivo, identificado por su contenido. Si se modifica el libro, se conservará como una nueva fuente para revisión.

## Configuración y revisión

1. Inicia sesión en la administración con el superusuario creado. Este usuario actúa como root.
2. Crea las dependencias y sus direcciones, con sus respectivas siglas. Crea los usuarios internos, activa **Es staff** y asígnales un **Perfil de acceso**: subenlace con dirección, enlace con dependencia o asesor sin ámbito asignado. Los perfiles no otorgan acceso al catálogo de usuarios.
3. En **Registros importados para revisión**, abre un registro y usa **Convertir a borrador**. Selecciona la dirección y si es trámite o servicio. La fuente sigue disponible para cotejar la homoclave y demás datos originales. Revisa y completa el borrador; los requisitos del Excel se conservan como texto, sin interpretar automáticamente los costos.
4. El subenlace revisa el borrador y usa **Revisión y comentarios** para enviarlo al enlace. El enlace lo envía a revisión final o lo devuelve con una observación. El asesor publica, devuelve o retira la publicación con un comentario.
5. Las observaciones deben marcarse como atendidas antes de volver a enviar. Al editar un trámite en cualquier etapa, vuelve a borrador y deja de ser público; debe pasar nuevamente por el flujo de revisión.

El subenlace solo accede a trámites de su dirección, el enlace a los de su dependencia y el asesor a todos. Root puede administrar usuarios y entidades y ejecutar las decisiones de revisión. Las categorías y requisitos vinculados a registros publicados no pueden editarse ni eliminarse desde la administración.

En la lista administrativa de trámites, asesor y root disponen de **Exportar todos (CSV)** y **Exportar todos (Excel)**. El CSV también puede importarse manualmente en Google Sheets; no se crea ni actualiza ninguna hoja en Google automáticamente. El CSV agrega un apóstrofo a texto que podría interpretarse como fórmula; Excel guarda esos textos como cadenas. Si un campo supera el límite de Excel o contiene caracteres incompatibles, la exportación Excel informa el problema y se puede usar CSV.

## API interna

La API interna usa la sesión de Django, no credenciales ni tokens en la URL. Inicia sesión en la administración y consulta `GET /api/interno/csrf/` para obtener la cookie `csrftoken`; incluye su valor en el encabezado `X-CSRFToken` en las solicitudes POST, PUT, PATCH y DELETE. Estas rutas están pensadas para clientes en el mismo origen; todavía no hay configuración de CORS ni autenticación para clientes de terceros.

- `GET /api/interno/tramites/` y `GET /api/interno/tramites/{id}/`: registros visibles para el perfil; la lista está paginada.
- `POST /api/interno/tramites/`: crea un borrador; `direccion` es el ID de una dirección permitida y `tipo` es `tramite` o `servicio`. Opcionalmente `categorias` y `requisitos` reciben arreglos de IDs. Solo subenlace y root pueden crear.
- `PATCH` o `PUT /api/interno/tramites/{id}/`: modifica datos del trámite. Un cambio efectivo lo devuelve a borrador y registra la edición; una actualización sin cambios conserva el estado. Dirección, estado, homoclave, autor y origen no se pueden modificar por esta vía.
- `DELETE /api/interno/tramites/{id}/`: root puede eliminar; un subenlace solo puede eliminar sus propios borradores o registros devueltos.
- `GET /api/interno/direcciones/`: direcciones visibles para el perfil. `GET` y `POST /api/interno/categorias/` y `/api/interno/requisitos/`: consulta de catálogos y creación por subenlace o root. Las listas están paginadas.
- `GET /api/interno/tramites/{id}/revisiones/`: historial y observaciones.
- `POST /api/interno/tramites/{id}/transiciones/`: objeto JSON con `accion` y `comentario`. Las acciones son `enviar`, `validar`, `devolver_enlace`, `publicar`, `devolver_asesor` y `retirar`; se verifican el rol, el estado, el ámbito y los comentarios requeridos.
- `POST /api/interno/observaciones/{id}/atender/`: marca una observación como atendida cuando el perfil está autorizado.
- `GET /api/interno/usuarios/` y `GET /api/interno/usuarios/{id}/`: consulta exclusiva de root, con paginación y búsqueda opcional `?search=`.
- `POST /api/interno/usuarios/`: crea una cuenta con `username`, `password` y `rol`. Los roles son `root`, `subenlace`, `enlace` y `asesor`; subenlace requiere el ID `direccion`, enlace requiere el ID `dependencia`, y los otros roles no aceptan ámbitos. Se habilita automáticamente el acceso de staff. El inicio de sesión usa `username`.
- `PATCH` o `PUT /api/interno/usuarios/{id}/`: actualiza nombre, apellido, correo, estado, contraseña o rol y ámbito. Para cambiar el rol, proporciona el ámbito correspondiente al nuevo rol. `is_active: false` desactiva la cuenta. Las contraseñas se validan y nunca aparecen en las respuestas; al restablecer la contraseña de otra persona, sus sesiones anteriores dejan de ser válidas.
- `DELETE /api/interno/usuarios/{id}/`: elimina una cuenta sin referencias protegidas; si tiene trámites o revisiones asociados devuelve 409 y puede desactivarse en su lugar.

Estas operaciones de usuarios solo son accesibles a root y se registran en el historial administrativo sin guardar la contraseña. La API impide que root se elimine, desactive o quite su propio rol. Para retirar el rol root de otra cuenta, primero deben eliminarse sus grupos y permisos explícitos si los tiene. Estas protecciones aplican a la API; Django admin conserva sus permisos independientes. La administración de organizaciones sigue realizándose en Django admin.

## Pruebas

```bash
cd server && .venv/bin/python manage.py test catalogo
cd ../client && npm run build
```
