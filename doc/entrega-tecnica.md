# Paquete de entrega técnica

| Campo | Valor |
|---|---|
| Producto | Plataforma Digital de Trámites y Servicios del Ayuntamiento Municipal de Tuxtla Gutiérrez |
| Tipo de documento | Guía de transferencia técnica y operación |
| Versión de esta guía | 1.4 |
| Estado | Borrador de entrega para revisión y aceptación institucional |
| Fecha de revisión | 14 de diciembre de 2026 |
| Responsable receptor | Departamento de Tecnología del Ayuntamiento (por confirmar) |

## 1. Propósito y alcance

Esta guía organiza la documentación y los procedimientos necesarios para que el equipo de Tecnología del Ayuntamiento pueda revisar, configurar, validar, desplegar y mantener la plataforma en infraestructura y dominio institucionales. Comprende los módulos de cliente, servidor, administración, importación/exportación y automatizaciones de operación.

La guía complementa, no reemplaza ni elimina, los documentos funcionales, diagramas, fuentes y decisiones existentes. Si una regla descrita aquí difiere de una fuente de mayor autoridad, se debe registrar y resolver la discrepancia antes de modificar el sistema:

1. Reglas y datos aprobados por el Ayuntamiento.
2. Comportamiento implementado y probado en el código de la versión que se pretende liberar.
3. Decisiones de producto documentadas, incluidas las de [modelo y flujo](modelo-y-flujo.md).
4. Historias de usuario, diagramas y prototipos originales, que pueden describir propuestas anteriores.

Esta entrega no certifica por sí sola la exactitud jurídica o institucional del catálogo, el cumplimiento de una norma de accesibilidad ni la aceptación de producción por parte del Ayuntamiento.

## 2. Estado de la entrega y control de versiones

### 2.1 Estado revisado

- El commit de ejecución del candidato es `77a86ef3ce0e032461e7b71d77ca3197651507a7`. La segunda ejecución de GitHub Actions terminó verde para ese commit. Se desplegó el 14 de diciembre de 2026 en la EC2 de demostración por HTTPS/IP; `/api/health/`, el atributo `data-release-commit` del HTML y las etiquetas OCI de API y web informan el mismo hash.
- El manifiesto de Next.js declara la versión `0.1.0` y el paquete como privado; esto no constituye una versión oficial del producto.
- Se creó un respaldo PostgreSQL previo a las migraciones. La prueba desde navegador confirmó catálogo y búsqueda, además de la ficha 116 con coordenadas `16.755348, -93.115470`, marcador y enlace a OpenStreetMap. No se ejecutó una prueba E2E completa de gestión interna.
- La instancia mostró 264 resultados; no se modificaron ni sincronizaron sus datos. Su veracidad y aprobación institucional no se han certificado.
- El XLSX municipal está versionado, pero el PDF del acuerdo y su DOCX permanecen locales, sin seguimiento en Git, pendientes de aprobación para su distribución. La sincronización de datos oficiales debe permanecer desactivada hasta resolverlo.
- No se declara aquí un tag, paquete binario ni imagen publicada en un registry; tampoco existe una release oficial de GitHub. La primera release requiere la aprobación descrita en la sección 10.

### 2.2 Política de versionado recomendada

Adoptar SemVer para las releases del producto después de acordar una versión inicial con el propietario institucional:

- `MAJOR`: cambios incompatibles en API, datos, permisos o flujo.
- `MINOR`: funcionalidad nueva compatible.
- `PATCH`: corrección compatible.

Cada release debe identificar un commit inmutable, fecha, versión de aplicación, migraciones incluidas, pruebas, cambios operativos, respaldo y procedimiento de reversa. Mantener el historial de esta guía en su tabla de cambios; las versiones publicadas no se reescriben, se agregan entradas nuevas. No crear `v1.0.0` ni describir el producto como liberado hasta completar aprobación y criterios de aceptación.

| Versión | Fecha | Cambio |
|---|---|---|
| 1.4 | 2026-12-14 | Registra CI verde, despliegue por IP y verificación de revisión/mapa en EC2. |
| 1.3 | 2026-12-13 | Actualiza el estado de publicación, CI, paridad de EC2 y fuentes oficiales pendientes. |
| 1.2 | 2026-12-13 | Documenta la identificación de commit en despliegues y los resultados de validación del candidato. |
| 1.1 | 2026-12-13 | Añade instrucciones para modificar y validar los estilos de la interfaz. |
| 1.0 | 2026-12-13 | Primera guía consolidada de transferencia, operación y preparación de release. |

## 3. Producto y alcance funcional

