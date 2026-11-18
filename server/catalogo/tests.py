from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook
from rest_framework.test import APIClient

from .flujo import atender_observacion, transicionar
from .importacion import convertir_registro
from .models import Categoria, Dependencia, Direccion, Perfil, RegistroImportado, Revision, Tramite


class CatalogoPublicoTests(TestCase):
    def setUp(self):
        dependencia = Dependencia.objects.create(nombre="Tesorería", siglas="TES")
        direccion = Direccion.objects.create(dependencia=dependencia, nombre="Ingresos", siglas="ING")
        self.categoria = Categoria.objects.create(nombre="Impuestos")
        self.publicado = Tramite.objects.create(
            direccion=direccion, nombre="Pago predial", descripcion="Impuesto municipal",
            tipo="tramite", homoclave="TESING1", estado=Tramite.Estado.PUBLICADO,
        )
        self.publicado.categorias.add(self.categoria)
        self.borrador = Tramite.objects.create(
            direccion=direccion, nombre="Borrador privado", tipo="servicio", homoclave="TESING2"
        )
        self.client = APIClient()

    def test_solo_muestra_publicados_en_lista_y_detalle(self):
        response = self.client.get("/api/tramites/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [self.publicado.id])
        self.assertEqual(self.client.get(f"/api/tramites/{self.borrador.id}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/tramites/{self.publicado.id}/").status_code, 200)

    def test_busqueda_y_filtros(self):
        response = self.client.get("/api/tramites/", {"q": "predial", "categoria": self.categoria.pk})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(self.client.get("/api/tramites/", {"q": "privado"}).data["count"], 0)
        self.assertEqual(self.client.get("/api/tramites/", {"direccion": "incorrecto"}).status_code, 400)

    def test_filtros_no_exponen_organizaciones_solo_con_borradores(self):
        otra = Dependencia.objects.create(nombre="Otra", siglas="OT")
        direccion = Direccion.objects.create(nombre="Privada", siglas="PR", dependencia=otra)
        Tramite.objects.create(direccion=direccion, nombre="Privado", tipo="tramite", homoclave="OTPR1")
        response = self.client.get("/api/dependencias/")
        self.assertEqual([item["nombre"] for item in response.data], ["Tesorería"])


class ImportacionTests(TestCase):
    def create_book(self, path, invalid=False):
        book = Workbook()
        sheet = book.active
        sheet.title = "Tesorería"
        sheet.append([])
        sheet.append([])
        sheet.append(["NÚMERO", "ENTIDAD", "MUNICIPIO", "INSTITUCIÓN", "HOMOCLAVE",
                      "NOMBRE DE TRÁMITE" if not invalid else "OTRO", "DESCRIPCIÓN"])
        sheet.append([1, "Chiapas", "Tuxtla", "Tesorería", "TES1", "Pago predial", "Descripción"])
        book.save(path)
        book.close()

    def test_importa_para_revision_y_es_idempotente(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "datos.xlsx"
            self.create_book(path)
            call_command("importar_excel", path)
            call_command("importar_excel", path)
        self.assertEqual(RegistroImportado.objects.count(), 1)
        self.assertEqual(RegistroImportado.objects.get().datos["6: NOMBRE DE TRÁMITE"], "Pago predial")
        self.assertFalse(Tramite.objects.exists())

    def test_rechaza_encabezado_incorrecto(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "datos.xlsx"
            self.create_book(path, invalid=True)
            with self.assertRaises(CommandError):
                call_command("importar_excel", path)
        self.assertFalse(RegistroImportado.objects.exists())


class FlujoRevisionTests(TestCase):
    def setUp(self):
        usuarios = get_user_model().objects
        self.subenlace = usuarios.create_user("subenlace", password="test-pass", is_staff=True)
        self.enlace = usuarios.create_user("enlace", password="test-pass", is_staff=True)
        self.asesor = usuarios.create_user("asesor", password="test-pass", is_staff=True)
        self.otro = usuarios.create_user("otro", password="test-pass", is_staff=True)
        dependencia = Dependencia.objects.create(nombre="Tesorería", siglas="TES")
        direccion = Direccion.objects.create(dependencia=dependencia, nombre="Ingresos", siglas="ING")
        otra_dependencia = Dependencia.objects.create(nombre="Otra", siglas="OT")
        otra_direccion = Direccion.objects.create(dependencia=otra_dependencia, nombre="Otra", siglas="D")
        Perfil.objects.create(usuario=self.subenlace, rol=Perfil.Rol.SUBENLACE, direccion=direccion)
        Perfil.objects.create(usuario=self.enlace, rol=Perfil.Rol.ENLACE, dependencia=dependencia)
        Perfil.objects.create(usuario=self.asesor, rol=Perfil.Rol.ASESOR)
        Perfil.objects.create(usuario=self.otro, rol=Perfil.Rol.SUBENLACE, direccion=otra_direccion)
        self.tramite = Tramite.objects.create(direccion=direccion, nombre="Predial", tipo="tramite", creado_por=self.subenlace)
        self.revision_url = reverse("admin:catalogo_tramite_revision", args=[self.tramite.pk])

    def test_homoclave_generada_con_siglas_e_id(self):
        self.assertEqual(self.tramite.homoclave, f"TESING{self.tramite.pk}")
        self.assertEqual(Tramite.objects.get(pk=self.tramite.pk).homoclave, self.tramite.homoclave)

    def test_flujo_con_observaciones_y_publicacion(self):
        transicionar(self.subenlace, self.tramite.pk, "enviar")
        transicionar(self.enlace, self.tramite.pk, "devolver_enlace", "Corrige los requisitos")
        observacion = Revision.objects.get(accion="devolver_enlace")
        with self.assertRaises(ValidationError):
            transicionar(self.subenlace, self.tramite.pk, "enviar")
        with self.assertRaises(PermissionDenied):
            atender_observacion(self.enlace, observacion.pk)
        atender_observacion(self.subenlace, observacion.pk)
        transicionar(self.subenlace, self.tramite.pk, "enviar")
        transicionar(self.enlace, self.tramite.pk, "validar")
        with self.assertRaises(ValidationError):
            transicionar(self.asesor, self.tramite.pk, "publicar", " ")
        self.assertEqual(self.client.get(f"/api/tramites/{self.tramite.pk}/").status_code, 404)
        transicionar(self.asesor, self.tramite.pk, "publicar", "Validado")
        self.assertEqual(self.client.get(f"/api/tramites/{self.tramite.pk}/").status_code, 200)
        transicionar(self.asesor, self.tramite.pk, "retirar", "Corregir información")
        self.assertEqual(self.client.get(f"/api/tramites/{self.tramite.pk}/").status_code, 404)
        self.assertTrue(Revision.objects.get(accion="retirar").pendiente)

    def test_rol_ambito_y_estado_no_se_pueden_saltar(self):
        with self.assertRaises(PermissionDenied):
            transicionar(self.otro, self.tramite.pk, "enviar")
        with self.assertRaises(PermissionDenied):
            transicionar(self.subenlace, self.tramite.pk, "publicar", "Aprobado")
        with self.assertRaises(ValidationError):
            transicionar(self.asesor, self.tramite.pk, "publicar", "Aprobado")
        self.assertFalse(self.tramite.revisiones.exists())

    def test_admin_flujo_accesible_y_restringido_por_ambito(self):
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(self.revision_url).status_code, 404)
        self.client.force_login(self.subenlace)
        self.assertContains(self.client.get(self.revision_url), "Enviar a revisión de dependencia")
        response = self.client.post(self.revision_url, {"accion": "enviar"})
        self.assertEqual(response.status_code, 302)
        self.tramite.refresh_from_db()
        self.assertEqual(self.tramite.estado, Tramite.Estado.REVISION_DEPENDENCIA)
        self.client.force_login(self.enlace)
        self.assertContains(self.client.get(self.revision_url), "Enviar a revisión final")
        response = self.client.post(self.revision_url, {"accion": "devolver_enlace", "comentario": ""})
        self.assertContains(response, "Debes incluir un comentario")
        self.assertEqual(self.client.get("/admin/auth/user/").status_code, 403)

    def test_alta_admin_impide_cambiar_ambito_y_estado(self):
        self.client.force_login(self.subenlace)
        url = reverse("admin:catalogo_tramite_add")
        self.assertEqual(self.client.get(url).status_code, 200)
        datos = {
            "nombre": "Nuevo", "tipo": "servicio", "direccion": self.otro.perfil.direccion_id,
            "genera_pago": "unknown", "estado": "publicado", "homoclave": "FALSA", "_save": "Guardar",
        }
        self.assertEqual(self.client.post(url, datos).status_code, 200)
        self.assertFalse(Tramite.objects.filter(nombre="Nuevo").exists())
        datos["direccion"] = self.subenlace.perfil.direccion_id
        response = self.client.post(url, datos)
        self.assertEqual(response.status_code, 302, response.content.decode())
        tramite = Tramite.objects.get(nombre="Nuevo")
        self.assertEqual(tramite.estado, Tramite.Estado.BORRADOR)
        self.assertEqual(tramite.homoclave, f"TESING{tramite.pk}")
        self.assertEqual(tramite.creado_por, self.subenlace)

    def test_editar_publicado_lo_devuelve_a_borrador(self):
        transicionar(self.subenlace, self.tramite.pk, "enviar")
        transicionar(self.enlace, self.tramite.pk, "validar")
        transicionar(self.asesor, self.tramite.pk, "publicar", "Correcto")
        self.client.force_login(self.subenlace)
        response = self.client.post(reverse("admin:catalogo_tramite_change", args=[self.tramite.pk]), {
            "nombre": "Predial actualizado", "tipo": "tramite", "genera_pago": "unknown", "_save": "Guardar",
        })
        self.assertEqual(response.status_code, 302, response.content.decode())
        self.tramite.refresh_from_db()
        self.assertEqual(self.tramite.estado, Tramite.Estado.BORRADOR)
        self.assertTrue(self.tramite.revisiones.filter(accion="editar", estado_anterior="publicado").exists())
        self.assertEqual(self.client.get(f"/api/tramites/{self.tramite.pk}/").status_code, 404)


class ConversionRegistroTests(TestCase):
    def setUp(self):
        self.root = get_user_model().objects.create_superuser("root", password="test-pass")
        self.otro = get_user_model().objects.create_user("otro", password="test-pass", is_staff=True)
        dependencia = Dependencia.objects.create(nombre="Tesorería", siglas="TES")
        self.direccion = Direccion.objects.create(dependencia=dependencia, nombre="Ingresos", siglas="ING")
        self.registro = RegistroImportado.objects.create(
            archivo_hash="a" * 64, hoja="Tesorería", fila=4, datos={
                "5: HOMOCLAVE": "ANTERIOR-1", "6: NOMBRE DE TRÁMITE": "Pago predial",
                "7: DESCRIPCIÓN": "Descripción", "8: FUNDAMENTO": "Fundamento",
                "9: REQUISITOS": "Identificación\nComprobante",
                "10: MODALIDAD": "Presencial", "11: PAGO": "Consultar costo",
                "12: TIEMPO": "5 días", "13: VIGENCIA": "Anual",
            }
        )

    def test_conversion_preserva_fuente_y_crea_borrador_una_sola_vez(self):
        tramite = convertir_registro(self.root, self.registro.pk, self.direccion, "tramite")
        self.assertEqual(tramite.estado, Tramite.Estado.BORRADOR)
        self.assertEqual(tramite.homoclave, f"TESING{tramite.pk}")
        self.assertEqual(tramite.origen_importado.datos["5: HOMOCLAVE"], "ANTERIOR-1")
        self.assertEqual(tramite.requisitos.get().descripcion, "Identificación\nComprobante")
        self.assertEqual(tramite.informacion_pago, "Consultar costo")
        self.assertIsNone(tramite.genera_pago)
        with self.assertRaises(ValidationError):
            convertir_registro(self.root, self.registro.pk, self.direccion, "tramite")
        self.assertEqual(Tramite.objects.count(), 1)

    def test_conversion_protegida_y_formulario_exige_tipo(self):
        with self.assertRaises(PermissionDenied):
            convertir_registro(self.otro, self.registro.pk, self.direccion, "servicio")
        url = reverse("admin:catalogo_registroimportado_convertir", args=[self.registro.pk])
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.root)
        response = self.client.post(url, {"direccion": self.direccion.pk, "tipo": ""})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Tramite.objects.exists())
        response = self.client.post(url, {"direccion": self.direccion.pk, "tipo": "servicio"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Tramite.objects.get().tipo, "servicio")
