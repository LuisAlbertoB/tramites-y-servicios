from unittest.mock import patch

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse

from .models import Auditoria, Categoria, Dependencia, Direccion, Perfil, Requisito, Revision, Tramite
from .test_export_api import DatosInternosTests

User = get_user_model()
PASSWORD = "Rios_y_Cielos_902!"


class CatalogosRootApiTests(DatosInternosTests):
    def setUp(self):
        self.client.force_login(self.root)

    def test_solo_root_puede_administrar_catalogos(self):
        categoria = Categoria.objects.create(nombre="Categoría")
        for usuario in (self.sub, self.enlace, self.asesor, self.ajeno):
            self.client.force_login(usuario)
            for url in (reverse("interno-admin-categorias"), reverse("interno-admin-requisitos")):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, {}, content_type="application/json").status_code, 403)
            url = reverse("interno-admin-categoria", args=[categoria.pk])
            self.assertEqual(self.client.patch(url, {}, content_type="application/json").status_code, 403)
            self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("interno-admin-requisitos")).status_code, 403)

    def test_editar_y_eliminar_catalogos_reinicia_tramites_y_registra_acciones(self):
        for tipo, modelo, relacion in (
            ("categoria", Categoria, "categorias"),
            ("requisito", Requisito, "requisitos"),
        ):
            with self.subTest(tipo=tipo):
                elemento = modelo.objects.create(nombre=f"Elemento {tipo}")
                publicado = Tramite.objects.create(
                    direccion=self.tramite.direccion, tipo="tramite", nombre=f"Publicado {tipo}",
                    estado=Tramite.Estado.PUBLICADO,
                )
                borrador = Tramite.objects.create(
                    direccion=self.tramite.direccion, tipo="tramite", nombre=f"Borrador {tipo}",
                )
                getattr(publicado, relacion).add(elemento)
                getattr(borrador, relacion).add(elemento)
                url = reverse(f"interno-admin-{tipo}", args=[elemento.pk])
                self.assertEqual(self.client.get(url).json()["tramites_asociados"], 2)
                self.assertEqual(self.client.patch(url, {"nombre": elemento.nombre}, content_type="application/json").status_code, 200)
                publicado.refresh_from_db()
                self.assertEqual(publicado.estado, Tramite.Estado.PUBLICADO)
                self.assertFalse(publicado.revisiones.exists())
                respuesta = self.client.patch(url, {"descripcion": "Actualizada"}, content_type="application/json")
                self.assertEqual(respuesta.status_code, 200, respuesta.content.decode())
                publicado.refresh_from_db()
                borrador.refresh_from_db()
                self.assertEqual(publicado.estado, Tramite.Estado.BORRADOR)
                self.assertEqual(publicado.actualizado_por, self.root)
                self.assertEqual(borrador.actualizado_por, self.root)
                revision = publicado.revisiones.get()
                self.assertEqual(revision.accion, Revision.Accion.EDITAR)
                self.assertEqual(revision.estado_anterior, Tramite.Estado.PUBLICADO)
                self.assertIn("Edición", revision.comentario)
                self.assertFalse(borrador.revisiones.exists())
                publicado.estado = Tramite.Estado.REVISION_FINAL
                publicado.save()
                self.assertEqual(self.client.delete(url).status_code, 204)
                self.assertTrue(Auditoria.objects.filter(
                    content_type__model=tipo, objeto_id=str(elemento.pk), accion=Auditoria.Accion.ELIMINAR,
                ).exists())
                self.assertTrue(Auditoria.objects.filter(
                    content_type__model="tramite", objeto_id=str(publicado.pk),
                    accion=Auditoria.Accion.RELACIONAR, relacion=relacion,
                ).exists())
                publicado.refresh_from_db()
                self.assertEqual(publicado.estado, Tramite.Estado.BORRADOR)
                self.assertFalse(getattr(publicado, relacion).filter(pk=elemento.pk).exists())
                self.assertFalse(getattr(borrador, relacion).filter(pk=elemento.pk).exists())
                self.assertIn("Eliminación", publicado.revisiones.latest("pk").comentario)
                self.assertFalse(modelo.objects.filter(pk=elemento.pk).exists())
                acciones = LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(modelo), object_id=str(elemento.pk))
                self.assertEqual(set(acciones.values_list("action_flag", flat=True)), {CHANGE, DELETION})
                self.assertEqual(self.client.get(reverse("tramite", args=[publicado.pk])).status_code, 404)

    def test_alta_busqueda_validacion_y_csrf(self):
        lista = reverse("interno-admin-categorias")
        datos = {"nombre": "Categoría nueva", "descripcion": "Ejemplo"}
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.root)
        self.assertEqual(cliente.post(lista, datos, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        respuesta = cliente.post(lista, datos, content_type="application/json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()["tramites_asociados"], 0)
        url = reverse("interno-admin-categoria", args=[respuesta.json()["id"]])
        self.assertEqual(self.client.get(lista, {"search": "Ejemplo"}).json()["count"], 1)
        self.assertEqual(self.client.post(lista, datos, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"id": 9}, content_type="application/json").status_code, 400)
        self.assertTrue(LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(Categoria), object_id=str(respuesta.json()["id"]), action_flag=ADDITION).exists())

    def test_admin_no_modifica_elementos_asociados_por_fuera_del_flujo(self):
        categoria = Categoria.objects.create(nombre="Compartida")
        self.publicado.categorias.add(categoria)
        change = reverse("admin:catalogo_categoria_change", args=[categoria.pk])
        delete = reverse("admin:catalogo_categoria_delete", args=[categoria.pk])
        self.assertEqual(self.client.post(change, {"nombre": "Otra", "descripcion": ""}).status_code, 403)
        self.assertEqual(self.client.post(delete, {"post": "yes"}).status_code, 403)
        categoria.refresh_from_db()
        self.assertEqual(categoria.nombre, "Compartida")

    def test_conflicto_revierte_edicion_y_reinicio(self):
        categoria = Categoria.objects.create(nombre="Compartida")
        self.publicado.categorias.add(categoria)
        url = reverse("interno-admin-categoria", args=[categoria.pk])
        with patch("catalogo.api_catalogos.LogEntry.objects.log_actions", side_effect=IntegrityError("conflicto")):
            response = self.client.patch(url, {"nombre": "Nuevo"}, content_type="application/json")
        self.assertEqual(response.status_code, 409)
        categoria.refresh_from_db()
        self.publicado.refresh_from_db()
        self.assertEqual(categoria.nombre, "Compartida")
        self.assertEqual(self.publicado.estado, Tramite.Estado.PUBLICADO)
        self.assertFalse(self.publicado.revisiones.exists())

    def test_auditoria_inmutable_registra_cambios_relaciones_y_usuario_sin_password(self):
        response = self.client.post(
            reverse("interno-admin-categorias"),
            {"nombre": "Categoría auditada"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        categoria_id = response.json()["id"]
        categoria_url = reverse("interno-admin-categoria", args=[categoria_id])
        creada = Auditoria.objects.get(content_type__model="categoria", objeto_id=str(categoria_id))
        self.assertEqual(creada.accion, Auditoria.Accion.CREAR)
        self.assertEqual(creada.actor_identificador, str(self.root.pk))
        self.assertEqual(creada.actor_nombre, self.root.username)
        self.assertEqual(creada.despues["nombre"], "Categoría auditada")
        tramite_creado = Auditoria.objects.get(
            content_type__model="tramite", objeto_id=str(self.tramite.pk), accion=Auditoria.Accion.CREAR,
        )
        self.assertEqual(tramite_creado.despues["homoclave"], self.tramite.homoclave)

        self.assertEqual(
            self.client.patch(categoria_url, {"descripcion": "Actualizada"}, content_type="application/json").status_code,
            200,
        )
        cantidad_actualizaciones = Auditoria.objects.filter(
            content_type__model="categoria", objeto_id=str(categoria_id),
            accion=Auditoria.Accion.ACTUALIZAR,
        ).count()
        self.assertEqual(
            self.client.patch(categoria_url, {"descripcion": "Actualizada"}, content_type="application/json").status_code,
            200,
        )
        self.assertEqual(
            Auditoria.objects.filter(
                content_type__model="categoria", objeto_id=str(categoria_id),
                accion=Auditoria.Accion.ACTUALIZAR,
            ).count(),
            cantidad_actualizaciones,
        )
        actualizada = Auditoria.objects.filter(
            content_type__model="categoria", objeto_id=str(categoria_id), accion=Auditoria.Accion.ACTUALIZAR,
        ).get()
        self.assertEqual(actualizada.antes["descripcion"], "")
        self.assertEqual(actualizada.despues["descripcion"], "Actualizada")

        self.assertEqual(
            self.client.patch(
                reverse("interno-tramite", args=[self.tramite.pk]),
                {"categorias": [categoria_id]},
                content_type="application/json",
            ).status_code,
            200,
        )
        relacion = Auditoria.objects.get(
            content_type__model="tramite", objeto_id=str(self.tramite.pk),
            accion=Auditoria.Accion.RELACIONAR, relacion="categorias",
        )
        self.assertEqual(relacion.antes, [])
        self.assertEqual(relacion.despues, [categoria_id])
        self.assertEqual(relacion.tramite_id, self.tramite.pk)

        users = reverse("interno-usuarios")
        response = self.client.post(users, {
            "username": "audited-user", "password": PASSWORD, "rol": Perfil.Rol.ASESOR,
        }, content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content.decode())
        user_event = Auditoria.objects.get(content_type__model="user", objeto_id=str(response.json()["id"]))
        self.assertNotIn("password", user_event.despues)
        self.assertNotIn(PASSWORD, str(user_event.despues))

        with self.assertRaises(TypeError):
            creada.save()
        with self.assertRaises(TypeError):
            Auditoria.objects.filter(pk=creada.pk).update(actor_nombre="alterado")
        with self.assertRaises(TypeError):
            Auditoria.objects.filter(pk=creada.pk).delete()
        with self.assertRaises(TypeError):
            creada.delete()

    def test_eliminar_tramite_elimina_su_auditoria_y_comentarios(self):
        Tramite.objects.filter(pk=self.tramite.pk).update(descripcion="Actualizado antes de eliminar")
        tramite_id = self.tramite.pk
        self.assertTrue(Auditoria.objects.filter(tramite_id=tramite_id).exists())
        Revision.objects.create(
            tramite=self.tramite, autor=self.root, accion=Revision.Accion.COMENTAR,
            estado_anterior=self.tramite.estado, estado_nuevo=self.tramite.estado,
            comentario="Comentario de prueba",
        )
        response = self.client.delete(reverse("interno-tramite", args=[tramite_id]))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Auditoria.objects.filter(tramite_id=tramite_id).exists())
        self.assertFalse(Revision.objects.filter(tramite_id=tramite_id).exists())

    def test_eliminar_tramite_por_queryset_tambien_elimina_la_auditoria(self):
        tramite_id = self.tramite.pk
        self.assertTrue(Auditoria.objects.filter(tramite_id=tramite_id).exists())
        Tramite.objects.filter(pk=tramite_id).delete()
        self.assertFalse(Auditoria.objects.filter(tramite_id=tramite_id).exists())

    def test_solo_root_puede_consultar_auditoria_y_no_puede_alterarla(self):
        evento = Auditoria.objects.filter(content_type__model="tramite", objeto_id=str(self.tramite.pk)).first()
        lista = reverse("admin:catalogo_auditoria_changelist")
        detalle = reverse("admin:catalogo_auditoria_change", args=[evento.pk])
        self.assertEqual(self.client.get(lista).status_code, 200)
        self.assertEqual(self.client.get(detalle).status_code, 200)
        self.assertEqual(self.client.post(reverse("admin:catalogo_auditoria_delete", args=[evento.pk])).status_code, 403)
        self.client.force_login(self.sub)
        self.assertEqual(self.client.get(lista).status_code, 403)


class OrganizacionesApiTests(DatosInternosTests):
    def setUp(self):
        self.client.force_login(self.root)
        self.dependencias = reverse("interno-admin-dependencias")
        self.direcciones = reverse("interno-admin-direcciones")

    def test_atencion_presencial_configurable_y_valida(self):
        self.client.force_login(self.sub)
        url = reverse("interno-mi-organizacion")
        datos = {
            "horarios": "Lunes a viernes, 9:00 a 15:00",
            "telefono": "9610000000",
            "correo": "prueba@ejemplo.test",
            "mapa_vinculo": "https://ejemplo.test/mapa",
        }
        respuesta = self.client.patch(url, datos, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content.decode())
        self.assertEqual(respuesta.json()["horarios"], datos["horarios"])
        self.assertEqual(respuesta.json()["correo"], datos["correo"])
        self.assertEqual(respuesta.json()["mapa_vinculo"], datos["mapa_vinculo"])
        for invalido in (
            {"correo": "correo-invalido"},
            {"mapa_vinculo": "ftp://ejemplo.test/mapa"},
        ):
            self.assertEqual(self.client.patch(url, invalido, content_type="application/json").status_code, 400)

    def test_solo_root_puede_administrar_organizaciones(self):
        dep = reverse("interno-admin-dependencia", args=[self.enlace.perfil.dependencia_id])
        direccion = reverse("interno-admin-direccion", args=[self.sub.perfil.direccion_id])
        for usuario in (self.sub, self.enlace, self.asesor, self.ajeno):
            self.client.force_login(usuario)
            for url in (self.dependencias, self.direcciones, dep, direccion):
                self.assertEqual(self.client.get(url).status_code, 403)
            for url in (self.dependencias, self.direcciones):
                self.assertEqual(self.client.post(url, {}, content_type="application/json").status_code, 403)
            for url in (dep, direccion):
                self.assertEqual(self.client.patch(url, {}, content_type="application/json").status_code, 403)
                self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.dependencias).status_code, 403)

    def test_creacion_edicion_y_eliminacion_con_auditoria(self):
        response = self.client.post(self.dependencias, {"nombre": "Nueva", "siglas": "N"}, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        dep_id = response.json()["id"]
        response = self.client.post(self.direcciones, {
            "nombre": "Área", "siglas": "A", "dependencia": dep_id, "latitud": "0", "longitud": "-90",
        }, content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content.decode())
        dir_id = response.json()["id"]
        self.assertEqual(response.json()["dependencia_nombre"], "Nueva")
        dep_url = reverse("interno-admin-dependencia", args=[dep_id])
        dir_url = reverse("interno-admin-direccion", args=[dir_id])
        self.assertEqual(self.client.delete(dep_url).status_code, 409)
        response = self.client.patch(dir_url, {"nombre": "Área actualizada"}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["nombre"], "Área actualizada")
        cantidad = LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(Direccion), object_id=str(dir_id)).count()
        self.assertEqual(self.client.patch(dir_url, {"nombre": "Área actualizada"}, content_type="application/json").status_code, 200)
        self.assertEqual(LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(Direccion), object_id=str(dir_id)).count(), cantidad)
        self.assertEqual(self.client.delete(dir_url).status_code, 204)
        self.assertEqual(self.client.delete(dep_url).status_code, 204)
        acciones = LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(Direccion), object_id=str(dir_id))
        self.assertEqual(set(acciones.values_list("action_flag", flat=True)), {ADDITION, CHANGE, DELETION})
        self.assertFalse(Dependencia.objects.filter(pk=dep_id).exists())
        self.assertFalse(Direccion.objects.filter(pk=dir_id).exists())

    def test_validacion_y_referencias_protegidas(self):
        dir_id = self.sub.perfil.direccion_id
        url = reverse("interno-admin-direccion", args=[dir_id])
        for datos in ({"latitud": "16"}, {"dependencia": 999999}, {"nombre": ""}, {"id": 123}):
            self.assertEqual(self.client.patch(url, datos, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.delete(url).status_code, 409)
        self.assertTrue(Direccion.objects.filter(pk=dir_id).exists())
        respuesta = self.client.post(self.dependencias, {"nombre": "Tesorería", "siglas": "X"}, content_type="application/json")
        self.assertEqual(respuesta.status_code, 400)
        respuesta = self.client.post(self.direcciones, {
            "nombre": "Ingresos", "siglas": "X", "dependencia": self.enlace.perfil.dependencia_id,
        }, content_type="application/json")
        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(Direccion), object_id=str(dir_id), action_flag=DELETION).exists())

    def test_cambiar_dependencia_de_direccion_actualiza_ambito_sin_reescribir_homoclave(self):
        anterior = self.tramite.homoclave
        url = reverse("interno-admin-direccion", args=[self.sub.perfil.direccion_id])
        nueva_dependencia = self.ajeno.perfil.direccion.dependencia_id
        respuesta = self.client.patch(url, {"dependencia": nueva_dependencia}, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200)
        self.tramite.refresh_from_db()
        self.assertEqual(self.tramite.homoclave, anterior)
        self.assertEqual(self.tramite.direccion.dependencia_id, nueva_dependencia)
        self.client.force_login(self.enlace)
        self.assertEqual(self.client.get(reverse("interno-tramite", args=[self.tramite.pk])).status_code, 404)
        self.client.force_login(self.sub)
        self.assertEqual(self.client.get(reverse("interno-tramite", args=[self.tramite.pk])).status_code, 200)

    def test_busqueda_y_paginacion_incluyen_organizaciones_sin_publicaciones(self):
        dep = Dependencia.objects.create(nombre="Pendiente de publicar", siglas="PDP")
        Direccion.objects.create(dependencia=dep, nombre="Área nueva", siglas="AN")
        resultado = self.client.get(self.dependencias, {"search": "PDP"}).json()
        self.assertEqual(resultado["count"], 1)
        self.assertEqual(resultado["results"][0]["id"], dep.pk)
        resultado = self.client.get(self.direcciones, {"search": "Pendiente"}).json()
        self.assertEqual(resultado["count"], 1)
        self.assertEqual(resultado["results"][0]["dependencia"], dep.pk)

    def test_escritura_requiere_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.root)
        datos = {"nombre": "Segura", "siglas": "S"}
        self.assertEqual(cliente.post(self.dependencias, datos, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(cliente.post(self.dependencias, datos, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 201)


class UsuariosApiTests(DatosInternosTests):
    def setUp(self):
        self.lista = reverse("interno-usuarios")
        self.client.force_login(self.root)

    def detalle(self, usuario):
        return reverse("interno-usuario", args=[usuario.pk])

    def test_solo_root_puede_administrar_usuarios(self):
        for usuario in (self.sub, self.enlace, self.asesor, self.ajeno):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(self.lista).status_code, 403)
            self.assertEqual(self.client.post(self.lista, {}, content_type="application/json").status_code, 403)
            self.assertEqual(self.client.patch(self.detalle(self.root), {}, content_type="application/json").status_code, 403)
            self.assertEqual(self.client.delete(self.detalle(self.root)).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.lista).status_code, 403)

    def test_creacion_valida_password_ambito_y_no_expone_secretos(self):
        datos = {"username": "nuevo", "password": PASSWORD, "rol": "subenlace", "direccion": self.sub.perfil.direccion_id}
        response = self.client.post(self.lista, datos, content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content.decode())
        self.assertNotIn("password", response.json())
        usuario = User.objects.get(username="nuevo")
        self.assertTrue(usuario.check_password(PASSWORD))
        self.assertNotEqual(usuario.password, PASSWORD)
        self.assertEqual(usuario.perfil.rol, Perfil.Rol.SUBENLACE)
        self.assertEqual(usuario.perfil.direccion_id, self.sub.perfil.direccion_id)
        self.assertTrue(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertNotIn(PASSWORD, str(list(LogEntry.objects.values_list("change_message", flat=True))))
        self.assertNotIn("password", self.client.get(self.detalle(usuario)).json())

    def test_validacion_de_contrasena_rol_ambito_y_campos_internos(self):
        base = {"username": "invalido", "password": PASSWORD, "rol": "subenlace"}
        self.assertEqual(self.client.post(self.lista, base, content_type="application/json").status_code, 400)
        base["direccion"] = self.sub.perfil.direccion_id
        base["dependencia"] = self.enlace.perfil.dependencia_id
        self.assertEqual(self.client.post(self.lista, base, content_type="application/json").status_code, 400)
        del base["dependencia"]
        base["is_superuser"] = True
        self.assertEqual(self.client.post(self.lista, base, content_type="application/json").status_code, 400)
        del base["is_superuser"]
        base["password"] = "12345678"
        self.assertEqual(self.client.post(self.lista, base, content_type="application/json").status_code, 400)
        self.assertFalse(User.objects.filter(username="invalido").exists())
        response = self.client.post(self.lista, {
            "username": "ｒｏｏｔ", "password": PASSWORD, "rol": "asesor",
        }, content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_cambiar_rol_ambito_y_desactivar(self):
        response = self.client.patch(self.detalle(self.sub), {
            "rol": "enlace", "dependencia": self.enlace.perfil.dependencia_id
        }, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content.decode())
        self.assertEqual(response.json()["rol"], "enlace")
        self.assertIsNone(response.json()["direccion"])
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.perfil.rol, "enlace")
        self.assertIsNone(self.sub.perfil.direccion_id)
        response = self.client.patch(self.detalle(self.sub), {"rol": "asesor"}, content_type="application/json")
        self.assertEqual(response.json()["rol"], "asesor")
        self.assertIsNone(response.json()["dependencia"])
        response = self.client.patch(self.detalle(self.sub), {"is_active": False}, content_type="application/json")
        self.assertFalse(response.json()["is_active"])
        self.client.force_login(self.sub)
        self.assertEqual(self.client.get(reverse("interno-tramites")).status_code, 403)

    def test_cambio_de_password_invalida_sesiones_anteriores(self):
        anterior = Client()
        anterior.force_login(self.sub)
        self.assertEqual(anterior.get(reverse("interno-tramites")).status_code, 200)
        response = self.client.patch(self.detalle(self.sub), {"password": PASSWORD}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(anterior.get(reverse("interno-tramites")).status_code, 403)
        self.assertTrue(anterior.login(username=self.sub.username, password=PASSWORD))
        self.assertEqual(anterior.get(reverse("interno-tramites")).status_code, 200)

    def test_cambio_invalido_no_modifica_la_cuenta(self):
        response = self.client.patch(self.detalle(self.sub), {
            "email": "cambio@example.test", "rol": "enlace", "dependencia": 999999,
        }, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.email, "")
        self.assertEqual(self.sub.perfil.rol, "subenlace")

    def test_impide_autodesactivacion_y_autodestruccion(self):
        self.assertEqual(self.client.patch(self.detalle(self.root), {"is_active": False}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(self.detalle(self.root), {"rol": "asesor"}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.delete(self.detalle(self.root)).status_code, 400)
        self.root.refresh_from_db()
        self.assertTrue(self.root.is_active and self.root.is_superuser)

    def test_root_adicional_y_restricciones_al_retirar_privilegios(self):
        response = self.client.post(self.lista, {
            "username": "root2", "password": PASSWORD, "rol": "root"
        }, content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content.decode())
        usuario = User.objects.get(username="root2")
        self.assertTrue(usuario.is_superuser)
        usuario.groups.add(Group.objects.create(name="Permisos adicionales"))
        self.assertEqual(self.client.patch(self.detalle(usuario), {"rol": "asesor"}, content_type="application/json").status_code, 400)
        usuario.groups.clear()
        response = self.client.patch(self.detalle(usuario), {"rol": "asesor"}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["rol"], "asesor")
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_superuser)
        self.assertEqual(usuario.perfil.rol, "asesor")

    def test_eliminacion_protegida_y_auditoria(self):
        response = self.client.delete(self.detalle(self.sub))
        self.assertEqual(response.status_code, 409)
        self.assertTrue(User.objects.filter(pk=self.sub.pk).exists())
        self.assertFalse(LogEntry.objects.filter(object_id=str(self.sub.pk), action_flag=3).exists())
        response = self.client.delete(self.detalle(self.ajeno))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(User.objects.filter(pk=self.ajeno.pk).exists())
        self.assertTrue(LogEntry.objects.filter(object_id=str(self.ajeno.pk), action_flag=3).exists())

    def test_cambio_de_password_propio_conserva_sesion_y_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.root)
        url = self.detalle(self.root)
        self.assertEqual(cliente.patch(url, {"password": PASSWORD}, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        response = cliente.patch(url, {"password": PASSWORD}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(PASSWORD, response.content.decode())
        self.assertEqual(cliente.get(self.lista).status_code, 200)
        self.root.refresh_from_db()
        self.assertTrue(self.root.check_password(PASSWORD))

    def test_busqueda_y_usuario_preexistente_sin_perfil(self):
        usuario = User.objects.create_user("legado", password=PASSWORD, is_staff=True)
        response = self.client.get(self.lista, {"search": "legado"})
        self.assertEqual(response.json()["count"], 1)
        self.assertIsNone(response.json()["results"][0]["rol"])
        response = self.client.patch(self.detalle(usuario), {"rol": "asesor"}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["rol"], "asesor")