La plataforma publica un catálogo municipal de trámites y servicios, y proporciona una herramienta interna para capturar, revisar y mantener esos registros. La publicación se controla mediante roles, ámbitos y transiciones. Los servicios externos municipales se enlazan cuando el Ayuntamiento proporciona y valida sus direcciones; no se presuponen integraciones transaccionales.

### 3.1 Requerimientos principales

| ID | Requerimiento | Módulo | Criterio de aceptación para la entrega |
|---|---|---|---|
| RF-01 | Consultar trámites publicados, buscar y filtrar por dependencia, dirección o categoría. | Cliente público / API pública | Solo los publicados son visibles; los filtros y enlaces corresponden al registro seleccionado. |
| RF-02 | Consultar una ficha con requisitos, pasos, horarios, contacto, pagos, ubicación y vínculos disponibles. | Cliente público / servidor | Los campos opcionales vacíos no se presentan como información confirmada; los datos se validan con el área responsable. |
| RF-03 | Capturar y corregir registros dentro del ámbito asignado. | Gestión interna | El rol y ámbito limitan las lecturas y escrituras; cualquier edición sustantiva reinicia la revisión. |
| RF-04 | Revisar, devolver con observaciones, atender comentarios y publicar. | Flujo interno | Las transiciones validan estado, rol, ámbito y comentarios requeridos; se conserva el historial. |
| RF-05 | Administrar organizaciones, usuarios, categorías, requisitos y vínculos normativos. | Herramientas root | Acceso exclusivo conforme a permisos; los cambios asociados respetan el flujo y la trazabilidad. |
| RF-06 | Importar fuentes tabulares/documentales y cotejarlas antes de publicar. | Automatizaciones de datos | Se conserva el origen; la importación no convierte automáticamente la información en oficial o publicada. |
| RF-07 | Exportar registros internos y descargar una ficha PDF informativa. | API / cliente | Permisos, formatos y advertencias se verifican; el PDF informativo no se confunde con un formato oficial. |
| RF-08 | Desplegar sobre HTTPS con base persistente y una comprobación de salud. | Operación | Se validan dominio/IP, certificado, salud web/API, persistencia, respaldo y acceso administrativo. |
| RNF-01 | Proteger sesiones, secretos, datos y endpoints de gestión. | Todos | No se despliegan secretos en Git; gestión interna requiere HTTPS, autenticación, CSRF y autorización. |
| RNF-02 | Mantener experiencia adaptable y controles básicos de accesibilidad. | Cliente | Revisar escritorio/móvil, teclado, lector de pantalla y contraste antes de aceptar. |
| RNF-03 | Facilitar recuperación y mantenimiento. | Operación | Respaldos cifrados o protegidos, restauración probada, migraciones versionadas y responsables asignados. |

La búsqueda semántica permanece fuera del alcance implementado descrito en la documentación previa. La búsqueda disponible es textual. Las historias originales y su estado detallado se conservan en [funcionalidades documentadas](funx_doc/documentar_funcionalidades.md) y en la sección Pendientes del README.

### 3.2 Roles y permisos

| Perfil | Ámbito operativo |
|---|---|
| Visitante | Consulta registros publicados y sus fichas. |
| Subenlace | Captura y edita registros de su dirección, comenta, atiende observaciones autorizadas y reenvía a revisión. |
| Enlace | Revisa registros de su dependencia, valida o devuelve con observación. |
| Asesor | Revisa el catálogo, publica, devuelve o retira publicaciones; consulta y exporta registros según permisos. |
| Root | Administra organizaciones, usuarios, catálogos compartidos, matriz y configuración global. |

El superusuario de Django funciona como administrador raíz. Las cuentas de personal requieren configuración institucional; no distribuir contraseñas de demostración ni crear usuarios con claves compartidas para producción.

## 4. Diseño y arquitectura

### 4.1 Componentes

```text
Navegador público o personal
            |
       HTTPS :443
            |
    Caddy (proxy y TLS)
      /             \
 Next.js          Django REST
 :3000             Gunicorn :8000
                       |
                  PostgreSQL :5432
```

Los servicios se definen en `deploy/compose.production.yml`. La red de datos es interna; la base no publica un puerto al exterior. Caddy termina TLS y reenvía `/api/`, `/admin/` y `/static/` al backend; el resto se atiende desde Next.js. En desarrollo Next.js usa rewrites del mismo origen para API, administración y estáticos.

### 4.2 Tecnologías y requisitos técnicos

