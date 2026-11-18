# **Funcionalidades documentadas en formatos de historias de usuario**

## *Usuarios no utenticados*

1. Un usuario no autenticado necesita poder buscar atravez de todos los tramites y servicios con ayuda de un bonito catalogo y un buscador que organicen la informacion por dependencia, direccion o categoria; ademas de poder realizar busqued semantica de estos elementos.
2. Un usuario no autenticado necesita poder acceder a la informacion del tramite o servicio seleccionado de manera facil y comoda; para poder descargar el formato inicial del tramite o dar comienzo hoy mismo.

## *Usuarios subenlace_direccion*

1. Como subenlace necesito poder crear y editar tramites o servicios en la direcciona la que pertenezco para capturar la informacion, generar la homoclave y enviarlo a validacion.
2. Como subenlace debo poder ver los tramites y servicios que posean comentarios sin atender, ademas de poder leer los comentarios para atender las observaciones sobre los tramites o servicios creados en la direccion a la que pertenezco y asi modificarlos y volverlos a enviar a validacion.
3. Como subenlace necesito poder configurar los valores de la direccion a la que pertenezco.
4. Mientras inputo la informacion de los tramites y servicios, me gustaria poder crear nuevas categorias y agregarlas al tramite o servicio que me encuentro inputando.
5. Mientras inputo la informacion de un tramite o servicio, necesito poder dar de alta nuevos requisitos y agregarlos al tramite o servicio que estoy inputando.
6. el subenlace de la direccion debe de editar o eliminar los registros de tramites o servicios creados por el mismo en caso de haberse equivocado.
7. El subenlace de la direccion debe poder modificar la informacion de los tramites de la direccion a la que pertenece, lo que cambiara el valor del estado a NULL reiniciando su proceso de publicacion.

## *Usuarios enlaces_dependencia*

1. Como enlace de la dependencia necesito acceso a la informacion de los registros de tramites y servicios de la misma dependencia a la que pertenezco para poder hacery atender comentarios sobre estos y determinar si se devuelve a correccion o se reenvia a validacion final.
2. Como enlace de la dependencia tengo que poder configurar los valores de la dependencia a la que pertenezco para actualizar la informacion.
3. como enlace de la dependencia tengo que valiar los registrs de tramites y servicios previamente imputados y enviarlos a validacion final silo amerita.

## *Usuarios Asesores*

1. El usuario Asesor por lo general pertenece a la dependencia de Mejora Regulatoria y su labor principal es la de validar la publicacion de la informacion previamente revisada por el enlace de la dependencia a la que pertenece el tramite o servicio, para hacer publica la informacion y accesible por los usuarios no autenticados.
2. El asesor debe poder acceder a la informacion del tramite o servicio y decidir si se publica o se envia a correccion, debe de incluir comentarios en su desicion.
3. El Asesor debe poseer la capacidad de administrar los comentarios y analizar la informacion previamente revisada por el enlace para autorizar la publicidad de la informacion.
4. El asesor debe poder cancelar la publicidad de un tramite o servicio ya publicado y hacer comentarios u observaciones sobre este lo que cambiara su estado a rechazado y suspendera su proceso de validacion.
5. El asesor debe poder exportar todos los tramites publicados y no publicados en un multiples formatos tabulares como csv, excel y hoja de calculo de google.

## *Usuarios Root*

1. Los usuarios con el rol de root son los administradores del systema que se encargan de realizar las principales configuraciones para la permanencia del sistema.
2. Root no solo tiene acceso a todas las funciones pre4vias, tambien posee todos los permisos para realizar acciones CRUD en todas las entidades del modelo de datos.
3. Ademas de REST FULL, root tambien nececita algunos menus de configuracion especificos: uno para modificar rapidamente los valores de vinculo_oficial y vinculo_formato para todos los tramites y servicios, crear nuevas dependencia, crear nuevas direcciones, crear nuevos usuarios, configurar usuarios existentes.
