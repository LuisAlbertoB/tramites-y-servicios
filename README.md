# Plataforma de trámites y servicios de Tuxtla Gutiérrez

Plataforma en desarrollo basada en las historias de usuario, los diagramas y las plantillas Django de `dev_tools`. Incluye un catálogo público Next.js, una API Django REST Framework y una administración interna.

## Documentación de entrega

La [guía de entrega técnica](doc/entrega-tecnica.md) consolida requerimientos, diseño, módulos, desarrollo, automatizaciones, pruebas, despliegue, mantenimiento, preguntas frecuentes y el checklist de aprobación para la primera release oficial. Complementa la documentación funcional existente y mantiene explícitos los pendientes y las validaciones institucionales necesarias.

## Alcance actual

- Consulta pública, búsqueda textual, filtros, agrupación por dependencia, dirección o categoría y ficha de registros publicados.
- Importación del libro Excel a una bandeja de revisión. Root puede convertir cada registro una sola vez a un borrador, seleccionando explícitamente la dirección y el tipo. Se conserva el vínculo a la fuente y su homoclave original; el borrador recibe una nueva homoclave con el formato `SIGLAS_DEPENDENCIA + SIGLAS_DIRECCION + ID_NUM`.
- Administración Django con perfiles de subenlace, enlace y asesor, permisos por dirección o dependencia, historial, observaciones y flujo de publicación. Los borradores no aparecen en el catálogo público.
- Registro append-only de cambios ORM en entidades y asociaciones, con actor y valores anteriores/nuevos; solo root lo consulta en Django admin. Las contraseñas no se registran y los eventos de un trámite se eliminan al borrar este definitivamente.
- Enlaces institucionales configurables desde variables de entorno; la aplicación no muestra enlaces ficticios ni los marca como oficiales sin verificar.
- Controles persistentes de contraste alto y texto grande, además de salto al contenido y nombres descriptivos en enlaces.
- La [identidad visual del portal](doc/identidad-visual.md) toma como referencia el logotipo y el dorado del sitio oficial del Ayuntamiento.
- Bandeja autenticada en Next.js para capturar y editar registros, revisar por estado, consultar y atender observaciones, registrar comentarios y ejecutar las decisiones permitidas por el rol.
- Edición rápida de los vínculos oficiales y de formato para root desde la bandeja de gestión.
- Configuración de la propia dirección por subenlace y de la propia dependencia por enlace, con registro administrativo de cambios.
- Coordenadas opcionales de trámites y direcciones, validadas y mostradas como mapas separados en la ficha cuando están disponibles. Los mapas se sirven desde OpenStreetMap; al cargar el mapa, el navegador del visitante comparte con ese proveedor su dirección IP y las coordenadas solicitadas.
- Importe, moneda y fundamento de pago opcionales, conservando el texto descriptivo original.
- Registro del último usuario que modificó un trámite mediante la gestión, la administración o una transición de revisión.
- Exportación de todos los trámites, publicados y no publicados, a CSV, Excel y ODS para asesores y root. Los registros importados que aún no se han convertido no forman parte de la exportación.
- API interna de consulta, creación, edición, eliminación y revisión de trámites, con los mismos ámbitos y reglas de autorización que la administración.
- Administración de usuarios por API interna para root, con roles, ámbitos, validación de contraseñas y registro de acciones.
- Menús root para administrar dependencias, direcciones, usuarios y sus roles y ámbitos desde la gestión.
- Administración root de categorías y requisitos compartidos, con reinicio del flujo de los trámites afectados.
- Aclaraciones trazables de asesor y root sobre comentarios, sin modificar el texto original.
- Matriz root de vínculos operativos y referencias normativas por trámite.
- Historial append-only de cambios ORM en entidades y relaciones, visible a root; elimina sus eventos junto con un trámite.

## Pendientes

Inventario de brechas entre la implementación actual y las [historias de usuario](doc/funx_doc/documentar_funcionalidades.md), los diagramas [UML](doc/diag/uml/principales_funciones_V1.drawio), [entidad-relación](<doc/diag/entity_relationship/Untitled%20Diagram.drawio>) y [de interfaces](doc/diag/interdaces-elementos/IE.drawio), el [libro fuente](<doc/data_font/Formato%20municipio%20de%20Tuxtla%20Gutierrez%20(1).xlsx>) y el [prototipo](doc/sketch/stitch_gu_a_de_tr_mites_municipales/code.html). El catálogo, los filtros textuales, la ficha básica, los vínculos cuando existen, la captura y el flujo de revisión ya están implementados; los puntos siguientes describen lo que falta o requiere definición, no la repetición de esas funciones.