- Cliente: Next.js 15, React 19, Node.js 20.
- Servidor: Python 3.12, Django 5.2, Django REST Framework 3.16, Gunicorn.
- Persistencia: PostgreSQL 16 en despliegue; SQLite se usa en desarrollo y pruebas locales.
- Contenedores: Docker Compose; imágenes de ejecución para cliente y API definidas en `deploy/docker/`.
- Proxy/TLS: Caddy 2.10.
- PDF y datos: ReportLab, OpenPyXL, odfpy, `poppler-utils` para leer el PDF fuente.
- Ubicación: mapa externo basado en OpenStreetMap; el navegador puede comunicar IP y coordenadas al proveedor al cargar el mapa.

Usar las versiones fijadas o acotadas por los manifiestos y lockfiles del commit de release. La infraestructura institucional debe confirmar disponibilidad, respaldo, monitoreo, DNS, certificados, firewall y capacidad de almacenamiento; este repositorio no fija una dimensión certificada de producción.

### 4.3 Modelo y flujo de negocio

El modelo incluye dependencias, direcciones, perfiles, trámites/servicios, categorías, requisitos, referencias normativas, revisiones, registros importados y auditoría. Un trámite pertenece a una dirección, y puede relacionarse con categorías, requisitos y fuentes múltiples.

Estados vigentes: `borrador`, `revision_dependencia`, `revision_final`, `rechazado` (devuelto a corrección) y `publicado`. El flujo general es:

```text
Borrador -> Revisión de dependencia -> Revisión final -> Publicado
    ^                 |                       |
    |                 +-- devolución --------+
    +-- edición o devolución/retirada según transición autorizada
```

La edición efectiva retira de publicación y reinicia el flujo. Comentarios de revisión y aclaraciones son trazables; no se deben editar directamente en base de datos. Para restricciones y casos de eliminación, consultar [modelo y flujo](modelo-y-flujo.md), que refleja la implementación vigente frente a diagramas anteriores.

### 4.4 Diseño visual y experiencia

La interfaz usa el logotipo y acento dorado de referencia institucional descritos en [identidad visual](identidad-visual.md). La imagen se solicita al dominio oficial municipal; debe confirmarse con el Ayuntamiento el permiso, disponibilidad y estrategia de alojamiento institucional antes de una operación de largo plazo. Existen controles de alto contraste y tamaño de texto; no equivalen a una certificación integral de accesibilidad.

## 5. Módulos, funcionamiento e interfaces

| Módulo | Responsabilidad | Entrada principal / ubicación |
|---|---|---|
| Catálogo público | Listado, búsqueda, filtros, agrupación, navegación y fichas publicadas. | `/` y `/tramites/{id}/` en Next.js. |
| Ficha de trámite | Requisitos, descripción extendida, pago, mapa, referencias, enlaces y descarga informativa PDF. | Cliente Next.js y `/api/tramites/{id}/`. |
| Accesibilidad e identidad | Preferencias de presentación, diseño responsive, logotipo y estilos institucionales. | `client/app/accesibilidad.js`, hojas de estilo y layout. |
| Gestión de captura | Sesión interna, lista paginada, formularios, edición, comentarios, transiciones y bandeja. | `/gestion/` y `/api/interno/`. |
| Administración de organizaciones | Dependencias, direcciones, sedes, contacto y preferencias permitidas por rol. | `/gestion/organizaciones/`. |
| Administración de catálogos | Categorías y requisitos compartidos, con efectos sobre trámites asociados. | `/gestion/catalogos/`. |
| Administración de usuarios | Cuentas, rol, ámbito, activación y cambio de contraseña por root. | `/gestion/usuarios/` y API interna. |
| Matriz de vínculos | Edición de enlaces operativos y referencias normativas. | API interna de matriz y pantallas de gestión correspondientes. |
| API pública | Catálogo, detalle, filtros, organizaciones, categorías, PDF y salud. | Prefijo `/api/`. |
| API interna y Django admin | Operaciones autenticadas, CSRF, permisos, ámbito, revisiones y configuración. | `/api/interno/` y `/admin/`. |
| Importación y sincronización | Carga de XLS/PDF, revisión de fuentes, conversión y sincronización explícita. | Comandos Django de gestión. |
| Exportación | CSV, XLSX y ODS de registros internos autorizados. | Gestión y endpoints administrativos. |
| Auditoría | Eventos de cambios ORM con actor y valores antes/después cuando aplica. | Django admin, acceso root. |
| Despliegue | Transferencia SSH, construcción, respaldo, migración, publicación y pruebas HTTP(S). | `deploy/deploy.sh`, `deploy/remote-deploy.sh`, Compose. |

