from pathlib import Path
from io import StringIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook
from rest_framework.test import APIClient
from reportlab.pdfgen import canvas

from .flujo import atender_observacion, transicionar
from .fuentes_oficiales import CATEGORIA_SLUGS, analizar_acuerdo, clave_tramite, dependencia_del_modelo
from .importacion import convertir_registro
from .models import Categoria, Dependencia, Direccion, Perfil, RegistroImportado, Requisito, Revision, Tramite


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

    def test_lista_publica_permite_cargar_grupos_completos_sin_cambiar_paginacion_predeterminada(self):
        for indice in range(12):
            Tramite.objects.create(
                direccion=self.publicado.direccion,
                nombre=f"Trámite público {indice}",
                tipo="tramite",
                estado=Tramite.Estado.PUBLICADO,
            )
        predeterminada = self.client.get("/api/tramites/")
        completa = self.client.get("/api/tramites/", {"page_size": 500})
        self.assertEqual(len(predeterminada.data["results"]), 12)
        self.assertIsNotNone(predeterminada.data["next"])
        self.assertEqual(len(completa.data["results"]), 13)
        self.assertIsNone(completa.data["next"])

    def test_coordenadas_publicas_y_restricciones_de_base_de_datos(self):
        self.publicado.latitud, self.publicado.longitud = "0", "-180"
        self.publicado.save()
        self.publicado.direccion.latitud, self.publicado.direccion.longitud = "16.75", "-93.10"
        self.publicado.direccion.save()
        datos = self.client.get(f"/api/tramites/{self.publicado.id}/").data
        self.assertEqual((datos["latitud"], datos["longitud"]), ("0.000000", "-180.000000"))
        self.assertEqual(datos["direccion"]["latitud"], "16.750000")
        for modelo, pk, datos_invalidos in (
            (Tramite, self.publicado.pk, {"latitud": None}),
            (Direccion, self.publicado.direccion_id, {"longitud": 181}),
        ):
            with self.assertRaises(IntegrityError), transaction.atomic():
                modelo.objects.filter(pk=pk).update(**datos_invalidos)

    def test_pago_publico_y_restricciones_de_base_de_datos(self):
        self.publicado.importe_pago, self.publicado.moneda_pago = "0", "MXN"
        self.publicado.fundamento_pago = "Fundamento de prueba"
        self.publicado.save()
        datos = self.client.get(f"/api/tramites/{self.publicado.id}/").data
        self.assertEqual((datos["importe_pago"], datos["moneda_pago"]), ("0.00", "MXN"))
        self.assertEqual(datos["fundamento_pago"], "Fundamento de prueba")
        for invalido in ({"moneda_pago": None}, {"importe_pago": -1}, {"genera_pago": False}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Tramite.objects.filter(pk=self.publicado.pk).update(**invalido)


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


class FuentesOficialesTests(TestCase):
    def test_acuerdo_extrae_modelos_tematicas_requisitos_y_plazos(self):
        texto = """\
A. Modelo Nacional de Trámites de Agua Potable
No. Trámite Requisitos
1
Actualización de Servicios Hidrosanitarios
1. Formato de solicitud autorizado.
2. Identificación oficial.
7 días
hábiles
2 Solicitud de Cancelación
1. Documento de propiedad.
Inmediato
"""
        modelos = analizar_acuerdo(texto)
        self.assertEqual(len(modelos), 2)
        self.assertEqual(modelos[0]["categoria"], "Agua Potable")
        self.assertEqual(modelos[0]["nombre"], "Actualización de Servicios Hidrosanitarios")
        self.assertEqual(modelos[0]["tiempo_respuesta"], "7 días hábiles")
        self.assertIn("Identificación oficial", modelos[0]["requisitos"])
        self.assertEqual(modelos[1]["tiempo_respuesta"], "Inmediato")

    def test_acuerdo_extrae_respuestas_en_linea_con_requisitos(self):
        texto = """\
A. Modelo Nacional de Trámites de Agua Potable
No. Trámite Requisitos
Aviso de Conclusión de Actividades
1. Formato de solicitud autorizado. Inmediato
2 Solicitud de Actualización
1. Formato de solicitud autorizado. 10 días
hábiles
"""
        modelos = analizar_acuerdo(texto)
        self.assertEqual(len(modelos), 2)
        self.assertEqual(modelos[0]["tiempo_respuesta"], "Inmediato")
        self.assertEqual(modelos[1]["tiempo_respuesta"], "10 días hábiles")

    def test_catastro_se_asigna_a_tematicas_oficiales_y_conserva_su_seccion(self):
        texto = """\
R. Modelo Nacional de trámites municipales para Catastro
No. Trámite Requisitos
1
Inscripción de Predio y Asignación de Clave Catastral
1. Formato de solicitud.
Inmediato
"""
        modelo = analizar_acuerdo(texto)[0]
        self.assertEqual(modelo["seccion"], "Catastro")
        self.assertEqual(modelo["categoria"], "Gestión del Ayuntamiento")
        self.assertIn(modelo["categoria"], CATEGORIA_SLUGS)
        self.assertIn("tematicas=gestion-del-ayuntamiento", modelo["url_oficial"])

    def test_clave_de_coincidencia_ignora_claves_de_area_no_modalidades(self):
        self.assertEqual(
            clave_tramite("Licencia de Funcionamiento (SDUM)"),
            clave_tramite("Licencia de Funcionamiento"),
        )
        self.assertNotEqual(
            clave_tramite("Licencia de Funcionamiento (Refrendo)"),
            clave_tramite("Licencia de Funcionamiento"),
        )

    def test_dependencia_del_modelo_se_resuelve_con_la_unidad_del_xls(self):
        self.assertEqual(
            dependencia_del_modelo({"seccion": "Desarrollo Económico", "numero": 1}),
            "Secretaría de Servicios Municipales",
        )
        self.assertEqual(
            dependencia_del_modelo({"seccion": "Desarrollo Económico", "numero": 14}),
            "Secretaría de Desarrollo Urbano",
        )
        self.assertEqual(
            dependencia_del_modelo({"seccion": "Catastro", "numero": 5}),
            "Tesorería Municipal",
        )

    def test_sincroniza_y_fusiona_xls_pdf_idempotentemente(self):
        with TemporaryDirectory() as directory:
            excel = Path(directory) / "municipio.xlsx"
            libro = Workbook()
            hoja = libro.active
            hoja.title = "SMAPA"
            hoja.append([])
            hoja.append([])
            hoja.append([
                "NÚMERO", "ENTIDAD FEDERATIVA", "MUNICIPIO", "INSTITUCION RESPONSABLE",
                "HOMOCLAVE", "NOMBRE DE TRÁMITE", "DESCRIPCIÓN", "FUNDAMENTO",
                "REQUISITOS", "MODALIDAD", "PAGO", "TIEMPO", "VIGENCIA",
            ])
            hoja.append([
                1, "Chiapas", "Tuxtla Gutiérrez", "Sistema Municipal de Agua Potable y Alcantarillado",
                "SMAPA-001", "Actualización de Servicios",
                "Descripción municipal", "Fundamento municipal", "Comprobante municipal",
                "Presencial", "No genera pago", "8 días", "Anual",
            ])
            hoja.append([
                2, "Chiapas", None, None, "SMAPA-002", "Trámite sin municipio",
                "Descripción", "", "", "", "", "", "",
            ])
            hoja.append([
                3, "Chiapas", "Tuxtla Gutiérrez Chiapas",
                "Sistema Municipal de Agua Potable y Alcantarillado",
                "SMAPA-003", "Trámite con entidad",
                "Descripción", "", "", "", "", "", "",
            ])
            tesoreria = libro.create_sheet(title="TESORERÍA")
            tesoreria.append([])
            tesoreria.append([])
            tesoreria.append([
                "NÚMERO", "ENTIDAD FEDERATIVA", "MUNICIPIO", "INSTITUCION RESPONSABLE",
                "HOMOCLAVE", "NOMBRE DE TRÁMITE", "DESCRIPCIÓN", "FUNDAMENTO",
                "REQUISITOS", "MODALIDAD", "PAGO", "TIEMPO", "VIGENCIA",
            ])
            tesoreria.append([
                1, "Chiapas", "Tuxtla Gutiérrez", "Tesorería Municipal", "TM-001",
                "Avalúo municipal", "Descripción", "", "", "", "", "", "",
            ])
            libro.save(excel)
            libro.close()

            pdf = Path(directory) / "acuerdo.pdf"
            documento = canvas.Canvas(str(pdf))
            for indice, linea in enumerate((
                "A. Modelo Nacional de Trámites de Agua Potable",
                "1",
                "Actualización de Servicios",
                "1. Documento nacional",
                "5 días",
                "hábiles",
                "R. Modelo Nacional de trámites municipales para Catastro",
                "1",
                "Inscripción de Predio y Asignación de Clave Catastral",
                "1. Formato de solicitud.",
                "Inmediato",
            )):
                documento.drawString(72, 760 - indice * 18, linea)
            documento.save()

            call_command("sincronizar_fuentes_oficiales", excel, pdf, stdout=StringIO())
            call_command("sincronizar_fuentes_oficiales", excel, pdf, stdout=StringIO())

        self.assertEqual(Tramite.objects.count(), 5)
        tramite = Tramite.objects.get(nombre="Actualización de Servicios")
        self.assertEqual(tramite.estado, Tramite.Estado.PUBLICADO)
        self.assertEqual(tramite.fuentes_importadas.count(), 2)
        self.assertEqual(list(tramite.categorias.values_list("nombre", flat=True)), ["Agua Potable"])
        self.assertEqual(tramite.tiempo_respuesta, "Modelo nacional (PDF): 5 días hábiles / Formato municipal (XLS): 8 días")
        self.assertIn("Comprobante municipal", tramite.requisitos.get().descripcion)
        self.assertIn("Documento nacional", tramite.requisitos.get().descripcion)
        self.assertEqual(tramite.direccion.ubicacion, "Calle Central y 2.ª Norte S/N, Colonia Centro, C.P. 29000, Tuxtla Gutiérrez, Chiapas")
        self.assertEqual(str(tramite.direccion.latitud), "16.755348")
        self.assertEqual(str(tramite.direccion.longitud), "-93.115470")
        self.assertEqual(
            Tramite.objects.get(nombre="Trámite sin municipio").direccion.dependencia.nombre,
            "Sistema Municipal de Agua Potable y Alcantarillado",
        )
        catastro = Tramite.objects.get(nombre="Inscripción de Predio y Asignación de Clave Catastral")
        self.assertEqual(list(catastro.categorias.values_list("nombre", flat=True)), ["Gestión del Ayuntamiento"])
        self.assertEqual(catastro.direccion.dependencia.nombre, "Tesorería Municipal")
        self.assertTrue(catastro.fuentes_importadas.filter(hoja="Catastro", fila=1).exists())


class SembrarDemostracionTests(TestCase):
    def crear_libro(self, path, instituciones=("Tesorería", None)):
        book = Workbook()
        sheet = book.active
        sheet.title = "Tesorería"
        sheet.append([])
        sheet.append([])
        sheet.append([
            "NÚMERO", "ENTIDAD", "MUNICIPIO", "INSTITUCIÓN", "HOMOCLAVE",
            "NOMBRE DE TRÁMITE", "DESCRIPCIÓN", "FUNDAMENTO", "REQUISITOS",
            "MODALIDAD", "PAGO", "TIEMPO", "VIGENCIA",
        ])
        sheet.append([1, "", "", instituciones[0], "TES-ING-001", "Pago predial",
                      "Descripción", "", "Requisito de fuente", "", "", "", ""])
        sheet.append([2, "", "", instituciones[1], "", "Servicio de atención",
                      "", "", "", "", "", "", ""])
        book.save(path)
        book.close()

    def test_siembra_publica_idempotente_con_fuente_y_ejemplo_identificados(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "datos.xlsx"
            self.crear_libro(path)
            call_command("sembrar_demostracion", path)
            pago = Tramite.objects.get(nombre="Pago predial")
            servicio = Tramite.objects.get(nombre="Servicio de atención")
            self.assertEqual(pago.estado, Tramite.Estado.PUBLICADO)
            self.assertEqual(servicio.tipo, "servicio")
            self.assertEqual(servicio.direccion.nombre, "Área no especificada")
            self.assertEqual(servicio.direccion.dependencia.nombre, "Tesorería")
            self.assertIn("DEMOSTRACIÓN NO VERIFICADOS", pago.descripcion)
            self.assertEqual(pago.origen_importado.datos["5: HOMOCLAVE"], "TES-ING-001")
            self.assertEqual(pago.requisitos.get(nombre="Requisitos del libro (sin verificar)").descripcion,
                             "Requisito de fuente")
            self.assertTrue(pago.requisitos.filter(nombre__startswith="Ejemplo ficticio").exists())
            self.assertTrue(pago.categorias.get().nombre.startswith("Ejemplo:"))
            pago.nombre = "Editado"
            pago.estado = Tramite.Estado.BORRADOR
            pago.save()
            call_command("sembrar_demostracion", path)
        self.assertEqual(Tramite.objects.count(), 2)
        self.assertEqual(RegistroImportado.objects.count(), 2)
        self.assertEqual(Requisito.objects.count(), 2)
        pago.refresh_from_db()
        self.assertEqual((pago.nombre, pago.estado), ("Editado", Tramite.Estado.BORRADOR))

    def test_instituciones_ambiguas_revierten_la_importacion(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "datos.xlsx"
            self.crear_libro(path, ("Tesorería", "Otra institución"))
            with self.assertRaises(CommandError):
                call_command("sembrar_demostracion", path)
        self.assertFalse(RegistroImportado.objects.exists())
        self.assertFalse(Dependencia.objects.exists())
        self.assertFalse(Tramite.objects.exists())


class UsuariosDemostracionTests(TestCase):
    def setUp(self):
        self.dependencia = Dependencia.objects.create(nombre="Tesorería", siglas="TES")
        self.direccion = Direccion.objects.create(dependencia=self.dependencia, nombre="Ingresos", siglas="ING")

    def test_creacion_roles_y_restablecimiento(self):
        salida = StringIO()
        call_command("crear_usuarios_demo", stdout=salida)
        usuarios = get_user_model().objects
        credenciales = dict(linea.split(": ", 1) for linea in salida.getvalue().splitlines() if linea.startswith(
            ("root_demo:", "subenlace_demo:", "enlace_demo:", "asesor_demo:")
        ))
        self.assertEqual(len(credenciales), 4)
        for nombre, password in credenciales.items():
            usuario = usuarios.get(username=nombre)
            self.assertTrue(usuario.is_staff)
            self.assertTrue(usuario.check_password(password))
        self.assertTrue(usuarios.get(username="root_demo").is_superuser)
        self.assertEqual(usuarios.get(username="subenlace_demo").perfil.direccion, self.direccion)
        self.assertEqual(usuarios.get(username="enlace_demo").perfil.dependencia, self.dependencia)
        self.assertEqual(usuarios.get(username="asesor_demo").perfil.rol, Perfil.Rol.ASESOR)
        with self.assertRaises(CommandError):
            call_command("crear_usuarios_demo", stdout=StringIO())
        self.assertEqual(usuarios.count(), 4)
        salida = StringIO()
        call_command("restablecer_password", "root_demo", stdout=salida)
        nuevo = salida.getvalue().strip().split(": ", 1)[1]
        root = usuarios.get(username="root_demo")
        self.assertTrue(root.check_password(nuevo))
        self.assertFalse(root.check_password(credenciales["root_demo"]))
        with self.assertRaises(CommandError):
            call_command("restablecer_password", "inexistente", stdout=StringIO())

    def test_sin_direccion_no_crea_ningun_usuario(self):
        self.direccion.delete()
        with self.assertRaises(CommandError):
            call_command("crear_usuarios_demo", stdout=StringIO())
        self.assertFalse(get_user_model().objects.exists())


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
            atender_observacion(self.otro, observacion.pk)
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
        self.assertEqual(self.tramite.actualizado_por, self.subenlace)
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
        self.assertTrue(tramite.fuentes_importadas.filter(pk=self.registro.pk).exists())
        self.assertEqual(tramite.requisitos.get().descripcion, "Identificación\nComprobante")
        self.assertEqual(tramite.informacion_pago, "Consultar costo")
        self.assertIsNone(tramite.genera_pago)
        with self.assertRaises(ValidationError):
            convertir_registro(self.root, self.registro.pk, self.direccion, "tramite")
        self.assertEqual(Tramite.objects.count(), 1)

    def test_no_reconvierte_fuente_asociada_como_fuente_secundaria(self):
        tramite = Tramite.objects.create(
            direccion=self.direccion, nombre="Fuente ya fusionada", tipo="tramite",
        )
        tramite.fuentes_importadas.add(self.registro)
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