### Historias de usuario y funciones administrativas

- [ ] **Búsqueda semántica:** pospuesta hasta disponer de infraestructura para un modelo local. Debe incorporar búsqueda por significado para trámites, servicios, dependencias, direcciones y categorías; actualmente se utiliza coincidencia textual.
- [x] **Matriz de referencia normativa:** root puede listar trámites y sus vínculos operativos y normativos, y agregar, modificar o quitar referencias por trámite. Se conserva el fundamento jurídico de texto libre; no se creó un catálogo compartido de leyes.
- [x] **Administración root integral:** root administra dependencias, direcciones, usuarios, categorías y requisitos. Las revisiones solo cambian mediante las transiciones autorizadas; comentarios y aclaraciones se conservan inmutables y se consultan en el historial, sin CRUD general de revisiones.
- [x] **Menús de configuración:** root puede administrar organizaciones, usuarios, roles y ámbitos desde la gestión.
- [x] **Edición rápida de vínculos:** root puede localizar registros y actualizar sus vínculos oficiales, de formato y normativos desde la matriz, conservando el flujo de revisión.
- [x] **Exportación de hoja de cálculo:** por decisión del usuario, se ofrece descarga directa de archivos CSV, Excel y ODS como alternativa, sin crear ni actualizar hojas de Google automáticamente.
- [x] **Catálogos compartidos:** solo root puede modificar o eliminar categorías y requisitos; subenlace puede consultarlos y crearlos durante la captura.
- [x] **Comentarios:** asesor y root pueden agregar aclaraciones vinculadas a cualquier comentario, incluidos los de decisiones y devoluciones. Los comentarios individuales no se editan ni eliminan; se mantiene la atención de observaciones según el rol existente.

### Datos y reglas de negocio

- [x] **Ubicación geográfica:** capturar y mostrar coordenadas opcionales de direcciones y trámites, con validación de rango y del par completo. Cada ubicación se representa por separado mediante un mapa incrustado de OpenStreetMap, sin clave API; las coordenadas se envían al proveedor externo al cargarlo. La latitud fuera del rango de proyección Web Mercator se muestra con sus coordenadas y un enlace al mapa, pero sin mapa incrustado.
- [x] **Pago estructurado:** se pueden registrar importe, moneda y fundamento del pago por separado, sin sustituir el texto de información de pago.
- [x] **Trazabilidad:** se registra un historial append-only de creación, cambios, eliminación y asociaciones para trámites, organizaciones, categorías, requisitos, usuarios, perfiles, referencias y revisiones. Root puede consultarlo en Django admin; la aplicación impide editarlo o eliminarlo. Por decisión del usuario, eliminar definitivamente un trámite elimina también sus eventos y revisiones. No se retroatribuyen registros históricos. El registro depende de las escrituras ORM observadas: SQL directo y operaciones masivas que evitan señales no quedan cubiertos.
- [x] **Contraseñas:** se conserva, por decisión del usuario, el codificador predeterminado de Django; no se exige bcrypt ni se migran las contraseñas existentes.
- [ ] **Fuente y datos oficiales:** revisar las 18 hojas del libro y completar o corregir instituciones, direcciones, tipo, requisitos, costos, ubicaciones y vínculos con información validada. Los registros importados conservan los datos originales, incluida su homoclave, pero la siembra de demostración infiere áreas y tipos y usa categorías y requisitos ficticios. No retirar los avisos ni presentar estos datos como oficiales hasta su validación.
- [ ] **Vínculos operativos:** obtener y verificar los vínculos oficiales y de formato para cada ficha; los botones ya existen y permanecen deshabilitados cuando faltan. La existencia de un vínculo no garantiza que el trámite pueda realizarse.
- [x] **Modelo y flujo:** se documentó la interpretación vigente en [modelo y flujo](doc/modelo-y-flujo.md). Estado explícito, una dirección por trámite, relaciones M:N reales y decisiones sobre comentarios, asociaciones y eliminación son coherentes con la implementación. No se modificaron datos ni permisos; SQL externo o operaciones masivas quedan fuera de la auditoría.

### Prototipo y diseño: alcance por validar

El [HTML de muestra](doc/sketch/stitch_gu_a_de_tr_mites_municipales/code.html) contiene datos ilustrativos y muchos enlaces `#`; no acredita que existan servicios oficiales ni define por sí solo sus integraciones. Confirmar con el Ayuntamiento el alcance, los destinos y los datos antes de implementar o publicar lo siguiente:

- [x] **Ficha enriquecida:** la plataforma admite criterios, restricciones, pasos y servicios relacionados con vínculos HTTP/HTTPS opcionales. Los campos están disponibles en captura, API, ficha, PDF y exportaciones; los datos verificados oficiales siguen pendientes y no se sembraron.
- [x] **Atención presencial y soporte:** el modelo y la configuración permiten dirección, coordenadas, enlace de mapa, horarios, teléfono y correo cuando estén disponibles. Los datos siguen opcionales y no se sembraron valores oficiales o demostrativos; los enlaces de mapa aceptan HTTP/HTTPS y se valida el correo.
- [x] **Ficha informativa en PDF:** por decisión del usuario, se ofrece una descarga informativa no oficial para trámites publicados; no sustituye el formato de solicitud ni acredita información oficial.
- [x] **Servicios externos o integrados:** ventanilla digital, citas, consulta de folio y seguimiento pueden exponerse como enlaces externos configurados por variables de entorno. El sistema no implementa cuentas ciudadanas, formularios, adjuntos, firma ni acuses propios; esos servicios requieren especificación y credenciales institucionales.
- [ ] **Navegación y enlaces institucionales:** la interfaz ya admite enlaces configurados por variables de entorno y no incluye destinos ficticios. Falta validar e incorporar los destinos autorizados de transparencia, privacidad, términos, normativa, quejas, pagos y contacto.
- [ ] **Accesibilidad, idiomas y diseño:** se incluye salto al contenido, nombres descriptivos, contraste alto persistente y texto grande. Falta validar navegación por teclado, lectores de pantalla y contraste real, completar la identidad institucional autorizada y decidir traducciones; no se activaron idiomas de demostración ni datos lingüísticos sin traducción verificada.

### Preparación y validación

- [ ] Ampliar las pruebas automatizadas de funciones aún pendientes o sujetas a definición institucional, incluidos sus permisos, ámbitos, validaciones, accesibilidad e integraciones. Ya hay pruebas Django para el flujo, exportaciones, permisos, auditoría y otras operaciones implementadas, además de pruebas de regresión del cliente.
- [ ] Validar recuperación operativa integral y pruebas de seguridad externas antes de prestar servicios reales. Ya se verifica PostgreSQL aislado, restauración en base temporal y respaldos comprimidos; el proxy HTTPS incluye encabezados HSTS, CSP, frame denial y permisos de navegador restrictivos, y PostgreSQL no expone puerto público. La auditoría CSRF, sesiones y permisos ya tiene pruebas automatizadas. Falta una revisión externa autorizada, prueba de restauración completa de negocio y respuesta formal ante incidentes. La disponibilidad de infraestructura no convierte el catálogo de demostración en información oficial.

### Estado documental y bloqueos externos

- **Búsqueda semántica:** queda pospuesta por falta de modelo local aprobado e infraestructura dedicada. La coincidencia textual sigue disponible.
- **Datos y vínculos oficiales:** no se completan ni se verifican registros, requisitos, costos o enlaces sin autorización institucional.
- **Accesibilidad:** se implementaron salto al contenido, nombres descriptivos, contraste alto y texto grande; falta una evaluación integral con teclado, lectores de pantalla, contraste automático y traducción autorizada.
- **Pruebas y despliegue:** pasan 90 pruebas Django, 24 pruebas Node y `npm run build`; GitHub Actions quedó verde para el commit `77a86ef`. Ese commit se desplegó en la EC2 de demostración por HTTPS/IP: API, HTML e imágenes reportan el mismo hash. En navegador se verificaron catálogo, búsqueda, ficha y mapa de OpenStreetMap (trámite 116). Se creó respaldo previo y no se sincronizaron fuentes oficiales. La instancia conserva 264 resultados cuya exactitud institucional aún debe validarse; esto no constituye aceptación ni release oficial.
- **Seguridad:** pasan pruebas de CSRF, permisos, sesiones y aislamiento funcional. Falta una revisión externa autorizada y un plan formal de restauración y respuesta a incidentes.
- **Datos ficticios:** están permitidos solo para demostración y deben conservarse etiquetados como no verificados.

## Variables configurables

Las siguientes variables deben apuntar a destinos oficiales confirmados por el Ayuntamiento. Si no están configuradas, el enlace no se muestra:

- `INSTITUCIONAL_TRANSPARENCIA_URL`
- `INSTITUCIONAL_PRIVACIDAD_URL`
- `INSTITUCIONAL_TERMINOS_URL`
- `INSTITUCIONAL_QUEJAS_URL`
- `INSTITUCIONAL_PAGOS_URL`
- `INSTITUCIONAL_CONTACTO_URL`
- `SERVICIO_VENTANILLA_URL`
- `SERVICIO_CITAS_URL`
- `SERVICIO_FOLIO_URL`
- `SERVICIO_SEGUIMIENTO_URL`

