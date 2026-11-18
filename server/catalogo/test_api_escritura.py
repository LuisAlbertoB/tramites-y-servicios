from django.test import Client
from django.urls import reverse

from .flujo import transicionar
from .models import Categoria, Requisito, Tramite
from .test_export_api import DatosInternosTests


class EscrituraTramitesTests(DatosInternosTests):
    def test_catalogos_internos_y_direcciones_por_ambito(self):
        self.client.force_login(self.sub)
        direcciones = self.client.get(reverse("interno-direcciones")).json()["results"]
        self.assertEqual([x["id"] for x in direcciones], [self.sub.perfil.direccion_id])
        categoria = self.client.post(
            reverse("interno-categorias"), {"nombre": "Ciudadanía"}, content_type="application/json"
        )
        self.assertEqual(categoria.status_code, 201)
        requisito = self.client.post(
            reverse("interno-requisitos"), {"nombre": "Identificación"}, content_type="application/json"
        )
        self.assertEqual(requisito.status_code, 201)
        self.assertTrue(any(x["id"] == categoria.json()["id"] for x in self.client.get(reverse("interno-categorias")).json()["results"]))
        self.client.force_login(self.enlace)
        self.assertEqual(
            self.client.post(reverse("interno-categorias"), {"nombre": "No"}, content_type="application/json").status_code, 403
        )

    def test_creacion_limitada_a_direccion_y_campos_permitidos(self):
        url = reverse("interno-tramites")
        self.client.force_login(self.sub)
        payload = {"nombre": "Nuevo", "tipo": "servicio", "direccion": self.ajeno.perfil.direccion_id}
        self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, 400)
        payload["direccion"] = self.sub.perfil.direccion_id
        payload["estado"] = "publicado"
        self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, 400)
        del payload["estado"]
        response = self.client.post(url, payload, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        tramite = Tramite.objects.get(pk=response.json()["id"])
        self.assertEqual(tramite.estado, Tramite.Estado.BORRADOR)
        self.assertEqual(tramite.creado_por, self.sub)
        self.assertEqual(tramite.homoclave, f"TESING{tramite.pk}")
        self.client.force_login(self.enlace)
        self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, 403)

    def test_editar_publicado_reinicia_solo_si_cambian_datos(self):
        transicionar(self.sub, self.tramite.pk, "enviar")
        transicionar(self.enlace, self.tramite.pk, "validar")
        transicionar(self.asesor, self.tramite.pk, "publicar", "Revisado")
        self.client.force_login(self.sub)
        url = reverse("interno-tramite", args=[self.tramite.pk])
        response = self.client.patch(url, {"descripcion": self.tramite.descripcion}, content_type="application/json")
        self.assertEqual(response.json()["estado"], "publicado")
        response = self.client.patch(url, {"nombre": "Corregido"}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["estado"], "borrador")
        self.assertTrue(self.tramite.revisiones.filter(accion="editar", estado_anterior="publicado").exists())
        self.assertEqual(self.client.get(reverse("tramite", args=[self.tramite.pk])).status_code, 404)

    def test_relaciones_y_rechazo_de_actualizaciones_no_autorizadas(self):
        transicionar(self.sub, self.tramite.pk, "enviar")
        url = reverse("interno-tramite", args=[self.tramite.pk])
        self.client.force_login(self.sub)
        categoria = Categoria.objects.create(nombre="Impuestos")
        requisito = Requisito.objects.create(nombre="Nuevo requisito")
        for field, value in (("estado", "publicado"), ("homoclave", "FALSA"), ("direccion", self.ajeno.perfil.direccion_id)):
            self.assertEqual(self.client.patch(url, {field: value}, content_type="application/json").status_code, 400)
        response = self.client.patch(url, {"nombre": "Nombre inválido", "requisitos": [999999]}, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.tramite.refresh_from_db()
        self.assertEqual(self.tramite.estado, Tramite.Estado.REVISION_DEPENDENCIA)
        self.assertEqual(self.tramite.nombre, "=1+1")
        response = self.client.patch(
            url, {"categorias": [categoria.pk], "requisitos": [requisito.pk]}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["estado"], "borrador")
        self.assertEqual([x["id"] for x in response.json()["requisitos"]], [requisito.pk])
        self.client.force_login(self.enlace)
        self.assertEqual(self.client.patch(url, {"nombre": "No"}, content_type="application/json").status_code, 403)
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.patch(url, {"nombre": "No"}, content_type="application/json").status_code, 404)

    def test_eliminacion_limitada_a_propietario_y_estado(self):
        otro = Tramite.objects.create(
            direccion=self.sub.perfil.direccion, tipo="tramite", nombre="Otro", creado_por=self.root
        )
        self.client.force_login(self.sub)
        self.assertEqual(self.client.delete(reverse("interno-tramite", args=[otro.pk])).status_code, 403)
        transicionar(self.sub, self.tramite.pk, "enviar")
        self.assertEqual(self.client.delete(reverse("interno-tramite", args=[self.tramite.pk])).status_code, 403)
        self.client.force_login(self.root)
        self.assertEqual(self.client.delete(reverse("interno-tramite", args=[self.publicado.pk])).status_code, 204)
        self.client.force_login(self.sub)
        propio = Tramite.objects.create(
            direccion=self.sub.perfil.direccion, tipo="tramite", nombre="Propio", creado_por=self.sub
        )
        self.assertEqual(self.client.delete(reverse("interno-tramite", args=[propio.pk])).status_code, 204)

    def test_escritura_con_sesion_requiere_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.sub)
        url = reverse("interno-tramite", args=[self.tramite.pk])
        payload = {"nombre": "Nuevo"}
        self.assertEqual(cliente.patch(url, payload, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(
            cliente.patch(url, payload, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 200
        )
