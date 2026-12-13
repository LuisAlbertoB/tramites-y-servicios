from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import filters, generics, serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from .api_usuarios import SoloRoot, bloquear_roots
from .catalogos_compartidos import reiniciar_tramites_asociados
from .models import Categoria, Requisito


class CatalogoSerializer(serializers.ModelSerializer):
    tramites_asociados = serializers.IntegerField(read_only=True)

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            rechazados = set(data.keys()) - {"nombre", "descripcion"}
            if rechazados:
                raise ValidationError({campo: "Este campo no se puede modificar." for campo in sorted(rechazados)})
        return super().to_internal_value(data)


class CategoriaRootSerializer(CatalogoSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nombre", "descripcion", "tramites_asociados"]


class RequisitoRootSerializer(CatalogoSerializer):
    class Meta:
        model = Requisito
        fields = ["id", "nombre", "descripcion", "tramites_asociados"]


class ConflictoCatalogo(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "No se pudo guardar por un conflicto de integridad. Comprueba los datos e inténtalo de nuevo."
    default_code = "conflicto_catalogo"


class CatalogosRootMixin:
    authentication_classes = [SessionAuthentication]
    permission_classes = [SoloRoot]

    def get_queryset(self):
        return self.model.objects.annotate(tramites_asociados=Count("tramites")).order_by("nombre", "pk")

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                elemento = serializer.save()
                LogEntry.objects.log_actions(request.user.pk, [elemento], ADDITION, change_message="Creado mediante API interna.")
        except IntegrityError as error:
            raise ConflictoCatalogo() from error
        return Response(self.get_serializer(self.get_queryset().get(pk=elemento.pk)).data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        elemento = get_object_or_404(self.model.objects.select_for_update(), pk=kwargs["pk"])
        serializer = self.get_serializer(elemento, data=request.data, partial=kwargs.pop("partial", False))
        serializer.is_valid(raise_exception=True)
        cambios = [campo for campo, valor in serializer.validated_data.items() if getattr(elemento, campo) != valor]
        if cambios:
            try:
                with transaction.atomic():
                    reiniciar_tramites_asociados(elemento, request.user, "Edición")
                    elemento = serializer.save()
                    LogEntry.objects.log_actions(
                        request.user.pk, [elemento], CHANGE,
                        change_message=f"Actualizado mediante API interna: {', '.join(cambios)}.",
                    )
            except IntegrityError as error:
                raise ConflictoCatalogo() from error
        return Response(self.get_serializer(self.get_queryset().get(pk=elemento.pk)).data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        elemento = get_object_or_404(self.model.objects.select_for_update(), pk=kwargs["pk"])
        reiniciar_tramites_asociados(elemento, request.user, "Eliminación")
        LogEntry.objects.log_actions(request.user.pk, [elemento], DELETION, change_message="Eliminado mediante API interna.")
        elemento.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CategoriasRoot(CatalogosRootMixin, generics.ListCreateAPIView):
    model = Categoria
    serializer_class = CategoriaRootSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["nombre", "descripcion"]


class CategoriaRoot(CatalogosRootMixin, generics.RetrieveUpdateDestroyAPIView):
    model = Categoria
    serializer_class = CategoriaRootSerializer


class RequisitosRoot(CatalogosRootMixin, generics.ListCreateAPIView):
    model = Requisito
    serializer_class = RequisitoRootSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["nombre", "descripcion"]


class RequisitoRoot(CatalogosRootMixin, generics.RetrieveUpdateDestroyAPIView):
    model = Requisito
    serializer_class = RequisitoRootSerializer