No deben añadirse URLs de demostración al archivo de producción. Los enlaces externos se abren en una pestaña nueva y los enlaces internos conservan la navegación del portal.

## Despliegue en Amazon EC2

`deploy/deploy.sh` y `deploy/remote-deploy.sh` automatizan el despliegue Docker sobre una instancia Ubuntu existente. El paquete de plantillas previo se conserva localmente, pero se excluye de Git porque contiene secretos prellenados; los scripts vigentes son los del directorio `deploy/`. Se puede usar un dominio DNS propio o una IPv4 pública con el certificado HTTPS de corta duración para IP. El despliegue usa PostgreSQL persistente, Gunicorn, Next.js y Caddy. No crea ni modifica instancias ni grupos de seguridad, y no utiliza contraseñas de sudo: el usuario SSH debe tener sudo sin interacción para instalar Docker cuando falte.

Antes de ejecutar:

1. Para TLS por dominio, asigna un DNS propio a la IP pública de EC2. Para TLS por IP, la IPv4 debe ser pública y estable; el certificado requiere que Caddy permanezca activo para renovarse. La herramienta verifica que `DOMAIN` o `PUBLIC_IP` coincida con `DEPLOY_HOST`.
2. Configura el grupo de seguridad de AWS con TCP 80 y 443 de entrada para el portal. Limita TCP 22 a la IP pública de administración que necesite conectarse. PostgreSQL no publica ningún puerto.
3. Usa una clave SSH privada guardada fuera del repositorio. Verifica la huella de la instancia y añádela a `~/.ssh/known_hosts`; la herramienta exige `StrictHostKeyChecking=yes`.
4. Comprueba que la instancia tiene recursos suficientes para construir las imágenes Next.js y Python, además de espacio para PostgreSQL y respaldos.

Desde la raíz del proyecto:

```bash
DEPLOY_HOST=DNS_PUBLICO_O_IP_EC2 \
DEPLOY_USER=ubuntu \
SSH_KEY_PATH="$HOME/.ssh/mi-clave-ec2.pem" \
DOMAIN=tramites.midominio.gob.mx \
bash deploy/deploy.sh
```

Para una instancia servida por IPv4:

```bash
DEPLOY_HOST=DNS_PUBLICO_O_IP_EC2 \
DEPLOY_USER=ubuntu \
SSH_KEY_PATH="$HOME/.ssh/mi-clave-ec2.pem" \
PUBLIC_IP=IP_PUBLICA \
SYNC_OFFICIAL_DATA=1 \
bash deploy/deploy.sh
```

La herramienta valida SSH y la clave de host, exige que los archivos de despliegue estén comprometidos y sin cambios locales, transfiere el código excluyendo claves, archivos `.env`, entornos virtuales, bases locales y dependencias, y genera secretos directamente en EC2 si faltan. Envía el hash completo del commit: `/api/health/` lo devuelve como `revision` y el HTML del cliente lo expone en `data-release-commit`. Siempre respalda la base antes de migrar, aplica migraciones, recopila archivos estáticos y verifica el portal y `/api/health/` sobre HTTPS. Si `SYNC_OFFICIAL_DATA=1`, también transfiere el XLS/PDF oficiales, ejecuta una simulación y luego sincroniza los registros después del respaldo. Si la base ya existía, conserva el volumen. El archivo de secretos persistente es `deploy/.env.production` en la instancia y no se transfiere desde el equipo local.

Al terminar, crea el primer administrador desde la instancia:

```bash
sudo docker compose \
  --env-file "$HOME/tramites-y-servicios/deploy/.env.production" \
  -f "$HOME/tramites-y-servicios/deploy/compose.production.yml" \
  exec api python manage.py createsuperuser
```

El despliegue no importa datos, no crea contraseñas predefinidas y no altera reglas de seguridad de AWS. Si el DNS, HTTPS, SSH verificado, Docker o sudo sin interacción no están listos, detente y resuelve ese requisito antes de ejecutar. Una instancia sin dominio configurado no es adecuada para iniciar sesión o probar la administración en producción.

Para una prueba pública temporal sin dominio, `deploy/compose.http-test.yml` y `deploy/Caddyfile.http-test` habilitan **solo el catálogo público por HTTP**. El proxy bloquea la administración y la API interna; las sesiones y cookies seguras no deben usarse por HTTP. Este modo es exclusivamente para pruebas, no ofrece privacidad ni integridad frente a intermediarios y debe retirarse al disponer de HTTPS. Para activarlo sobre un despliegue existente, desde la instancia:

