from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import reverse

from .models import Perfil
from .test_export_api import DatosInternosTests

User = get_user_model()
PASSWORD = "Rios_y_Cielos_902!"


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
