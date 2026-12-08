# Identidad visual

La interfaz toma como referencia el [portal oficial del H. Ayuntamiento de Tuxtla Gutiérrez](https://www.tuxtla.gob.mx/).

- El encabezado usa el logotipo institucional con escudo, publicado en el dominio oficial. El navegador lo solicita directamente al Ayuntamiento.
- El dorado de acento `#C48C3A` se basa en la barra de navegación del portal municipal.
- Los botones y enlaces usan un tono dorado oscuro para mantener contraste con texto blanco. El dorado original se conserva en fondos con texto oscuro.
- El encabezado y la navegación reorganizan sus elementos en pantallas pequeñas.
- Se mantiene el modo de alto contraste existente.

El portal oficial puede cambiar la ubicación o el recurso del logotipo; si eso ocurre, se debe actualizar la URL en `client/app/layout.js`.

## Verificación en producción

El 8 de diciembre de 2026 se desplegó y probó `https://100.28.152.77/` en navegador:

- La página y la vista agrupada por temática respondieron HTTP 200.
- El logotipo institucional cargó desde el dominio oficial.
- El acento dorado se comprobó en la navegación y el encabezado del catálogo.
- En escritorio (1280 px) y móvil (390 px) no hubo desbordamiento horizontal; el logotipo se adaptó de 180 px a 148 px.
- La API respondió correctamente y el catálogo mostró 264 registros.

La aplicación y sus contenedores quedaron saludables. Esta comprobación de interfaz no valida la exactitud institucional de los registros del catálogo.