Las rutas detalladas, métodos, payloads, respuestas y protecciones de API se mantienen en el README y en `server/catalogo/urls.py`; esta guía resume el contrato para facilitar el traspaso. La API interna está diseñada para mismo origen y no ofrece CORS ni autenticación para integraciones de terceros.

## 6. Desarrollo e implementación

### 6.1 Estructura relevante del repositorio

```text
client/                 Aplicación Next.js, componentes y pruebas del cliente
server/config/          Configuración Django y rutas generales
server/catalogo/         Dominio, API, administración, importación y pruebas
server/catalogo/migrations/
                        Evolución versionada del esquema
deploy/                 Compose, Caddy, scripts y ejemplos de configuración
doc/                    Fuentes funcionales, diagramas y guías
dev_tools/              Plantillas de referencia; no son parte del runtime
```

### 6.2 Preparación local

Requisitos: Python 3.12 o superior, Node.js 20 o superior y npm. Desde la raíz:

```bash
python3 -m venv server/.venv
server/.venv/bin/pip install -r server/requirements.txt
cd server
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

En otra terminal:

```bash
cd client
npm ci
npm run dev
```

La interfaz de desarrollo estará en `http://localhost:3000`; el API y Django admin se exponen localmente en el puerto 8000. Mantener un mismo hostname durante el inicio de sesión para evitar diferencias de cookie/CSRF. Para cargar datos, seguir las instrucciones de importación y demostración del README; no cargar datos de prueba en una base de producción.

### 6.3 Cambios de esquema y código

1. Desarrollar sobre una rama de trabajo y mantener los cambios separados por alcance.
2. Modificar modelos y generar/revisar migraciones con `python manage.py makemigrations`.
3. Verificar migración hacia delante, restricciones, permisos y datos existentes; nunca editar migraciones ya aplicadas en entornos compartidos.
4. Actualizar pruebas, comportamiento de API y documentación relacionada.
5. Construir el cliente y ejecutar suites del servidor y cliente antes de solicitar revisión.
6. Desplegar el commit inmutable aprobado en staging; validar migración, flujos y restauración antes de producción.

La automatización de producción ejecuta `migrate --noinput`. No desplegar una migración no revisada ni confiar en una reversa automática del esquema. Para cambios destructivos, dividir la migración en etapas compatibles y definir transformación/restauración con el responsable de datos.

## 7. Automatizaciones y operaciones por comando

No se identifica un planificador (cron, Celery u otro) ni procesos en segundo plano configurados en este repositorio. Las automatizaciones siguientes son comandos explícitos u operaciones disparadas por despliegue; no se ejecutan periódicamente por defecto.

| Automatización | Función y precaución |
|---|---|
| `deploy/deploy.sh` | Valida host, DNS/IP, SSH y clave conocida; transfiere archivos excluyendo secretos y dependencias locales; inicia el despliegue remoto y comprueba web/API. Ejecutar por decisión del operador. |
| `deploy/remote-deploy.sh` | Prepara configuración protegida, construye imágenes, inicia PostgreSQL, espera disponibilidad, crea respaldo, aplica migraciones y levanta servicios. La sincronización de fuentes es opcional y explícita. |
| `importar_excel <archivo>` | Importa filas a la bandeja de revisión; no equivale a aprobación ni publicación. |
| `sembrar_demostracion <archivo>` | Genera datos marcados como no verificados para pruebas; no ejecutar para el catálogo institucional en vivo. |
| `sincronizar_fuentes_oficiales <xlsx> <pdf> --dry-run` | Simula validación y cambios sin persistirlos; revisar salida antes de autorizar la ejecución real. |
| `sincronizar_fuentes_oficiales <xlsx> <pdf>` | Aplica la sincronización. Respaldar previamente y validar coincidencias/ambigüedades con el dueño de datos. |
| `crear_usuarios_demo` | Crea usuarios temporales para pruebas e imprime contraseñas; solo entornos controlados, salida no debe ir a logs compartidos. |
| `restablecer_password <usuario>` | Emite/restablece una contraseña; ejecutar en terminal privada y entregar por canal institucional seguro. |
| Health check `/api/health/` | Confirma disponibilidad de API y conexión a base mediante `SELECT 1`, y devuelve la revisión `APP_RELEASE_COMMIT`; no confirma que catálogo, autenticación, DNS o integraciones funcionen. |

Las operaciones de importación, sincronización, creación de cuentas y despliegue deben contar con un responsable, autorización, respaldo si afectan datos y evidencia de ejecución. No ejecutar repetidamente con fuentes modificadas sin entender la idempotencia y las reglas de conciliación descritas en el README.