```bash
cd "$HOME/tramites-y-servicios"
PUBLIC_IP=IP_PUBLICA sudo --preserve-env=PUBLIC_IP docker compose \
  --env-file deploy/.env.production -f deploy/compose.production.yml \
  -f deploy/compose.http-test.yml up --build -d
```

Para volver a HTTPS, usa únicamente `compose.production.yml` tras configurar un dominio y las variables correspondientes. No publiques los puertos del backend ni de PostgreSQL.

Para pruebas sin dominio, `deploy/compose.ip-https.yml` configura Caddy para obtener un certificado público de Let's Encrypt directamente para `PUBLIC_IP`. Los certificados de IP duran aproximadamente seis días y Caddy debe permanecer en ejecución con su volumen persistente para renovarlos automáticamente. La IP debe ser pública y estable, con los puertos 80 y 443 accesibles. Si la IP cambia, hay que actualizar la configuración y solicitar un nuevo certificado. Verifica siempre el certificado en el navegador; nunca continúes ante una advertencia de seguridad.

```bash
cd "$HOME/tramites-y-servicios"
sudo env PUBLIC_IP=IP_PUBLICA docker compose --env-file deploy/.env.production \
  -f deploy/compose.production.yml -f deploy/compose.ip-https.yml up -d
```

Los comandos `crear_usuarios_demo` y `restablecer_password USUARIO` generan contraseñas temporales y las imprimen una sola vez. Ejecuta los comandos directamente en una terminal SSH privada, no en registros compartidos. El primero crea `root_demo`, `subenlace_demo`, `enlace_demo` y `asesor_demo` y se niega a sobrescribir cuentas existentes; el subenlace y el enlace usan una dirección de ejemplo y su dependencia. El segundo cambia la contraseña sin borrar el usuario ni su historial. Cambia las contraseñas y desactiva estas cuentas al terminar las pruebas.

Si se guarda temporalmente la salida en `deploy/credenciales-demo.txt`, restringe el archivo al propietario y elimínalo después de guardar las contraseñas en un gestor seguro. El archivo está excluido de Git, del contexto Docker y de la transferencia de despliegue.

```bash
sudo docker exec -it deploy-api-1 python manage.py crear_usuarios_demo
sudo docker exec -it deploy-api-1 python manage.py restablecer_password root_demo
```

### Datos de demostración

`sembrar_demostracion` carga el Excel indicado, conserva cada fila original y publica copias **no verificadas** para pruebas. La institución se toma de la hoja; cuando falta en una fila se utiliza la única institución identificada en esa hoja. Los nombres de áreas derivan de las claves y no son nombres oficiales; cuando no existe clave se indica que el área no está especificada. El tipo se infiere del nombre y debe revisarse. Las categorías y el requisito identificados como ejemplos son ficticios; los requisitos del libro se conservan sin verificar. Cada descripción incluye una advertencia persistente y el modo HTTP muestra un aviso en todas las páginas.

El comando es idempotente para un mismo archivo y no modifica conversiones existentes. Para libros modificados, la importación considera las filas una fuente nueva, por lo que pueden duplicarse registros. No uses estos datos para trámites reales: deben revisarse y sustituirse antes de operar el servicio oficial.

```bash
server/.venv/bin/python server/manage.py sembrar_demostracion "doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx"
```

### Sincronización de fuentes oficiales

`sincronizar_fuentes_oficiales` combina las filas municipales del XLS y los modelos del acuerdo PDF. El PDF es la fuente prioritaria de los modelos y sus campos; el XLS aporta las dependencias y los datos complementarios. Normaliza acentos y puntuación para reconocer coincidencias exactas, conserva cada fila original como `RegistroImportado` y relaciona todas las fuentes con el trámite. Las coincidencias exactas se fusionan, y los registros sin contraparte se agregan por separado. La dependencia de los modelos PDF se resuelve con una correspondencia explícita a las instituciones responsables del XLS, con excepciones por trámite en las temáticas que abarcan varias áreas; la temática se conserva como categoría independiente. Los modelos de Catastro conservan esa sección de origen, aunque su temática oficial sea «Gestión del Ayuntamiento». Una institución vacía en una fila del XLS solo se completa cuando las demás filas de su hoja identifican una única institución; si hay más de una posible, la sincronización se detiene.

La dirección y coordenadas corresponden a la sede general del Palacio Municipal (Calle Central y 2.ª Norte S/N, Centro, C.P. 29000; 16.755348, -93.115470). No sustituyen la dirección particular de las unidades que atienden en otra sede. El vínculo de cada modelo apunta al Catálogo Único; comprueba el vínculo antes de operar si el nombre del modelo difiere del publicado.

