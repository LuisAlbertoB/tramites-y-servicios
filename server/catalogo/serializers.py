from rest_framework import serializers

from .models import Categoria, Dependencia, Direccion, ReferenciaNormativa, Requisito, Tramite


class DependenciaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dependencia
        fields = ["id", "nombre", "siglas"]


class DireccionSerializer(serializers.ModelSerializer):
    dependencia = DependenciaSerializer()

    class Meta:
        model = Direccion
        fields = ["id", "nombre", "siglas", "dependencia", "ubicacion", "contacto", "latitud", "longitud",
                  "horarios", "telefono", "correo", "mapa_vinculo"]


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nombre", "descripcion"]


class RequisitoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Requisito
        fields = ["id", "nombre", "descripcion"]


class ReferenciaNormativaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReferenciaNormativa
        fields = ["nombre", "vinculo"]


class TramiteSerializer(serializers.ModelSerializer):
    direccion = DireccionSerializer()
    categorias = CategoriaSerializer(many=True)
    requisitos = RequisitoSerializer(many=True)
    referencias_normativas = ReferenciaNormativaSerializer(many=True, read_only=True)

    class Meta:
        model = Tramite
        fields = [
            "id", "nombre", "descripcion", "homoclave", "tipo", "direccion",
            "categorias", "requisitos", "referencias_normativas", "fundamento_juridico", "modalidad",
            "vinculo_oficial", "vinculo_formato", "genera_pago", "informacion_pago", "importe_pago", "moneda_pago", "fundamento_pago",
            "tiempo_respuesta", "vigencia", "ubicacion", "latitud", "longitud", "actualizado",
            "criterios", "restricciones", "pasos", "servicios_relacionados",
        ]
