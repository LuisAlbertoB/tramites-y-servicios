import csv
import json
from io import BytesIO, StringIO

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from openpyxl import load_workbook

from .models import Dependencia, Direccion, Perfil, Requisito, Tramite


class DatosInternosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        usuarios = get_user_model().objects
        cls.root = usuarios.create_superuser("root", password="test-pass")
        cls.sub = usuarios.create_user("sub", password="test-pass", is_staff=True)
        cls.enlace = usuarios.create_user("enlace", password="test-pass", is_staff=True)
        cls.asesor = usuarios.create_user("asesor", password="test-pass", is_staff=True)
        cls.ajeno = usuarios.create_user("ajeno", password="test-pass", is_staff=True)
        dep = Dependencia.objects.create(nombre="Tesorería", siglas="TES")
        direccion = Direccion.objects.create(dependencia=dep, nombre="Ingresos", siglas="ING")
        otra = Dependencia.objects.create(nombre="Otra", siglas="OT")
        otra_direccion = Direccion.objects.create(dependencia=otra, nombre="Otra", siglas="D")
        Perfil.objects.create(usuario=cls.sub, rol=Perfil.Rol.SUBENLACE, direccion=direccion)
        Perfil.objects.create(usuario=cls.enlace, rol=Perfil.Rol.ENLACE, dependencia=dep)
        Perfil.objects.create(usuario=cls.asesor, rol=Perfil.Rol.ASESOR)
        Perfil.objects.create(usuario=cls.ajeno, rol=Perfil.Rol.SUBENLACE, direccion=otra_direccion)
        cls.tramite = Tramite.objects.create(
            direccion=direccion, tipo="tramite", nombre="=1+1", descripcion="  @peligro",
            creado_por=cls.sub,
        )
        cls.publicado = Tramite.objects.create(
            direccion=otra_direccion, tipo="servicio", nombre="Publicado",
            estado=Tramite.Estado.PUBLICADO,
        )
        requisito = Requisito.objects.create(nombre="Identificación", descripcion="Original y copia")
        cls.tramite.requisitos.add(requisito)


class ExportacionTests(DatosInternosTests):
    def test_descargas_solo_asesor_y_root(self):
        csv_url = reverse("admin:catalogo_tramite_exportar", args=["csv"])
        for usuario in (self.sub, self.enlace, self.ajeno):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(csv_url).status_code, 403)
        for usuario in (self.asesor, self.root):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(csv_url).status_code, 200)
            self.assertContains(self.client.get(reverse("admin:catalogo_tramite_changelist")), "Exportar todos")
            self.assertEqual(self.client.post(csv_url).status_code, 405)
            self.assertEqual(self.client.get(reverse("admin:catalogo_tramite_exportar", args=["otro"])).status_code, 404)

    def test_csv_excel_incluyen_todos_y_no_ejecutan_formulas(self):
        self.client.force_login(self.asesor)
        response = self.client.get(reverse("admin:catalogo_tramite_exportar", args=["csv"]))
        rows = list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][4:6], ["'=1+1", "'  @peligro"])
        self.assertEqual(json.loads(rows[1][9])[0]["descripcion"], "Original y copia")
        self.assertIn("Publicado", [row[4] for row in rows[1:]])

        response = self.client.get(reverse("admin:catalogo_tramite_exportar", args=["xlsx"]))
        workbook = load_workbook(BytesIO(response.content), data_only=False)
        sheet = workbook.active
        self.assertEqual(sheet.max_row, 3)
        self.assertEqual(sheet["E2"].value, "=1+1")
        self.assertEqual(sheet["E2"].data_type, "s")
        self.assertEqual(sheet["F2"].value, "  @peligro")
        workbook.close()

    def test_excel_rechaza_datos_que_excel_no_puede_guardar(self):
        self.client.force_login(self.root)
        self.tramite.descripcion = "a" * 32768
        self.tramite.save()
        response = self.client.get(reverse("admin:catalogo_tramite_exportar", args=["xlsx"]))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "utiliza CSV", status_code=400)
        self.assertEqual(self.client.get(reverse("admin:catalogo_tramite_exportar", args=["csv"])).status_code, 200)


class ApiInternaTests(DatosInternosTests):
    def test_sesion_y_ambito_se_aplican_a_listas_y_fichas(self):
        url = reverse("interno-tramites")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.sub)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.json()["results"]], [self.tramite.pk])
        self.assertEqual(response.json()["results"][0]["estado"], "borrador")
        self.assertEqual(self.client.get(reverse("interno-tramite", args=[self.publicado.pk])).status_code, 404)
        self.assertEqual(self.client.post(url, {}, content_type="application/json").status_code, 400)
        self.client.force_login(self.asesor)
        self.assertEqual(self.client.get(url).json()["count"], 2)

    def test_transiciones_requieren_csrf_y_respetan_roles(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.sub)
        url = reverse("interno-transiciones", args=[self.tramite.pk])
        self.assertEqual(cliente.post(url, {"accion": "enviar"}, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        response = cliente.post(
            url, {"accion": "enviar"}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["estado"], "revision_dependencia")
        response = cliente.post(
            url, {"accion": "publicar", "comentario": "ok"}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 403)
        cliente.force_login(self.enlace)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        response = cliente.post(
            url, {"accion": "devolver_enlace", "comentario": "Corrige"}, content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(cliente.get(reverse("interno-revisiones", args=[self.tramite.pk])).json()[0]["pendiente"], True)
        revision = self.tramite.revisiones.get(accion="devolver_enlace")
        atender = reverse("interno-atender", args=[revision.pk])
        self.assertEqual(cliente.post(atender, {}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 403)
        cliente.force_login(self.ajeno)
        self.assertEqual(cliente.get(reverse("interno-revisiones", args=[self.tramite.pk])).status_code, 404)
        cliente.force_login(self.sub)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(cliente.post(atender, {}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 204)
        self.assertEqual(cliente.post(atender, {}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 400)
