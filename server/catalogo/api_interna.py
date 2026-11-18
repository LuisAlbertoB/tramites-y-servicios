from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from .flujo import (
    TRANSICIONES, atender_observacion, perfil_de, puede_editar_tramites,
    puede_eliminar_tramite, reiniciar_por_edicion, tramites_visibles, transicionar,
)
from .models import Categoria, Direccion, Perfil, Requisito, Revision, Tramite
from .serializers import CategoriaSerializer, DireccionSerializer, RequisitoSerializer, TramiteSerializer


class UsuarioInterno(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user.is_authenticated and user.is_active and user.is_staff
            and (user.is_superuser or perfil_de(user) is not None)
        )


class TramiteInternoSerializer(TramiteSerializer):
    class Meta(TramiteSerializer.Meta):
        fields = TramiteSerializer.Meta.fields + ["estado", "creado", "creado_por", "origen_importado"]


class TramiteEscrituraSerializer(serializers.ModelSerializer):
    direccion = serializers.PrimaryKeyRelatedField(queryset=Direccion.objects.all())
    categorias = serializers.PrimaryKeyRelatedField(queryset=Categoria.objects.all(), many=True, required=False)
    requisitos = serializers.PrimaryKeyRelatedField(queryset=Requisito.objects.all(), many=True, required=False)

    class Meta:
        model = Tramite
        fields = [
            "direccion", "nombre", "descripcion", "tipo", "categorias", "requisitos",
            "fundamento_juridico", "modalidad", "vinculo_oficial", "vinculo_formato",
            "genera_pago", "informacion_pago", "tiempo_respuesta", "vigencia", "ubicacion",
        ]
        extra_kwargs = {
            "descripcion": {"trim_whitespace": False},
            "fundamento_juridico": {"trim_whitespace": False},
            "informacion_pago": {"trim_whitespace": False},
            "ubicacion": {"trim_whitespace": False},
        }

    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            fields.pop("direccion")
        else:
            usuario = self.context["request"].user
            if not usuario.is_superuser:
                perfil = perfil_de(usuario)
                fields["direccion"].queryset = Direccion.objects.filter(pk=perfil.direccion_id)
        return fields

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            no_permitidos = set(data.keys()) - set(self.fields)
            if no_permitidos:
                raise ValidationError({campo: "Este campo no se puede modificar." for campo in sorted(no_permitidos)})
        return super().to_internal_value(data)

    def update(self, instance, validated_data):
        cambios = False
        for campo, valor in validated_data.items():
            if campo in ("categorias", "requisitos"):
                cambios |= set(getattr(instance, campo).values_list("pk", flat=True)) != {obj.pk for obj in valor}
            else:
                cambios |= getattr(instance, campo) != valor
        if not cambios:
            return instance
        reiniciar_por_edicion(instance, self.context["request"].user)
        return super().update(instance, validated_data)


class RevisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Revision
        fields = [
            "id", "autor", "accion", "estado_anterior", "estado_nuevo", "comentario",
            "pendiente", "atendido_por", "atendido_en", "creado",
        ]
        read_only_fields = fields


class DecisionSerializer(serializers.Serializer):
    accion = serializers.ChoiceField(choices=list(TRANSICIONES))
    comentario = serializers.CharField(required=False, allow_blank=True, default="")


class InternaMixin:
    authentication_classes = [SessionAuthentication]
    permission_classes = [UsuarioInterno]

    def get_queryset(self):
        return tramites_visibles(self.request.user).select_related(
            "direccion__dependencia"
        ).prefetch_related("categorias", "requisitos")


class DireccionesInternas(InternaMixin, generics.ListAPIView):
    serializer_class = DireccionSerializer

    def get_queryset(self):
        usuario = self.request.user
        queryset = Direccion.objects.select_related("dependencia")
        if usuario.is_superuser:
            return queryset
        perfil = perfil_de(usuario)
        if perfil.rol == Perfil.Rol.SUBENLACE:
            return queryset.filter(pk=perfil.direccion_id)
        if perfil.rol == Perfil.Rol.ENLACE:
            return queryset.filter(dependencia_id=perfil.dependencia_id)
        return queryset


class CatalogoInternoMixin(InternaMixin):
    def create(self, request, *args, **kwargs):
        if not puede_editar_tramites(request.user):
            raise PermissionDenied("Tu rol no permite crear elementos del catálogo.")
        return super().create(request, *args, **kwargs)


class CategoriasInternas(CatalogoInternoMixin, generics.ListCreateAPIView):
    serializer_class = CategoriaSerializer

    def get_queryset(self):
        return Categoria.objects.all()


class RequisitosInternos(CatalogoInternoMixin, generics.ListCreateAPIView):
    serializer_class = RequisitoSerializer

    def get_queryset(self):
        return Requisito.objects.all().order_by("id")


class TramitesInternos(InternaMixin, generics.ListCreateAPIView):
    serializer_class = TramiteInternoSerializer

    def create(self, request, *args, **kwargs):
        if not puede_editar_tramites(request.user):
            raise PermissionDenied("Tu rol no permite crear trámites.")
        serializer = TramiteEscrituraSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            tramite = serializer.save(creado_por=request.user)
        return Response(TramiteInternoSerializer(tramite).data, status=status.HTTP_201_CREATED)


class TramiteInterno(InternaMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TramiteInternoSerializer

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        tramite = get_object_or_404(self.get_queryset().prefetch_related(None).select_for_update(), pk=kwargs["pk"])
        if not puede_editar_tramites(request.user):
            raise PermissionDenied("Tu rol no permite editar trámites.")
        serializer = TramiteEscrituraSerializer(
            tramite, data=request.data, partial=kwargs.pop("partial", False), context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        tramite = serializer.save()
        return Response(TramiteInternoSerializer(tramite).data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        tramite = get_object_or_404(self.get_queryset().select_for_update(), pk=kwargs["pk"])
        if not puede_eliminar_tramite(request.user, tramite):
            raise PermissionDenied("No tienes permiso para eliminar este trámite.")
        tramite.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RevisionesInternas(InternaMixin, APIView):
    def get(self, request, pk):
        tramite = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(RevisionSerializer(tramite.revisiones.all(), many=True).data)


class TransicionInterna(InternaMixin, APIView):
    def post(self, request, pk):
        get_object_or_404(self.get_queryset(), pk=pk)
        decision = DecisionSerializer(data=request.data)
        decision.is_valid(raise_exception=True)
        try:
            tramite = transicionar(request.user, pk, **decision.validated_data)
        except DjangoValidationError as error:
            raise ValidationError({"detail": error.messages}) from error
        return Response(TramiteInternoSerializer(tramite).data)


class AtenderObservacionInterna(InternaMixin, APIView):
    def post(self, request, pk):
        revision = get_object_or_404(Revision, pk=pk, tramite__in=self.get_queryset())
        try:
            atender_observacion(request.user, revision.pk)
        except DjangoValidationError as error:
            raise ValidationError({"detail": error.messages}) from error
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CookieCSRF(InternaMixin, APIView):
    def get(self, request):
        return Response({"detail": "Cookie CSRF disponible."})