El comando requiere `pdftotext` (`poppler-utils`, incluido en la imagen de API). Primero simula y revierte todos los cambios; después ejecútalo contra la base deseada para sincronizar:

```bash
python manage.py sincronizar_fuentes_oficiales \
  "../doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx" \
  "../doc/data_font/Acuerdo de adopción Integral Municipal.pdf" --dry-run
python manage.py sincronizar_fuentes_oficiales \
  "../doc/data_font/Formato municipio de Tuxtla Gutierrez (1).xlsx" \
  "../doc/data_font/Acuerdo de adopción Integral Municipal.pdf"
```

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

El selector **Agrupar por** organiza los resultados de la página actual por dependencia, dirección o categoría, sin modificar los filtros ni la paginación. Un trámite con varias categorías aparece en cada una; los que no tienen categoría se muestran en **Sin categoría**.

En cada ficha publicada, **Iniciar trámite en línea** abre el vínculo oficial y **Descargar formato de solicitud** abre el vínculo del formato. Si falta alguno, su botón se muestra deshabilitado hasta que se registre el vínculo correspondiente.

La lista de requisitos permite marcar los documentos preparados e imprimir la ficha. La selección es temporal, no se guarda ni constituye una solicitud.

La ficha publicada también permite descargar un PDF informativo no oficial mediante `GET /api/tramites/{id}/ficha-pdf/`. Incluye los datos disponibles, categorías, requisitos y vínculos; no sustituye el formato de solicitud ni constituye un documento oficial. Si `CATALOGO_DATOS_DEMO=1`, incluye el aviso de datos de demostración no verificados. El servidor necesita las fuentes DejaVu Sans y DejaVu Sans Bold en `/usr/share/fonts/truetype/dejavu/` (paquete `fonts-dejavu-core` en Debian/Ubuntu, incluido en la imagen Docker). Si el contenido tiene caracteres no admitidos por la fuente o fuera del plano Unicode básico, la descarga informa el error y se puede usar la impresión desde el navegador.

La gestión se encuentra en `http://localhost:3000/gestion/`. Inicia sesión con una cuenta interna de Django; Next.js redirige localmente `/admin/`, `/api/` y `/static/` al backend para conservar el mismo origen y la protección CSRF. Usa el mismo host (`localhost` o `127.0.0.1`) durante toda la sesión. En producción, el proxy dirige esas rutas al backend y la sesión requiere HTTPS.

En gestión, el subenlace puede configurar nombre, siglas, ubicación y contacto de su dirección; el enlace puede configurar nombre y siglas de su dependencia. Estos cambios se reflejan inmediatamente en las fichas públicas y se registran en el historial administrativo. Cambiar siglas no modifica las homoclaves existentes, pero sí afecta a las nuevas.

Las coordenadas se capturan opcionalmente como latitud y longitud en grados decimales (hasta seis decimales); ambas deben proporcionarse o eliminarse juntas. Las coordenadas de la dirección y las del trámite se muestran por separado para no suponer que son el mismo lugar. Un cambio en las coordenadas del trámite sigue el flujo de revisión; las de la dirección se actualizan inmediatamente en sus fichas. Se incluyen en CSV y Excel. No se asignan coordenadas automáticamente: deben verificarse antes de publicarse.

El importe de pago y su moneda son opcionales, pero deben indicarse o eliminarse juntos; el importe admite cero y no puede ser negativo ni coexistir con «no genera pago». La moneda se captura como tres letras mayúsculas; se valida el formato, no su vigencia oficial. El fundamento del pago y el texto descriptivo se conservan por separado. Estos datos se muestran cuando están registrados y se incluyen en las exportaciones; requieren revisión y no se infieren del libro.

Root puede usar **Matriz de vínculos** para listar y buscar registros y editar el vínculo oficial, el del formato y las referencias normativas de cada trámite. Cada referencia tiene nombre y URL HTTP o HTTPS, y se añade, modifica o quita sin alterar el fundamento jurídico de texto libre. Los enlaces normativos también aparecen en la ficha publicada y en las exportaciones. Un cambio efectivo en un registro que no esté en borrador requiere confirmación y lo devuelve a borrador; si estaba publicado, deja de aparecer hasta que complete de nuevo el flujo de revisión. No se asignan referencias automáticamente: deben verificarse antes de publicarse.

