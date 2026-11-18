from rest_framework import serializers

from .models import Categoria, Dependencia, Direccion, Requisito, Tramite


class DependenciaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dependencia
        fields = ["id", "nombre", "siglas"]


class DireccionSerializer(serializers.ModelSerializer):
    dependencia = DependenciaSerializer()

    class Meta:
        model = Direccion
        fields = ["id", "nombre", "siglas", "dependencia", "ubicacion", "contacto"]


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nombre", "descripcion"]


class RequisitoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Requisito
        fields = ["id", "nombre", "descripcion"]


class TramiteSerializer(serializers.ModelSerializer):
    direccion = DireccionSerializer()
    categorias = CategoriaSerializer(many=True)
    requisitos = RequisitoSerializer(many=True)

    class Meta:
        model = Tramite
        fields = [
            "id", "nombre", "descripcion", "homoclave", "tipo", "direccion",
            "categorias", "requisitos", "fundamento_juridico", "modalidad",
            "vinculo_oficial", "vinculo_formato", "genera_pago", "informacion_pago",
            "tiempo_respuesta", "vigencia", "ubicacion", "actualizado",
        ]
