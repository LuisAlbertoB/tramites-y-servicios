from django.core.validators import URLValidator
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView

from .api_interna import TramiteEscrituraSerializer, TramiteInternoSerializer
from .api_usuarios import SoloRoot, bloquear_roots
from .flujo import reiniciar_por_edicion
from .models import ReferenciaNormativa, Tramite


class ReferenciaEscrituraSerializer(serializers.Serializer):
    nombre = serializers.CharField(max_length=255)
    vinculo = serializers.URLField(max_length=1000, validators=[URLValidator(schemes=["http", "https"])])

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            rechazados = set(data.keys()) - set(self.fields)
            if rechazados:
                raise serializers.ValidationError({campo: "Este campo no se puede modificar." for campo in sorted(rechazados)})
        return super().to_internal_value(data)


class MatrizEscrituraSerializer(serializers.Serializer):
    vinculo_oficial = serializers.URLField(max_length=1000, allow_blank=True, required=False)
    vinculo_formato = serializers.URLField(max_length=1000, allow_blank=True, required=False)
    referencias_normativas = ReferenciaEscrituraSerializer(many=True, required=False)

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            rechazados = set(data.keys()) - set(self.fields)
            if rechazados:
                raise serializers.ValidationError({campo: "Este campo no se puede modificar." for campo in sorted(rechazados)})
        return super().to_internal_value(data)


class MatrizTramite(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [SoloRoot]

    @transaction.atomic
    def patch(self, request, pk):
        bloquear_roots(request.user)
        tramite = get_object_or_404(Tramite.objects.select_for_update(), pk=pk)
        datos = MatrizEscrituraSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        referencias = datos.validated_data.pop("referencias_normativas", None)
        escritura = TramiteEscrituraSerializer(tramite, data=datos.validated_data, partial=True, context={"request": request})
        escritura.is_valid(raise_exception=True)
        tramite = escritura.save()
        if referencias is not None:
            anteriores = list(tramite.referencias_normativas.values("nombre", "vinculo"))
            if referencias != anteriores:
                reiniciar_por_edicion(tramite, request.user)
                tramite.actualizado_por = request.user
                tramite.save(update_fields=["estado", "actualizado_por", "actualizado"])
                tramite.referencias_normativas.all().delete()
                for referencia in referencias:
                    ReferenciaNormativa.objects.create(tramite=tramite, **referencia)
        return Response(TramiteInternoSerializer(tramite, context={"request": request}).data, status=status.HTTP_200_OK)
