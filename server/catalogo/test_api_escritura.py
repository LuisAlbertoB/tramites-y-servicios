from django.test import Client
from django.urls import reverse

from .flujo import transicionar
from .models import Auditoria, Categoria, ReferenciaNormativa, Requisito, Tramite
from .test_export_api import DatosInternosTests


class EscrituraTramitesTests(DatosInternosTests):
    def test_matriz_actualiza_vinculos_y_referencias_sin_perder_fundamento(self):
        self.client.force_login(self.root)
        self.publicado.fundamento_juridico = "Texto anterior"
        self.publicado.save()
        url = reverse("interno-matriz-tramite", args=[self.publicado.pk])
        datos = {
            "vinculo_oficial": "https://ejemplo.test/tramite",
            "vinculo_formato": "https://ejemplo.test/formato",
            "referencias_normativas": [
                {"nombre": "Reglamento", "vinculo": "https://ejemplo.test/reglamento"},
                {"nombre": "Ley", "vinculo": "https://ejemplo.test/ley"},
            ],
        }
        for invalido in (
            {"referencias_normativas": [{"nombre": "Sin vínculo"}]},
            {"referencias_normativas": [{"nombre": "Inválido", "vinculo": "ftp://ejemplo.test/ley"}]},
            {"referencias_normativas": [{"nombre": "Inválido", "vinculo": "https://ejemplo.test/ley", "extra": 1}]},
            {"nombre": "No autorizado"},
        ):
            self.assertEqual(self.client.patch(url, invalido, content_type="application/json").status_code, 400)
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.PUBLICADO)
        respuesta = self.client.patch(url, datos, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content.decode())
        self.assertEqual(respuesta.json()["referencias_normativas"], datos["referencias_normativas"])
        self.assertEqual(respuesta.json()["fundamento_juridico"], "Texto anterior")
        self.assertEqual(
            Auditoria.objects.filter(
                content_type__model="referencianormativa", tramite=self.publicado,
                accion=Auditoria.Accion.CREAR,
            ).count(),
            2,
        )
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.BORRADOR)
        self.assertEqual(self.publicado.actualizado_por, self.root)
        self.assertEqual(self.publicado.revisiones.count(), 1)
        self.assertEqual(self.client.get(reverse("tramite", args=[self.publicado.pk])).status_code, 404)
        self.publicado.estado = Tramite.Estado.PUBLICADO
        self.publicado.save()
        self.assertEqual(self.client.patch(url, datos, content_type="application/json").status_code, 200)
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.PUBLICADO)
        self.assertEqual(self.publicado.revisiones.count(), 1)
        ficha = self.client.get(reverse("tramite", args=[self.publicado.pk])).json()
        self.assertEqual(ficha["referencias_normativas"], datos["referencias_normativas"])
        self.assertEqual(self.client.patch(url, {"referencias_normativas": []}, content_type="application/json").status_code, 200)
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.BORRADOR)
        self.assertFalse(ReferenciaNormativa.objects.filter(tramite=self.publicado).exists())
        self.assertEqual(
            Auditoria.objects.filter(
                content_type__model="referencianormativa", tramite=self.publicado,
                accion=Auditoria.Accion.ELIMINAR,
            ).count(),
            2,
        )

    def test_matriz_solo_root_y_requiere_csrf(self):
        url = reverse("interno-matriz-tramite", args=[self.tramite.pk])
        for usuario in (self.sub, self.enlace, self.asesor, self.ajeno):
            self.client.force_login(usuario)
            self.assertEqual(self.client.patch(url, {"referencias_normativas": []}, content_type="application/json").status_code, 403)
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.root)
        self.assertEqual(cliente.patch(url, {}, content_type="application/json").status_code, 403)
        csrf = cliente.get(reverse("interno-csrf")).cookies["csrftoken"].value
        self.assertEqual(cliente.patch(url, {}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf).status_code, 200)

    def test_ficha_enriquecida_admite_datos_prueba_y_valida_vinculos(self):
        self.client.force_login(self.root)
        url = reverse("interno-tramite", args=[self.publicado.pk])
        datos = {
            "criterios": "Solo residentes de prueba",
            "restricciones": "No aplica a inmuebles ficticios",
            "pasos": "1. Preparar documentos\n2. Enviar solicitud",
            "servicios_relacionados": [
                {"nombre": "Servicio relacionado", "vinculo": "https://ejemplo.test/servicio"},
            ],
        }
        respuesta = self.client.patch(url, datos, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200, respuesta.content.decode())
        self.publicado.refresh_from_db()
        self.publicado.estado = Tramite.Estado.PUBLICADO
        self.publicado.save()
        ficha = self.client.get(reverse("tramite", args=[self.publicado.pk])).json()
        self.assertEqual(ficha["criterios"], datos["criterios"])
        self.assertEqual(ficha["pasos"], datos["pasos"])
        self.assertEqual(ficha["servicios_relacionados"], datos["servicios_relacionados"])
        for invalido in (
            {"servicios_relacionados": "no es una lista"},
            {"servicios_relacionados": [{"nombre": "Sin vínculo", "vinculo": "ftp://ejemplo.test"}]},
            {"servicios_relacionados": [{"nombre": "", "vinculo": ""}]},
            {"servicios_relacionados": [{"nombre": "Extra", "vinculo": "", "extra": True}]},
        ):
            self.assertEqual(self.client.patch(url, invalido, content_type="application/json").status_code, 400)

    def test_pago_estructurado_valida_par_importe_moneda_y_flujo(self):
        self.client.force_login(self.root)
        url = reverse("interno-tramite", args=[self.publicado.pk])
        for datos in (
            {"importe_pago": "10.00"},
            {"moneda_pago": "MXN"},
            {"importe_pago": "-1", "moneda_pago": "MXN"},
            {"importe_pago": "1", "moneda_pago": "mxn"},
            {"importe_pago": "1", "moneda_pago": "MXN", "genera_pago": False},
        ):
            self.assertEqual(self.client.patch(url, datos, content_type="application/json").status_code, 400)
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.PUBLICADO)
        respuesta = self.client.patch(url, {
            "importe_pago": "0", "moneda_pago": "MXN", "fundamento_pago": "Fundamento de prueba",
        }, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual((respuesta.json()["importe_pago"], respuesta.json()["moneda_pago"]), ("0.00", "MXN"))
        self.assertEqual(respuesta.json()["estado"], "borrador")
        self.assertEqual(self.client.patch(url, {"genera_pago": False}, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"moneda_pago": None}, content_type="application/json").status_code, 400)
        respuesta = self.client.patch(url, {
            "genera_pago": False, "importe_pago": None, "moneda_pago": None,
        }, content_type="application/json")
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.json()["importe_pago"])
        self.assertFalse(respuesta.json()["genera_pago"])

    def test_usuario_ultima_modificacion_en_edicion_y_transicion(self):
        url = reverse("interno-tramite", args=[self.tramite.pk])
        self.client.force_login(self.sub)
        sin_cambios = self.client.patch(url, {"nombre": self.tramite.nombre}, content_type="application/json")
        self.assertIsNone(sin_cambios.json()["actualizado_por"])
        editado = self.client.patch(url, {"nombre": "Nuevo nombre"}, content_type="application/json")
        self.assertEqual(editado.json()["actualizado_por_nombre"], "sub")
        self.assertEqual(self.client.patch(url, {"actualizado_por": self.root.pk}, content_type="application/json").status_code, 400)
        transicionar(self.sub, self.tramite.pk, "enviar")
        transicionar(self.enlace, self.tramite.pk, "validar")
        self.client.force_login(self.asesor)
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.json()["actualizado_por_nombre"], "enlace")
        self.assertNotIn("actualizado_por", self.client.get(reverse("tramites")).json()["results"][0])

    def test_coordenadas_de_tramite_validadas_y_sujetas_al_flujo(self):
        self.client.force_login(self.root)
        url = reverse("interno-tramite", args=[self.publicado.pk])
        for datos in (
            {"latitud": "16.75"},
            {"latitud": "91", "longitud": "0"},
            {"latitud": "0", "longitud": "-181"},
        ):
            self.assertEqual(self.client.patch(url, datos, content_type="application/json").status_code, 400)
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.PUBLICADO)
        response = self.client.patch(url, {"latitud": "0", "longitud": "-180"}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()["latitud"], response.json()["longitud"]), ("0.000000", "-180.000000"))
        self.assertEqual(response.json()["estado"], "borrador")
        self.assertEqual(self.client.patch(url, {"latitud": None}, content_type="application/json").status_code, 400)
        response = self.client.patch(url, {"latitud": None, "longitud": None}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["latitud"])
        self.assertIsNone(response.json()["longitud"])

    def test_root_edita_vinculos_sin_cambiar_otros_campos_y_reinicia_publicacion(self):
        self.client.force_login(self.root)
        url = reverse("interno-tramite", args=[self.publicado.pk])
        datos = {"vinculo_oficial": "https://ejemplo.test/tramite", "vinculo_formato": "https://ejemplo.test/formato"}
        sin_cambios = self.client.patch(url, {"vinculo_oficial": "", "vinculo_formato": ""}, content_type="application/json")
        self.assertEqual(sin_cambios.status_code, 200)
        self.assertEqual(sin_cambios.json()["estado"], "publicado")
        self.assertFalse(self.publicado.revisiones.exists())
        invalido = self.client.patch(url, {**datos, "vinculo_formato": "no-es-una-url"}, content_type="application/json")
        self.assertEqual(invalido.status_code, 400)
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.estado, Tramite.Estado.PUBLICADO)
        response = self.client.patch(url, datos, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["estado"], "borrador")
        self.publicado.refresh_from_db()
        self.assertEqual(self.publicado.nombre, "Publicado")
        self.assertEqual(self.publicado.vinculo_oficial, datos["vinculo_oficial"])
        self.assertEqual(self.publicado.vinculo_formato, datos["vinculo_formato"])
        self.assertTrue(self.publicado.revisiones.filter(autor=self.root, accion="editar", estado_anterior="publicado").exists())
        self.assertEqual(self.client.get(reverse("tramite", args=[self.publicado.pk])).status_code, 404)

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
