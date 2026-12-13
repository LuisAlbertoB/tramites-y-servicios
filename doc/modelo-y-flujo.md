# Modelo y flujo vigentes

Este documento establece la interpretación operativa del catálogo entre el diagrama entidad-relación, el UML y la implementación Django.

## Fuentes consideradas

- Implementación ejecutable: modelos Django y flujos en `server/catalogo/`.
- Diagramas: `doc/diag/uml/principales_funciones_V1.drawio` y `doc/diag/entity_relationship/Untitled%20Diagram.drawio`.
- Libro fuente: archivo XLSX conservado en `doc/data_font/`.

Mientras una decisión institucional contradiga esta interpretación, no se modifican datos ni permisos reales.

## Modelo vigente

- Un trámite o servicio pertenece a una sola dirección responsable. Cada dirección pertenece a una sola dependencia.
- Las categorías y los requisitos son entidades compartidas. La asociación con trámites se conserva mediante tablas intermedias administradas por Django.
- Las asociaciones no tienen tabla independiente de auditoría propia. Los eventos de asociación se registran en el historial de auditoría como `relacionar`.
- Las referencias normativas son entidades propias asociadas a un trámite.
- El registro importado conserva el origen de cada conversión. Un registro solo puede convertirse una vez.
- Los usuarios usan perfiles con rol y ámbito: subenlace por dirección, enlace por dependencia y asesor sin ámbito.
- Root no tiene ámbito y puede operar todas las entidades y registros.

## Estado vigente

El estado del trámite es un valor textual explícito:

1. `borrador`
2. `revision_dependencia`
3. `revision_final`
4. `rechazado`
5. `publicado`

No se usa un estado nulo ni booleano. Borrador significa que todavía no está publicado y cualquier edición efectiva puede reiniciar el flujo.

## Flujo vigente

- Subenlace crea, edita y envía desde su dirección.
- Enlace valida o devuelve registros de su dependencia.
- Asesor publica o devuelve registros a corrección.
- Retirar publicación cambia el registro a rechazado y conserva la trazabilidad.
- Enviar exige atender las observaciones pendientes.

## Comentarios y revisiones

- `Revision` representa decisiones, observaciones, aclaraciones y cambios de estado.
- Los comentarios originales son inmutables.
- Las aclaraciones conservan `aclaracion_de` y no modifican el estado ni atienden observaciones.
- Solo se crea una revisión de edición cuando el cambio efectivo reinicia el flujo.
- No existe CRUD general de revisiones: root usa las transiciones, comentarios y aclaraciones autorizadas.

## Eliminación

- Solo root o el subenlace creador puede eliminar dentro de los estados y restricciones vigentes.
- Eliminar un trámite elimina sus revisiones, referencias, eventos de auditoría y datos asociados en cascada.
- Los catálogos compartidos no pueden modificarse ni eliminarse de forma silenciosa cuando están asociados: el flujo de los trámites afectados se reinicia y la asociación se actualiza explícitamente.

## Auditoría

- Los cambios observados por señales ORM generan eventos append-only.
- Los eventos incluyen actor, fecha, entidad, identificador, acción y antes/después cuando corresponde.
- Las contraseñas no se registran.
- Root consulta el historial en Django admin sin posibilidad de editarlo o eliminarlo desde la aplicación.
- SQL directo o operaciones masivas que eviten señales puede quedar fuera del alcance, y no se atribuyen responsables a datos históricos desconocidos.

## Diferencias conocidas del diagrama editable

El diagrama editable mezcla estados booleanos, estados nulos y relaciones auxiliares que no coinciden completamente con el diagrama exportado y no representan todos los campos implementados. La implementación vigente es la fuente ejecutable:

- la dirección responsable reemplaza a una institución responsable libre;
- las categorías y requisitos usan relaciones M:N reales;
- el estado es texto explícito;
- el pago estructurado permite importe, moneda y fundamento separados;
- coordenadas y enlaces se validan;
- el flujo conserva el último usuario y el historial de revisiones.