Desde **Organizaciones**, root puede buscar, crear, editar y eliminar dependencias y direcciones sin referencias protegidas. Los cambios se reflejan inmediatamente en los trámites asociados: mover una dirección a otra dependencia cambia el ámbito de los enlaces, pero no reescribe las homoclaves existentes. El menú pide confirmación antes de aplicar cambios. Desde **Usuarios y roles**, root puede crear, modificar, desactivar o eliminar cuentas, asignar roles y ámbitos y cambiar contraseñas. Las cuentas con referencias protegidas deben desactivarse en lugar de eliminarse.

En la ficha interna se muestra el último usuario registrado al editar el trámite o cambiar su estado; las actualizaciones sin cambios y los comentarios no modifican ese dato. Los registros anteriores a esta función o modificados por procesos externos pueden mostrar «Usuario no registrado». El usuario referenciado queda protegido frente a eliminación y puede desactivarse. El dato también se incluye en las exportaciones.

La importación es idempotente para un mismo archivo, identificado por su contenido. Si se modifica el libro, se conservará como una nueva fuente para revisión.

## Configuración y revisión

1. Inicia sesión en la administración con el superusuario creado. Este usuario actúa como root.
2. Crea las dependencias y sus direcciones, con sus respectivas siglas. Crea los usuarios internos, activa **Es staff** y asígnales un **Perfil de acceso**: subenlace con dirección, enlace con dependencia o asesor sin ámbito asignado. Los perfiles no otorgan acceso al catálogo de usuarios.
3. En **Registros importados para revisión**, abre un registro y usa **Convertir a borrador**. Selecciona la dirección y si es trámite o servicio. La fuente sigue disponible para cotejar la homoclave y demás datos originales. Revisa y completa el borrador; los requisitos del Excel se conservan como texto, sin interpretar automáticamente los costos.
4. En **Gestión interna**, el subenlace captura o edita el registro y lo envía al enlace. El enlace lo envía a revisión final o lo devuelve con una observación. El asesor publica, devuelve o retira la publicación con un comentario. También se puede realizar la revisión desde Django admin.
5. Cada participante autorizado puede añadir comentarios independientes; estos quedan pendientes y no cambian por sí solos el estado del trámite. El subenlace de la dirección, el enlace de la dependencia o root pueden atenderlos. Las observaciones deben marcarse como atendidas antes de enviar o volver a enviar. Al editar un trámite en cualquier etapa, vuelve a borrador y deja de ser público; debe pasar nuevamente por el flujo de revisión.

El subenlace solo accede a trámites de su dirección, el enlace a los de su dependencia y el asesor a todos. Root puede administrar usuarios y entidades y ejecutar las decisiones de revisión. Desde **Categorías y requisitos**, root puede buscar, crear, editar o eliminar elementos compartidos; subenlace solo puede consultarlos y crearlos. Una edición efectiva reinicia la revisión de todos los trámites asociados y retira los publicados; eliminar también quita las asociaciones. La pantalla advierte y solicita confirmación, y registra la acción y su efecto en el historial. En el panel Django, los elementos asociados son de solo lectura y deben administrarse desde este menú.

Los comentarios del historial no se editan ni eliminan individualmente. Asesor y root pueden añadir aclaraciones vinculadas al comentario original, incluidas las decisiones y devoluciones; estas no cambian el estado del trámite ni atienden la observación. Subenlace, enlace y root conservan sus permisos para atender observaciones. Como excepción, eliminar definitivamente un trámite también elimina su historial y aclaraciones.

En la gestión y la lista administrativa, asesor y root pueden descargar todos los trámites en CSV, Excel u ODS, sin cuentas externas. No se crea ni actualiza ninguna hoja en Google automáticamente. El CSV agrega un apóstrofo a texto que podría interpretarse como fórmula; Excel y ODS guardan esos textos como cadenas. Si un campo supera el límite de Excel o contiene caracteres incompatibles, la exportación informa el problema y se puede usar CSV.

## API interna

La API interna usa la sesión de Django, no credenciales ni tokens en la URL. Inicia sesión en la administración y consulta `GET /api/interno/csrf/` para obtener la cookie `csrftoken`; incluye su valor en el encabezado `X-CSRFToken` en las solicitudes POST, PUT, PATCH y DELETE. Estas rutas están pensadas para clientes en el mismo origen; todavía no hay configuración de CORS ni autenticación para clientes de terceros.