## 8. Pruebas y criterios de calidad

### 8.1 Comandos disponibles

Desde la raíz, para el código de la rama/commit que se evalúa:

```bash
cd server && .venv/bin/python manage.py test catalogo
cd ../client && npm run build
node --test tests/detail-links.test.mjs
```

El último comando corre desde `client/` (la ruta de prueba es relativa al directorio del cliente). Para las pruebas de sincronización PDF se requiere `poppler-utils` (`pdftotext`); el workflow de CI también instala `fonts-dejavu-core`, igual que la imagen API. La CI pasó para el commit `77a86ef3ce0e032461e7b71d77ca3197651507a7`. No usar resultados de una rama o copia de trabajo diferente al commit que se va a desplegar.

### 8.2 Matriz mínima de aceptación

| Área | Verificación requerida |
|---|---|
| Cliente público | Búsqueda, filtros, agrupación, paginación, ficha, PDF, enlaces ausentes, errores API, móvil y escritorio. |
| Roles y seguridad | Visitante sin acceso interno; subenlace y enlace restringidos a ámbito; asesor/root según permisos; CSRF; cookies seguras por HTTPS. |
| Flujo | Borrador, envío, validación, devolución con comentario, atención de observaciones, reenvío, publicación y retiro. Confirmar que ediciones efectivas retiran de catálogo. |
| Datos | Validación de coordenadas, campos de pago, referencias y URLs; importación no publica automáticamente; advertencia visible para datos demo. |
| Exportación | CSV, Excel y ODS con todos los registros permitidos, textos seguros frente a fórmulas y datos extendidos. |
| Persistencia | Migración limpia y actualización de copia; restricciones de PostgreSQL; relaciones/auditoría; ausencia de pérdida de datos preexistentes. |
| Operación | Compose válido, servicios saludables, TLS correcto, `/` y `/api/health/`, reinicio de contenedores, respaldo y restauración verificada. |
| Accesibilidad | Teclado, foco visible, etiquetas, lector de pantalla, contraste y zoom; registrar resultados y defectos. |
| Navegador | Flujos completos en navegadores soportados sobre dominio/IP de staging; no confundir pruebas localhost con producción. |

La ejecución de las pruebas unitarias no sustituye pruebas de aceptación institucional, evaluación de seguridad ni validación de contenido oficial. La CI de [GitHub Actions](../.github/workflows/ci.yml) ejecuta las suites backend, migraciones y cliente en cambios a `main` y pull requests. Adjuntar el resultado verde correspondiente al hash de release, informe de aceptación y evidencia de contenido validado.

## 9. Implementación, despliegue y recuperación

### 9.1 Responsabilidades del área receptora

El Ayuntamiento o proveedor autorizado debe suministrar y aprobar:

- Dominio institucional, DNS y titularidad del certificado.
- Cuenta de infraestructura, accesos nominales y procedimiento de baja.
- Instancia Linux compatible, almacenamiento persistente, recursos y plan de crecimiento.
- Reglas de red: entrada TCP 443 y, para emisión/renovación de certificados, TCP 80; SSH limitado a IPs administrativas. No exponer PostgreSQL ni puertos internos.
- Almacenamiento y retención de respaldos, cifrado, acceso y restauración.
- Contactos de incidentes y ventanas de mantenimiento.
- URLs, logotipo/activos y datos de trámites aprobados por cada área propietaria.

El script automatiza infraestructura de aplicación en una instancia existente; no crea la cuenta cloud, instancia, DNS, reglas de firewall institucionales ni política de respaldos externos.

### 9.2 Configuración y secretos

Usar `deploy/.env.production.example` como referencia, crear el archivo real directamente en el servidor con permisos restringidos y no incorporarlo a Git. La automatización mantiene `deploy/.env.production` en el servidor con modo `0600`; el administrador debe proteger también copias de respaldo y variables del proveedor.

Configuración esencial:

| Variable/grupo | Propósito |
|---|---|
| `DOMAIN` o `PUBLIC_IP` | Host público y nombre de certificado; el modo IP es una opción operativa especial. |
| `DJANGO_DEBUG` | Debe ser `0` en producción. |
| `DJANGO_SECRET_KEY` | Secreto aleatorio, único por entorno; nunca compartir entre ambientes. |
| `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Restringen host y origen HTTPS institucional. |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Conexión interna a PostgreSQL. Mantener la base dentro de la red privada de Compose. |
| `CATALOGO_DATOS_DEMO` | Debe quedar en `0` cuando la instancia ya sirve datos oficiales aprobados; el modo de prueba puede mostrar advertencias y datos demo. |
| `INSTITUCIONAL_*_URL`, `SERVICIO_*_URL` | Enlaces municipales de privacidad, transparencia, contacto, pagos y servicios externos, configurados solo después de validación institucional. |

Proteger claves SSH fuera del repositorio. La transferencia exige verificación estricta de host (`known_hosts`); no desactivar la comprobación para resolver fallas de conexión. Revisar además los encabezados, CSP y políticas del proxy antes de autorizar integraciones externas.

### 9.3 Procedimiento de despliegue

1. Aprobar el commit y confirmar que no se despliegan cambios no revisados. `deploy/deploy.sh` rechaza archivos locales modificados dentro de las rutas que transfiere.
2. Preparar infraestructura, DNS, firewall, clave y huella SSH, secretos y archivo de entorno.
3. Validar `DOMAIN` o `PUBLIC_IP` contra el host destino y confirmar almacenamiento/persistencia.
4. Ejecutar `bash deploy/deploy.sh` con las variables requeridas, conforme a los ejemplos del README. `SYNC_OFFICIAL_DATA=1` solo con autorización del dueño de datos y tras revisar el `--dry-run`.
5. Verificar respaldo previo, migraciones, estado de servicios, certificado y HTTP 200 para portal y API. Comparar `revision` de `/api/health/` con el hash completo desplegado, verificar la etiqueta OCI `org.opencontainers.image.revision` de ambas imágenes y confirmar el atributo `data-release-commit` en el HTML del catálogo.
6. Crear el superusuario institucional mediante el comando de Django documentado en README; entregar credenciales por gestor seguro y aplicar MFA si la infraestructura institucional ofrece esa capacidad.
7. Probar inicio/cierre de sesión, CSRF, roles, flujo completo, datos publicados, enlaces, PDF y exportaciones en navegador.
8. Guardar evidencia de versión/hash, pruebas, migraciones, respaldo, responsables y aprobación.

El modo `compose.http-test.yml` es solo para consulta pública temporal, no cifra el tráfico y bloquea administración/API interna. No usarlo para cuentas o información real. El modo HTTPS por IP tiene certificados de corta duración que requieren que Caddy y su volumen persistente permanezcan disponibles. Para el servicio institucional, preferir un dominio municipal definitivo.

### 9.4 Respaldo, reversa y recuperación

El despliegue intenta generar un `pg_dump` comprimido antes de migrar y aborta si no puede hacerlo. El archivo local de respaldo en el servidor no sustituye una copia fuera de la instancia ni una política de retención. El área receptora debe:

1. Copiar respaldos a almacenamiento separado y protegido, aplicar retención/cifrado y limitar acceso.
2. Verificar integridad del archivo y practicar restauración en una base aislada antes de cada release relevante.
3. Registrar cuánto tardan respaldo y recuperación; acordar RPO/RTO con el propietario del servicio.
4. Ante fallo, detener cambios de escritura si hay riesgo de integridad, conservar logs y respaldo, y decidir entre corregir hacia delante o restaurar con aprobación del dueño de datos.
5. No revertir una migración automáticamente sin un procedimiento probado; restaurar código anterior no revierte por sí mismo el esquema ni los datos.

Los respaldos contienen información operativa y deben protegerse como datos sensibles aun cuando no contengan contraseñas.

## 10. Mantenimiento y primera release oficial

### 10.1 Rutina de mantenimiento

| Frecuencia | Actividad | Responsable propuesto |
|---|---|---|
| Diaria/hábil | Revisar disponibilidad, errores de aplicación, uso de disco y alertas; confirmar que no hay usuarios de prueba activos. | Operación tecnológica |
| Semanal | Revisar fallos de respaldo, validez TLS, estado de contenedores, capacidad y solicitudes de soporte. | Operación tecnológica |
| Mensual | Probar restauración, revisar accesos/usuarios y enlaces rotos, dependencias con avisos de seguridad y datos pendientes de validación. | Tecnología + dueños funcionales |
| Por release | Ejecutar pruebas, revisar migraciones, respaldo, cambio, plan de reversa, aceptación y evidencia. | Equipo de entrega |
| Por incidente | Contener, registrar cronología, preservar evidencia, comunicar según protocolo institucional y realizar análisis posterior. | Responsable de incidentes |

No existe una política de retención, monitoreo centralizado, SLA, rotación de logs ni proceso formal de respuesta a incidentes establecido por este repositorio; definirlos con el área receptora antes de operación.

La comprobación local `manage.py check --deploy` reportó advertencias de Django sobre `SECURE_HSTS_INCLUDE_SUBDOMAINS` y `SECURE_HSTS_PRELOAD`; el valor de prueba de `SECRET_KEY` también produce la advertencia esperada de clave débil. No habilitar HSTS para subdominios o preload sin confirmar que todos los subdominios institucionales usan HTTPS; repetir la comprobación con el dominio y secreto reales de staging antes de aceptar producción.

El candidato `77a86ef3ce0e032461e7b71d77ca3197651507a7` está desplegado en la EC2 de demostración. La revisión de API, HTML e imágenes coincide y la prueba pública por navegador pasó para catálogo, búsqueda y mapa. El respaldo previo quedó creado por el script de despliegue. Mantener `SYNC_OFFICIAL_DATA=0`: el PDF fuente no está publicado ni aprobado para distribución. Falta validar los datos, el dominio institucional y los flujos internos antes de cualquier aceptación.

La consola SSH reportó `System restart required`. No se reinició la instancia durante el despliegue; programar el reinicio en una ventana autorizada y volver a verificar salud y navegación después.

### 10.2 Puerta de aprobación del primer release

La release inicial queda bloqueada hasta completar y registrar:

- [ ] Decidir el alcance y número oficial de versión con propietario institucional.
- [ ] Revisar el estado de Git; decidir qué cambios funcionales pendientes se incluyen, integrar los aprobados en commits revisables y excluir artefactos, datos privados y secretos.
- [ ] Ejecutar pruebas en el commit exacto; corregir fallos y conservar resultados.
- [ ] Confirmar que CI esté verde y decidir con Tecnología la política HSTS de subdominios y preload para el dominio institucional.
- [ ] Resolver pendientes de aceptación del README, especialmente exactitud de fuentes y vínculos oficiales, accesibilidad y evaluación de seguridad.
- [ ] Confirmar dominio, DNS, TLS, firewall, credenciales nominales, respaldo externo y restauración.
- [ ] Validar datos y contenido con las dependencias responsables; separar datos demo de datos aprobados.
- [ ] Probar flujos completos y permisos en staging desde navegador.
- [ ] Obtener aceptación firmada de Tecnología, responsable funcional y propietario de datos.
- [ ] Crear tag firmado o protegido y notas de release ligadas al commit aprobado; publicar únicamente mediante el proceso oficial del repositorio.
- [ ] Desplegar, ejecutar smoke tests, registrar evidencia y habilitar soporte/monitoreo.

Hasta cerrar estas condiciones, el estado apropiado es **candidato a entrega / pendiente de aceptación**, no “release oficial de producción”. La autorización de desplegar código no equivale a validar legalmente la información o aceptar el servicio.

## 11. Preguntas frecuentes

### ¿La rama `main` equivale al producto que está en la EC2?

El runtime de la EC2 coincide con el commit de aplicación `77a86ef3ce0e032461e7b71d77ca3197651507a7`: API, HTML e imágenes exponen el mismo hash. Esto demuestra identidad de revisión, no que la información sea oficial ni que el Ayuntamiento haya aceptado el servicio; consulta `git rev-parse HEAD` para distinguir commits documentales posteriores.

### ¿Ya existe una release oficial `v1.0.0`?

No se identificó un tag o release oficial en el estado revisado. La versión `0.1.0` del manifiesto del cliente tampoco constituye una versión de producto aprobada.

### ¿El sistema consulta o procesa solicitudes ciudadanas en línea?

No. El alcance actual es catálogo público y gestión editorial interna. Ventanilla, citas, pagos, seguimiento y folios se presentan como enlaces externos configurables; no se implementan cuentas ciudadanas, firma, adjuntos ni transacciones propias.

### ¿La importación convierte los datos en oficiales y los publica?

No. La importación conserva fuentes para cotejo; la conversión crea borradores y la publicación requiere revisión. La siembra de demostración produce datos explícitamente no verificados. El área municipal debe aprobar cada dato y vínculo.

### ¿Se puede desplegar sin dominio?

Hay procedimientos de prueba por IP, incluidos modos HTTP temporal y HTTPS por IP. No usar HTTP para sesiones o información real; para la operación institucional, configurar el dominio y TLS aprobados.

### ¿Qué hace el health check?

Comprueba que la API responde y puede consultar la base; además informa la revisión del código que se desplegó. El HTML del catálogo incluye el mismo hash en `data-release-commit`. No prueba permisos, login, catálogo correcto, certificados vistos desde cada navegador ni disponibilidad de proveedores externos.

### ¿Cómo confirmo que la EC2 ejecuta el commit esperado?

Consulta `https://DOMINIO/api/health/` y compara el campo `revision` con `git rev-parse HEAD` del commit aprobado. En el HTML de `/`, inspecciona el atributo `data-release-commit`. Si aparece `unknown` o los valores no coinciden, no consideres verificado el despliegue; revisa Compose, reconstruye las imágenes desde el commit aprobado y vuelve a ejecutar las pruebas de humo.

