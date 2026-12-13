from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.core.validators import URLValidator
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError, RestrictedError
from django.shortcuts import get_object_or_404
from rest_framework import filters, generics, serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from .api_interna import CoordenadasSerializerMixin
from .api_usuarios import SoloRoot, bloquear_roots
from .models import Dependencia, Direccion


class DatosOrganizacionSerializer(serializers.ModelSerializer):
    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            permitidos = {nombre for nombre, campo in self.fields.items() if not campo.read_only}
            rechazados = set(data.keys()) - permitidos
            if rechazados:
                raise ValidationError({campo: "Este campo no se puede modificar." for campo in sorted(rechazados)})
        return super().to_internal_value(data)


class DependenciaAdministracionSerializer(DatosOrganizacionSerializer):
    class Meta:
        model = Dependencia
        fields = ["id", "nombre", "siglas"]


class DireccionAdministracionSerializer(CoordenadasSerializerMixin, DatosOrganizacionSerializer):
    dependencia_nombre = serializers.CharField(source="dependencia.nombre", read_only=True)
    mapa_vinculo = serializers.URLField(max_length=1000, required=False, allow_blank=True,
                                        validators=[URLValidator(schemes=["http", "https"])])

    class Meta:
        model = Direccion
        fields = ["id", "nombre", "siglas", "dependencia", "dependencia_nombre", "ubicacion", "contacto", "latitud", "longitud",
                  "horarios", "telefono", "correo", "mapa_vinculo"]


class OrganizacionProtegida(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "La organización tiene registros asociados y no puede eliminarse."
    default_code = "organizacion_protegida"


class ConflictoOrganizacion(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "No se pudo guardar por un conflicto de integridad. Comprueba los datos e inténtalo de nuevo."
    default_code = "conflicto_organizacion"


class OrganizacionesMixin:
    authentication_classes = [SessionAuthentication]
    permission_classes = [SoloRoot]

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                organizacion = serializer.save()
                LogEntry.objects.log_actions(request.user.pk, [organizacion], ADDITION, change_message="Creado mediante API interna.")
        except IntegrityError as error:
            raise ConflictoOrganizacion() from error
        return Response(self.get_serializer(organizacion).data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        organizacion = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"])
        serializer = self.get_serializer(organizacion, data=request.data, partial=kwargs.pop("partial", False))
        serializer.is_valid(raise_exception=True)
        cambios = [campo for campo, valor in serializer.validated_data.items() if getattr(organizacion, campo) != valor]
        if cambios:
            try:
                with transaction.atomic():
                    organizacion = serializer.save()
                    LogEntry.objects.log_actions(
                        request.user.pk, [organizacion], CHANGE,
                        change_message=f"Actualizado mediante API interna: {', '.join(cambios)}.",
                    )
            except IntegrityError as error:
                raise ConflictoOrganizacion() from error
        return Response(self.get_serializer(organizacion).data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        organizacion = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"])
        try:
            with transaction.atomic():
                LogEntry.objects.log_actions(request.user.pk, [organizacion], DELETION, change_message="Eliminado mediante API interna.")
                organizacion.delete()
        except (ProtectedError, RestrictedError) as error:
            raise OrganizacionProtegida() from error
        return Response(status=status.HTTP_204_NO_CONTENT)


class DependenciasRoot(OrganizacionesMixin, generics.ListCreateAPIView):
    queryset = Dependencia.objects.order_by("nombre", "pk")
    serializer_class = DependenciaAdministracionSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["nombre", "siglas"]


class DependenciaRoot(OrganizacionesMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Dependencia.objects.order_by("nombre", "pk")
    serializer_class = DependenciaAdministracionSerializer


class DireccionesRoot(OrganizacionesMixin, generics.ListCreateAPIView):
    queryset = Direccion.objects.select_related("dependencia").order_by("nombre", "pk")
    serializer_class = DireccionAdministracionSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["nombre", "siglas", "dependencia__nombre"]


class DireccionRoot(OrganizacionesMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Direccion.objects.select_related("dependencia").order_by("nombre", "pk")
    serializer_class = DireccionAdministracionSerializer