- `GET /api/interno/sesion/`: usuario y rol de la sesión interna.
- `GET /api/interno/tramites/` y `GET /api/interno/tramites/{id}/`: registros visibles para el perfil, con acciones permitidas, permisos y número de observaciones pendientes. La lista está paginada y admite filtros `q`, `estado` y `pendientes=1`.
- `POST /api/interno/tramites/`: crea un borrador; `direccion` es el ID de una dirección permitida y `tipo` es `tramite` o `servicio`. Opcionalmente `categorias` y `requisitos` reciben arreglos de IDs. Solo subenlace y root pueden crear.
- `PATCH` o `PUT /api/interno/tramites/{id}/`: modifica datos del trámite. Un cambio efectivo lo devuelve a borrador y registra la edición; una actualización sin cambios conserva el estado. Dirección, estado, homoclave, autor y origen no se pueden modificar por esta vía.
- `DELETE /api/interno/tramites/{id}/`: root puede eliminar; un subenlace solo puede eliminar sus propios borradores o registros devueltos.
- `GET /api/interno/direcciones/`: direcciones visibles para el perfil. `GET` y `POST /api/interno/categorias/` y `/api/interno/requisitos/`: consulta de catálogos y creación por subenlace o root. Las listas están paginadas.
- `POST /api/interno/observaciones/{id}/aclaraciones/`: asesor o root agregan `{ "comentario": "..." }` al historial, vinculado a una revisión que tenga comentario; no modifica ni atiende el original.
- `GET` y `POST /api/interno/catalogos/categorias/` y `/api/interno/catalogos/requisitos/`, y `GET`, `PATCH`, `PUT` y `DELETE` con `/{id}/`: administración exclusiva de root, con búsqueda, paginación y recuento de trámites asociados. Al modificar o eliminar se reinicia la revisión de los trámites afectados; la eliminación desasocia el elemento.
- `PATCH /api/interno/matriz/{id}/`: root modifica los vínculos operativos y/o `referencias_normativas`, una lista ordenada de objetos con `nombre` y `vinculo`; enviar una lista vacía quita las referencias. Los cambios efectivos siguen el flujo de revisión.
- `GET` y `POST /api/interno/organizaciones/dependencias/` y `/api/interno/organizaciones/direcciones/`: lista paginada y creación exclusiva de root; admiten `?search=`. `GET`, `PATCH`, `PUT` y `DELETE` en las rutas con `/{id}/` consultan o administran cada organización. Una dirección recibe el ID de su `dependencia`. Las eliminaciones con referencias protegidas devuelven 409; las operaciones se registran en el historial administrativo.
- `GET` y `PATCH /api/interno/mi-organizacion/`: consulta y actualización de la dirección asignada al subenlace o de la dependencia asignada al enlace. Solo se aceptan sus campos configurables; no permite cambiar el ámbito.
- `GET /api/interno/tramites/{id}/revisiones/`: historial y observaciones. `POST` con `comentario` crea una observación pendiente sin cambiar el estado.
- `POST /api/interno/tramites/{id}/transiciones/`: objeto JSON con `accion` y `comentario`. Las acciones son `enviar`, `validar`, `devolver_enlace`, `publicar`, `devolver_asesor` y `retirar`; se verifican el rol, el estado, el ámbito y los comentarios requeridos.
- `POST /api/interno/observaciones/{id}/atender/`: marca una observación como atendida por el subenlace o enlace dentro de su ámbito, o por root.
- `GET /api/interno/usuarios/` y `GET /api/interno/usuarios/{id}/`: consulta exclusiva de root, con paginación y búsqueda opcional `?search=`.
- `POST /api/interno/usuarios/`: crea una cuenta con `username`, `password` y `rol`. Los roles son `root`, `subenlace`, `enlace` y `asesor`; subenlace requiere el ID `direccion`, enlace requiere el ID `dependencia`, y los otros roles no aceptan ámbitos. Se habilita automáticamente el acceso de staff. El inicio de sesión usa `username`.
- `PATCH` o `PUT /api/interno/usuarios/{id}/`: actualiza nombre, apellido, correo, estado, contraseña o rol y ámbito. Para cambiar el rol, proporciona el ámbito correspondiente al nuevo rol. `is_active: false` desactiva la cuenta. Las contraseñas se validan y nunca aparecen en las respuestas; al restablecer la contraseña de otra persona, sus sesiones anteriores dejan de ser válidas.
- `DELETE /api/interno/usuarios/{id}/`: elimina una cuenta sin referencias protegidas; si tiene trámites o revisiones asociados devuelve 409 y puede desactivarse en su lugar.

Estas operaciones de usuarios solo son accesibles a root y se registran en el historial administrativo sin guardar la contraseña. La API impide que root se elimine, desactive o quite su propio rol. Para retirar el rol root de otra cuenta, primero deben eliminarse sus grupos y permisos explícitos si los tiene. Estas protecciones aplican a la API; Django admin conserva sus permisos independientes.

## Pruebas

```bash
cd server && .venv/bin/python manage.py test catalogo
cd ../client && npm run build
node --test tests/detail-links.test.mjs
```