### ¿Qué pasa si edito un trámite ya publicado?

Un cambio efectivo reinicia el flujo y retira el registro del catálogo hasta que vuelva a ser aprobado y publicado.

### ¿Hay tareas automáticas nocturnas o sincronización programada?

No hay un planificador de tareas configurado. Importaciones, sincronizaciones, respaldos de aplicación y despliegues requieren invocación o infraestructura externa explícita.

### ¿Dónde se guardan secretos y respaldos?

El archivo de entorno de producción y los respaldos se mantienen en el servidor de despliegue, excluidos de la transferencia y Git. El área receptora debe añadir almacenamiento externo seguro, retención y control de acceso.

### ¿Se puede usar PostgreSQL desde fuera del host?

La configuración Compose no publica el puerto de PostgreSQL y mantiene la base en una red interna. No abrir el puerto como solución de conectividad; usar el camino privado aprobado por Tecnología.

### ¿Los mapas comparten datos con terceros?

Sí. Al cargar el mapa incrustado, el navegador se comunica con OpenStreetMap y puede transmitir IP y coordenadas consultadas. Informar esta transferencia y validar privacidad/proveedor con el Ayuntamiento.

### ¿Cómo puedo cambiar los estilos de la interfaz?

Los estilos generales y de cada pantalla se mantienen en [`client/app/styles.css`](../client/app/styles.css). Los ajustes de identidad municipal —colores de marca, logotipo, encabezado y navegación responsive— están en [`client/app/identidad-oficial.css`](../client/app/identidad-oficial.css), que se importa desde [`client/app/layout.js`](../client/app/layout.js) después de la hoja general. Los controles de contraste y tamaño de texto se implementan en [`client/app/accesibilidad.js`](../client/app/accesibilidad.js) y dependen de las clases y variables CSS existentes.

