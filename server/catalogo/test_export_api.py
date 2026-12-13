import csv
import json
import os
from io import BytesIO, StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.admin.models import LogEntry
from django.test import Client, TestCase
from django.urls import reverse
from odf import teletype
from odf.opendocument import load
from odf.table import Table, TableCell, TableRow
from openpyxl import load_workbook
from reportlab.platypus import Paragraph, SimpleDocTemplate

from .models import (
    Categoria, Dependencia, Direccion, Perfil, ReferenciaNormativa, RegistroImportado,
    Requisito, Revision, Tramite,
)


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
    def test_ods_descarga_hoja_tipada_con_todos_los_registros(self):
        self.tramite.descripcion = "  Texto  con espacios\nSegunda línea"
        self.tramite.latitud, self.tramite.longitud = "16.75", "-93.10"
        self.tramite.save()
        url = reverse("admin:catalogo_tramite_exportar", args=["ods"])
        for usuario in (self.sub, self.enlace):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(url).status_code, 403)
        for usuario in (self.asesor, self.root):
            self.client.force_login(usuario)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/vnd.oasis.opendocument.spreadsheet")
            self.assertIn("tramites-y-servicios.ods", response["Content-Disposition"])
            documento = load(BytesIO(response.content))
            filas = documento.getElementsByType(Table)[0].getElementsByType(TableRow)
            self.assertEqual(len(filas), 3)
            celdas = filas[1].getElementsByType(TableCell)
            self.assertEqual(teletype.extractText(celdas[4]), "=1+1")
            self.assertEqual(celdas[4].getAttribute("valuetype"), "string")
            self.assertIsNone(celdas[4].getAttribute("formula"))
            self.assertEqual(teletype.extractText(celdas[5]), self.tramite.descripcion)
            self.assertEqual(celdas[24].getAttribute("valuetype"), "float")
            self.assertEqual(celdas[24].getAttribute("value"), "16.750000")

    def test_ods_rechaza_caracteres_invalidos_y_admite_texto_largo(self):
        self.client.force_login(self.root)
        url = reverse("admin:catalogo_tramite_exportar", args=["ods"])
        self.tramite.descripcion = "a" * 32768
        self.tramite.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        self.tramite.descripcion = "inválido\x01"
        self.tramite.save()
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 400)
        self.assertContains(respuesta, "utiliza CSV", status_code=400)

    def test_exporta_referencias_normativas(self):
        ReferenciaNormativa.objects.create(tramite=self.tramite, nombre="Ley de ejemplo", vinculo="https://ejemplo.test/ley")
        self.client.force_login(self.asesor)
        response = self.client.get(reverse("admin:catalogo_tramite_exportar", args=["csv"]))
        rows = list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))
        datos = dict(zip(rows[0], rows[1]))
        self.assertEqual(json.loads(datos["Referencias normativas (JSON)"]), [
            {"nombre": "Ley de ejemplo", "vinculo": "https://ejemplo.test/ley"},
        ])

    def test_exporta_coordenadas_del_tramite_y_direccion(self):
        self.tramite.latitud, self.tramite.longitud = "16.75", "-93.10"
        self.tramite.save()
        self.tramite.direccion.latitud, self.tramite.direccion.longitud = "16.76", "-93.11"
        self.tramite.direccion.save()
        self.client.force_login(self.root)
        response = self.client.get(reverse("admin:catalogo_tramite_exportar", args=["csv"]))
        rows = list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))
        inicio = rows[0].index("Latitud del trámite")
        self.assertEqual(rows[1][inicio:inicio + 4], ["16.750000", "-93.100000", "16.760000", "-93.110000"])
        response = self.client.get(reverse("admin:catalogo_tramite_exportar", args=["xlsx"]))
        sheet = load_workbook(BytesIO(response.content), data_only=True).active
        self.assertEqual([cell.value for cell in sheet[2]][inicio:inicio + 4], [16.75, -93.1, 16.76, -93.11])

    def test_exporta_pago_estructurado_sin_perder_informacion_original(self):
        self.tramite.importe_pago = "25.50"
        self.tramite.moneda_pago = "MXN"
        self.tramite.fundamento_pago = "=texto"
        self.tramite.informacion_pago = "Importe sujeto a revisión"
        self.tramite.save()
        self.client.force_login(self.root)
        response = self.client.get(reverse("admin:catalogo_tramite_exportar", args=["csv"]))
        rows = list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))
        datos = dict(zip(rows[0], rows[1]))
        self.assertEqual(datos["Información de pago"], "Importe sujeto a revisión")
        self.assertEqual(datos["Importe de pago"], "25.50")
        self.assertEqual(datos["Moneda de pago"], "MXN")
        self.assertEqual(datos["Fundamento del pago"], "'=texto")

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
    def test_pdf_conserva_datos_y_aviso_de_demostracion(self):
        self.publicado.nombre = "Trámite Ι <prueba>"
        self.publicado.importe_pago = "0.00"
        self.publicado.moneda_pago = "MXN"
        self.publicado.vinculo_oficial = "https://ejemplo.test/iniciar"
        self.publicado.vinculo_formato = "https://ejemplo.test/formato"
        self.publicado.save()
        self.publicado.categorias.add(Categoria.objects.create(nombre="Categoría de prueba"))
        self.publicado.requisitos.add(Requisito.objects.create(nombre="Identificación", descripcion="Original y copia"))
        ReferenciaNormativa.objects.create(tramite=self.publicado, nombre="Norma", vinculo="https://ejemplo.test/norma")
        textos = []
        build = SimpleDocTemplate.build

        def capturar(documento, elementos, *args, **kwargs):
            textos.extend(elemento.getPlainText() for elemento in elementos if isinstance(elemento, Paragraph))
            return build(documento, elementos, *args, **kwargs)

        with patch.dict(os.environ, {"CATALOGO_DATOS_DEMO": "1"}), patch.object(SimpleDocTemplate, "build", capturar):
            respuesta = self.client.get(reverse("tramite-ficha-pdf", args=[self.publicado.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.content.startswith(b"%PDF-"))
        self.assertIn("Ficha informativa no oficial", textos)
        self.assertTrue(any("DEMOSTRACIÓN" in texto for texto in textos))
        for texto in ("Trámite Ι <prueba>", "0.00 MXN", "Categoría de prueba", "Identificación: Original y copia",
                      "https://ejemplo.test/iniciar", "https://ejemplo.test/formato",
                      "Norma: https://ejemplo.test/norma"):
            self.assertIn(texto, textos)

    def test_pdf_publico_solo_para_publicados_y_errores_explicitos(self):
        url = reverse("tramite-ficha-pdf", args=[self.publicado.pk])
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "application/pdf")
        self.assertEqual(respuesta["Content-Disposition"], f'attachment; filename="ficha-tramite-{self.publicado.pk}.pdf"')
        self.assertTrue(respuesta.content.startswith(b"%PDF-"))
        self.assertEqual(self.client.get(reverse("tramite-ficha-pdf", args=[self.tramite.pk])).status_code, 404)
        for caracter in ("\U00010000", "\U0001f600"):
            with self.subTest(caracter=caracter):
                self.publicado.descripcion = f"Carácter no admitido {caracter}"
                self.publicado.save()
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 400)
                self.assertContains(respuesta, "impresión desde el navegador", status_code=400)

    def test_aclaraciones_conservan_comentarios_y_no_cambian_el_flujo(self):
        original = Revision.objects.create(
            tramite=self.publicado, autor=self.asesor, accion=Revision.Accion.PUBLICAR,
            estado_anterior=Tramite.Estado.REVISION_FINAL, estado_nuevo=Tramite.Estado.PUBLICADO,
            comentario="Decisión original",
        )
        pendiente = Revision.objects.create(
            tramite=self.publicado, autor=self.asesor, accion=Revision.Accion.COMENTAR,
            estado_anterior=Tramite.Estado.PUBLICADO, estado_nuevo=Tramite.Estado.PUBLICADO,
            comentario="Observación original", pendiente=True,
        )
        for usuario, referencia in ((self.asesor, original), (self.root, pendiente)):
            self.client.force_login(usuario)
            url = reverse("interno-aclaracion", args=[referencia.pk])
            self.assertEqual(self.client.post(url, {"comentario": "  "}, content_type="application/json").status_code, 400)
            respuesta = self.client.post(url, {"comentario": "  Aclaración nueva  "}, content_type="application/json")
            self.assertEqual(respuesta.status_code, 201, respuesta.content.decode())
            self.assertEqual(respuesta.json()["aclaracion_de"], referencia.pk)
            self.assertEqual(respuesta.json()["comentario"], "Aclaración nueva")
            self.assertFalse(respuesta.json()["pendiente"])
        self.publicado.refresh_from_db()
        original.refresh_from_db()
        pendiente.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.PUBLICADO)
        self.assertEqual(original.comentario, "Decisión original")
        self.assertEqual(pendiente.comentario, "Observación original")
        self.assertTrue(pendiente.pendiente)
        historial = self.client.get(reverse("interno-revisiones", args=[self.publicado.pk])).json()
        self.assertEqual(sum(r["accion"] == "aclarar" for r in historial), 2)
        self.assertEqual(self.client.patch(reverse("interno-revisiones", args=[self.publicado.pk]), {}, content_type="application/json").status_code, 405)
        self.assertEqual(self.client.delete(reverse("interno-aclaracion", args=[original.pk])).status_code, 405)
        self.assertEqual(self.client.delete(reverse("interno-tramite", args=[self.publicado.pk])).status_code, 204)
        self.assertFalse(Revision.objects.filter(pk=original.pk).exists())

    def test_aclaraciones_exigen_rol_comentario_y_csrf(self):
        original = Revision.objects.create(
            tramite=self.tramite, autor=self.enlace, accion=Revision.Accion.DEVOLVER_ENLACE,
            estado_anterior=Tramite.Estado.REVISION_DEPENDENCIA, estado_nuevo=Tramite.Estado.RECHAZADO,
            comentario="Corregir",
        )
        sin_comentario = Revision.objects.create(
            tramite=self.tramite, autor=self.sub, accion=Revision.Accion.ENVIAR,
            estado_anterior=Tramite.Estado.BORRADOR, estado_nuevo=Tramite.Estado.REVISION_DEPENDENCIA,
        )
        url = reverse("interno-aclaracion", args=[original.pk])
        for usuario in (self.sub, self.enlace):
            self.client.force_login(usuario)
            self.assertEqual(self.client.post(url, {"comentario": "No permitido"}, content_type="application/json").status_code, 403)
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.post(url, {"comentario": "Fuera de ámbito"}, content_type="application/json").status_code, 404)
        self.client.force_login(self.asesor)
        self.assertEqual(self.client.post(reverse("interno-aclaracion", args=[sin_comentario.pk]), {"comentario": "Texto"}, content_type="application/json").status_code, 400)
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.asesor)
        datos = {"comentario": "Aclaración"}
        self.assertEqual(cliente.post(url, datos, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(cliente.post(url, datos, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 201)

    def test_coordenadas_de_direccion_por_ambito_y_validacion_parcial(self):
        url = reverse("interno-mi-organizacion")
        self.client.force_login(self.sub)
        self.assertEqual(self.client.patch(url, {"latitud": "16"}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"latitud": "16", "longitud": "181"}, content_type="application/json").status_code, 400)
        respuesta = self.client.patch(url, {"latitud": "16.75", "longitud": "-93.1"}, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["latitud"], "16.750000")
        self.assertEqual(self.client.patch(url, {"latitud": "17"}, content_type="application/json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"longitud": None}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"latitud": None, "longitud": None}, content_type="application/json").status_code, 200)
        self.client.force_login(self.enlace)
        self.assertEqual(self.client.patch(url, {"latitud": "16"}, content_type="application/json").status_code, 400)

    def test_configuracion_organizacion_por_rol_y_ambito(self):
        url = reverse("interno-mi-organizacion")
        self.assertEqual(self.client.get(url).status_code, 403)
        for usuario in (self.root, self.asesor):
            self.client.force_login(usuario)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.patch(url, {"nombre": "No permitido"}, content_type="application/json").status_code, 403)
        self.client.force_login(self.sub)
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.json()["id"], self.tramite.direccion_id)
        respuesta = self.client.patch(url, {
            "nombre": "Nueva dirección", "siglas": "ND", "ubicacion": "Ubicación", "contacto": "Contacto",
        }, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200)
        self.tramite.refresh_from_db()
        self.assertEqual(self.tramite.direccion.nombre, "Nueva dirección")
        self.assertEqual(self.publicado.direccion.nombre, "Otra")
        self.assertEqual(self.tramite.homoclave, f"TESING{self.tramite.pk}")
        nuevo = Tramite.objects.create(direccion=self.tramite.direccion, nombre="Nuevo", tipo="tramite")
        self.assertEqual(nuevo.homoclave, f"TESND{nuevo.pk}")
        self.assertTrue(LogEntry.objects.filter(user=self.sub, object_id=str(self.tramite.direccion_id)).exists())
        self.client.force_login(self.enlace)
        respuesta = self.client.patch(url, {"nombre": "Tesorería actualizada", "siglas": "TA"}, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["nombre"], "Tesorería actualizada")
        self.assertEqual(self.publicado.direccion.dependencia.nombre, "Otra")
        self.assertTrue(LogEntry.objects.filter(user=self.enlace, object_id=str(self.tramite.direccion.dependencia_id)).exists())

    def test_configuracion_rechaza_campos_ajenos_y_nombres_duplicados(self):
        url = reverse("interno-mi-organizacion")
        Direccion.objects.create(dependencia=self.sub.perfil.direccion.dependencia, nombre="Existente", siglas="EX")
        self.client.force_login(self.sub)
        self.assertEqual(self.client.patch(url, {"dependencia": self.publicado.direccion.dependencia_id}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"nombre": "Existente"}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"siglas": ""}, content_type="application/json").status_code, 400)
        self.client.force_login(self.enlace)
        self.assertEqual(self.client.patch(url, {"nombre": "Otra"}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"contacto": "No permitido"}, content_type="application/json").status_code, 400)

    def test_configuracion_exige_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.sub)
        url = reverse("interno-mi-organizacion")
        datos = {"nombre": "Nueva dirección"}
        self.assertEqual(cliente.patch(url, datos, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(cliente.patch(url, datos, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 200)

    def test_comentarios_independientes_filtros_y_atencion_por_enlace(self):
        self.client.force_login(self.sub)
        url = reverse("interno-revisiones", args=[self.tramite.pk])
        self.assertEqual(self.client.post(url, {"comentario": "  "}, content_type="application/json").status_code, 400)
        self.client.force_login(self.asesor)
        response = self.client.post(url, {"comentario": "Revisar el fundamento"}, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        revision = response.json()
        self.assertEqual(revision["autor_nombre"], "asesor")
        self.assertTrue(revision["pendiente"])
        self.tramite.refresh_from_db()
        self.assertEqual(self.tramite.estado, Tramite.Estado.BORRADOR)
        self.client.force_login(self.sub)
        lista = self.client.get(reverse("interno-tramites"), {"pendientes": 1, "q": "=1"}).json()
        self.assertEqual(lista["count"], 1)
        self.assertEqual(lista["results"][0]["observaciones_pendientes"], 1)
        self.assertEqual(lista["results"][0]["acciones"][0]["accion"], "enviar")
        self.assertEqual(self.client.post(
            reverse("interno-transiciones", args=[self.tramite.pk]),
            {"accion": "enviar"}, content_type="application/json",
        ).status_code, 400)
        atender = reverse("interno-atender", args=[revision["id"]])
        self.client.force_login(self.asesor)
        self.assertEqual(self.client.post(atender, {}, content_type="application/json").status_code, 403)
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.post(atender, {}, content_type="application/json").status_code, 404)
        self.assertEqual(self.client.post(url, {"comentario": "Ajeno"}, content_type="application/json").status_code, 404)
        self.client.force_login(self.enlace)
        self.assertEqual(self.client.post(atender, {}, content_type="application/json").status_code, 204)
        self.assertEqual(self.client.get(url).json()[0]["atendido_por_nombre"], "enlace")
        self.assertEqual(self.client.get(reverse("interno-tramites"), {"pendientes": 1}).json()["count"], 0)
        self.client.force_login(self.sub)
        self.assertEqual(self.client.post(
            reverse("interno-transiciones", args=[self.tramite.pk]),
            {"accion": "enviar"}, content_type="application/json",
        ).status_code, 200)

    def test_sesion_y_acciones_segun_rol_y_estado(self):
        self.assertEqual(self.client.get(reverse("interno-sesion")).status_code, 403)
        self.client.force_login(self.enlace)
        self.assertEqual(self.client.get(reverse("interno-sesion")).json()["rol"], "enlace")
        fuente = RegistroImportado.objects.create(
            archivo_hash="f" * 64, hoja="Acuerdo", fila=1, datos={"nombre": "Fuente"},
        )
        self.tramite.fuentes_importadas.add(fuente)
        detalle = self.client.get(reverse("interno-tramite", args=[self.tramite.pk])).json()
        self.assertEqual(detalle["acciones"], [])
        self.assertFalse(detalle["puede_editar"])
        self.assertTrue(detalle["puede_atender"])
        self.assertEqual(detalle["fuentes_importadas"], [fuente.pk])
        self.assertEqual(self.client.get(reverse("interno-tramites"), {"estado": "desconocido"}).status_code, 400)

    def test_comentarios_requieren_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.enlace)
        url = reverse("interno-revisiones", args=[self.tramite.pk])
        payload = {"comentario": "Revisar información"}
        self.assertEqual(cliente.post(url, payload, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(cliente.post(
            url, payload, content_type="application/json", HTTP_X_CSRFTOKEN=csrf,
        ).status_code, 201)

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
        self.assertEqual(cliente.post(atender, {}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 204)
        cliente.force_login(self.ajeno)
        self.assertEqual(cliente.get(reverse("interno-revisiones", args=[self.tramite.pk])).status_code, 404)
        cliente.force_login(self.sub)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(cliente.post(atender, {}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 400)