Para un cambio de estilo:

1. Identificar si es una regla global, de un componente/pantalla o una decisión de identidad institucional; editar la hoja correspondiente y reutilizar las variables CSS existentes cuando sea posible.
2. Mantener los selectores acotados al componente para evitar efectos involuntarios en otras vistas. Para cambios de marca, usar colores y activos aprobados por el Ayuntamiento; no sustituir el logotipo ni sus colores oficiales con valores no autorizados.
3. Revisar escritorio y móvil, estados de foco/hover, alto contraste, texto grande, zoom y navegación por teclado. Confirmar contraste legible y que no aparezca desbordamiento horizontal.
4. Validar el build desde `client/` con `npm run build`; documentar cambios de identidad en [identidad visual](identidad-visual.md) y registrar capturas o criterios de aceptación cuando el cambio sea parte de una entrega.

No editar archivos generados en `.next/` ni dependencias en `node_modules/`; esos cambios se pierden al reconstruir o instalar.

### ¿Qué hacer si una fuente, requisito o diagrama contradice el sistema?

No modificar datos de producción de forma unilateral. Registrar discrepancia, identificar dueño institucional de la decisión, acordar regla, actualizar pruebas y documentación y luego implementar mediante una release.

## 12. Documentos y fuentes relacionados

- [README del proyecto](../README.md): instalación, configuración, API, operación y pendientes funcionales.
- [Historias de usuario](funx_doc/documentar_funcionalidades.md).
- [Modelo y flujo implementados](modelo-y-flujo.md).
- [Identidad visual y verificación](identidad-visual.md).
- [Diagrama de funciones UML](diag/uml/principales_funciones_V1.drawio).
- [Diagrama entidad-relación](<diag/entity_relationship/Untitled Diagram.drawio>).
- [Diagrama de interfaces](diag/interdaces-elementos/IE.drawio).
- [Prototipo HTML](sketch/stitch_gu_a_de_tr_mites_municipales/code.html).
- [Fuentes municipales](data_font/).
- [Compose de producción](../deploy/compose.production.yml), [ejemplo de entorno](../deploy/.env.production.example) y scripts en `../deploy/`.

Los documentos originales se conservan para trazabilidad. Cuando se apruebe una modificación, actualizar el documento directamente relacionado y registrar fecha, versión y motivo sin borrar versiones históricas.
