from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.validators import URLValidator as DjangoURLValidator
from django.contrib.admin.models import CHANGE, LogEntry
from django.db import transaction
from django.db.models import Count, Q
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
    TRANSICIONES, aclarar_comentario, acciones_disponibles, atender_observacion, comentar, perfil_de,
    puede_atender_observaciones, puede_editar_tramites,
    puede_eliminar_tramite, reiniciar_por_edicion, tramites_visibles, transicionar,
)
from .models import Categoria, Dependencia, Direccion, Perfil, Requisito, Revision, Tramite
from .serializers import CategoriaSerializer, DependenciaSerializer, DireccionSerializer, RequisitoSerializer, TramiteSerializer


class UsuarioInterno(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user.is_authenticated and user.is_active and user.is_staff
            and (user.is_superuser or perfil_de(user) is not None)
        )


class TramiteInternoSerializer(TramiteSerializer):
    fuentes_importadas = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    acciones = serializers.SerializerMethodField()
    observaciones_pendientes = serializers.SerializerMethodField()
    puede_editar = serializers.SerializerMethodField()
    puede_eliminar = serializers.SerializerMethodField()
    puede_atender = serializers.SerializerMethodField()
    actualizado_por_nombre = serializers.CharField(source="actualizado_por.username", read_only=True, allow_null=True)

    class Meta(TramiteSerializer.Meta):
        fields = TramiteSerializer.Meta.fields + [
            "estado", "creado", "creado_por", "actualizado_por", "actualizado_por_nombre",
            "origen_importado", "fuentes_importadas",
            "acciones", "observaciones_pendientes", "puede_editar", "puede_eliminar", "puede_atender",
        ]

    def get_acciones(self, tramite):
        return acciones_disponibles(self.context["request"].user, tramite)

    def get_observaciones_pendientes(self, tramite):
        if hasattr(tramite, "total_pendientes"):
            return tramite.total_pendientes
        return tramite.revisiones.filter(pendiente=True).count()

    def get_puede_editar(self, tramite):
        return puede_editar_tramites(self.context["request"].user)

    def get_puede_eliminar(self, tramite):
        return puede_eliminar_tramite(self.context["request"].user, tramite)

    def get_puede_atender(self, tramite):
        return puede_atender_observaciones(self.context["request"].user)


class CoordenadasSerializerMixin:
    def validate(self, attrs):
        attrs = super().validate(attrs)
        latitud = attrs.get("latitud", getattr(self.instance, "latitud", None))
        longitud = attrs.get("longitud", getattr(self.instance, "longitud", None))
        if (latitud is None) != (longitud is None):
            raise ValidationError("Indica latitud y longitud juntas, o deja ambas vacías.")
        return attrs


class TramiteEscrituraSerializer(CoordenadasSerializerMixin, serializers.ModelSerializer):
    direccion = serializers.PrimaryKeyRelatedField(queryset=Direccion.objects.all())
    categorias = serializers.PrimaryKeyRelatedField(queryset=Categoria.objects.all(), many=True, required=False)
    requisitos = serializers.PrimaryKeyRelatedField(queryset=Requisito.objects.all(), many=True, required=False)

    class Meta:
        model = Tramite
        fields = [
            "direccion", "nombre", "descripcion", "tipo", "categorias", "requisitos",
            "fundamento_juridico", "modalidad", "vinculo_oficial", "vinculo_formato",
            "genera_pago", "informacion_pago", "importe_pago", "moneda_pago", "fundamento_pago",
            "tiempo_respuesta", "vigencia", "ubicacion", "latitud", "longitud",
            "criterios", "restricciones", "pasos", "servicios_relacionados",
        ]
        extra_kwargs = {
            "descripcion": {"trim_whitespace": False},
            "fundamento_juridico": {"trim_whitespace": False},
            "informacion_pago": {"trim_whitespace": False},
            "fundamento_pago": {"trim_whitespace": False},
            "moneda_pago": {"allow_blank": False},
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

    def validate(self, attrs):
        attrs = super().validate(attrs)
        importe = attrs.get("importe_pago", getattr(self.instance, "importe_pago", None))
        moneda = attrs.get("moneda_pago", getattr(self.instance, "moneda_pago", None))
        genera_pago = attrs.get("genera_pago", getattr(self.instance, "genera_pago", None))
        if (importe is None) != (moneda is None):
            raise ValidationError("Indica importe y moneda juntos, o deja ambos vacíos.")
        if importe is not None and genera_pago is False:
            raise ValidationError("Un trámite sin pago no puede tener un importe registrado.")
        relacionados = attrs.get("servicios_relacionados", getattr(self.instance, "servicios_relacionados", []) if self.instance else [])
        if not isinstance(relacionados, list):
            raise ValidationError("Los servicios relacionados deben ser una lista.")
        validador = DjangoURLValidator(schemes=["http", "https"])
        for indice, servicio in enumerate(relacionados):
            if not isinstance(servicio, dict):
                raise ValidationError({"servicios_relacionados": f"El servicio relacionado {indice + 1} no es válido."})
            nombre = servicio.get("nombre", "").strip()
            vinculo = servicio.get("vinculo", "").strip()
            if not nombre or set(servicio.keys()) - {"nombre", "vinculo"}:
                raise ValidationError({"servicios_relacionados": f"El servicio relacionado {indice + 1} no es válido."})
            if vinculo:
                try:
                    validador(vinculo)
                except DjangoValidationError as error:
                    raise ValidationError({"servicios_relacionados": f"El vínculo del servicio relacionado {indice + 1} no es válido."}) from error
        return attrs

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
        instance.actualizado_por = self.context["request"].user
        return super().update(instance, validated_data)


class RevisionSerializer(serializers.ModelSerializer):
    autor_nombre = serializers.CharField(source="autor.username", read_only=True)
    atendido_por_nombre = serializers.CharField(source="atendido_por.username", read_only=True, allow_null=True)

    class Meta:
        model = Revision
        fields = [
            "id", "autor", "accion", "estado_anterior", "estado_nuevo", "comentario",
            "pendiente", "atendido_por", "atendido_en", "creado", "autor_nombre", "atendido_por_nombre",
            "aclaracion_de",
        ]
        read_only_fields = fields


class DecisionSerializer(serializers.Serializer):
    accion = serializers.ChoiceField(choices=list(TRANSICIONES))
    comentario = serializers.CharField(required=False, allow_blank=True, default="")

class ComentarioSerializer(serializers.Serializer):
    comentario = serializers.CharField()


class SesionInterna(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [UsuarioInterno]

    def get(self, request):
        perfil = perfil_de(request.user)
        return Response({
            "username": request.user.get_username(),
            "rol": "root" if request.user.is_superuser else perfil.rol,
        })


class InternaMixin:
    authentication_classes = [SessionAuthentication]
    permission_classes = [UsuarioInterno]

    def get_queryset(self):
        return tramites_visibles(self.request.user).select_related(
            "direccion__dependencia", "actualizado_por"
        ).prefetch_related("categorias", "requisitos", "referencias_normativas")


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


class OrganizacionEscrituraSerializer(serializers.ModelSerializer):
    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            no_permitidos = set(data.keys()) - set(self.fields)
            if no_permitidos:
                raise ValidationError({campo: "Este campo no se puede modificar." for campo in sorted(no_permitidos)})
        return super().to_internal_value(data)


class DireccionPropiaSerializer(CoordenadasSerializerMixin, OrganizacionEscrituraSerializer):
    mapa_vinculo = serializers.URLField(max_length=1000, required=False, allow_blank=True,
                                        validators=[DjangoURLValidator(schemes=["http", "https"])])
    class Meta:
        model = Direccion
        fields = ["nombre", "siglas", "ubicacion", "contacto", "latitud", "longitud",
                  "horarios", "telefono", "correo", "mapa_vinculo"]

    def validate_nombre(self, nombre):
        if Direccion.objects.filter(
            dependencia=self.instance.dependencia, nombre=nombre,
        ).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Ya existe una dirección con este nombre en la dependencia.")
        return nombre


class DependenciaPropiaSerializer(OrganizacionEscrituraSerializer):
    class Meta:
        model = Dependencia
        fields = ["nombre", "siglas"]


class OrganizacionPropia(InternaMixin, APIView):
    def organizacion(self, request, bloquear=False):
        perfil = perfil_de(request.user)
        if not perfil or perfil.rol not in (Perfil.Rol.SUBENLACE, Perfil.Rol.ENLACE):
            raise PermissionDenied("Esta configuración corresponde al subenlace o enlace responsable.")
        if perfil.rol == Perfil.Rol.SUBENLACE:
            queryset = Direccion.objects.select_related("dependencia")
            if bloquear:
                queryset = queryset.select_for_update(of=("self",))
            return get_object_or_404(queryset, pk=perfil.direccion_id), DireccionPropiaSerializer, DireccionSerializer
        queryset = Dependencia.objects.all()
        if bloquear:
            queryset = queryset.select_for_update()
        return get_object_or_404(queryset, pk=perfil.dependencia_id), DependenciaPropiaSerializer, DependenciaSerializer

    def get(self, request):
        organizacion, _, lectura = self.organizacion(request)
        return Response(lectura(organizacion).data)

    @transaction.atomic
    def patch(self, request):
        organizacion, escritura, lectura = self.organizacion(request, bloquear=True)
        serializer = escritura(organizacion, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        cambios = [campo for campo, valor in serializer.validated_data.items() if getattr(organizacion, campo) != valor]
        if cambios:
            organizacion = serializer.save()
            LogEntry.objects.log_actions(
                request.user.pk, [organizacion], CHANGE,
                change_message=f"Configuración actualizada mediante API interna: {', '.join(cambios)}.",
            )
        return Response(lectura(organizacion).data)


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

    def get_queryset(self):
        queryset = super().get_queryset().annotate(
            total_pendientes=Count("revisiones", filter=Q(revisiones__pendiente=True))
        ).order_by("nombre", "id")
        estado = self.request.query_params.get("estado", "")
        if estado:
            if estado not in Tramite.Estado.values:
                raise ValidationError({"estado": "Selecciona un estado válido."})
            queryset = queryset.filter(estado=estado)
        pendientes = self.request.query_params.get("pendientes", "")
        if pendientes:
            if pendientes != "1":
                raise ValidationError({"pendientes": "El valor permitido es 1."})
            queryset = queryset.filter(total_pendientes__gt=0)
        consulta = self.request.query_params.get("q", "").strip()
        if consulta:
            queryset = queryset.filter(
                Q(nombre__icontains=consulta) | Q(homoclave__icontains=consulta)
            )
        return queryset

    def create(self, request, *args, **kwargs):
        if not puede_editar_tramites(request.user):
            raise PermissionDenied("Tu rol no permite crear trámites.")
        serializer = TramiteEscrituraSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            tramite = serializer.save(creado_por=request.user)
        return Response(TramiteInternoSerializer(tramite, context=self.get_serializer_context()).data, status=status.HTTP_201_CREATED)


class TramiteInterno(InternaMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TramiteInternoSerializer

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        tramite = get_object_or_404(self.get_queryset().prefetch_related(None).select_for_update(of=("self",)), pk=kwargs["pk"])
        if not puede_editar_tramites(request.user):
            raise PermissionDenied("Tu rol no permite editar trámites.")
        serializer = TramiteEscrituraSerializer(
            tramite, data=request.data, partial=kwargs.pop("partial", False), context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        tramite = serializer.save()
        return Response(TramiteInternoSerializer(tramite, context=self.get_serializer_context()).data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        tramite = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=kwargs["pk"])
        if not puede_eliminar_tramite(request.user, tramite):
            raise PermissionDenied("No tienes permiso para eliminar este trámite.")
        tramite.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RevisionesInternas(InternaMixin, APIView):
    def get(self, request, pk):
        tramite = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(RevisionSerializer(tramite.revisiones.select_related("autor", "atendido_por"), many=True).data)

    def post(self, request, pk):
        get_object_or_404(self.get_queryset(), pk=pk)
        serializer = ComentarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            revision = comentar(request.user, pk, serializer.validated_data["comentario"])
        except DjangoValidationError as error:
            raise ValidationError({"detail": error.messages}) from error
        return Response(RevisionSerializer(revision).data, status=status.HTTP_201_CREATED)


class TransicionInterna(InternaMixin, APIView):
    def post(self, request, pk):
        get_object_or_404(self.get_queryset(), pk=pk)
        decision = DecisionSerializer(data=request.data)
        decision.is_valid(raise_exception=True)
        try:
            tramite = transicionar(request.user, pk, **decision.validated_data)
        except DjangoValidationError as error:
            raise ValidationError({"detail": error.messages}) from error
        return Response(TramiteInternoSerializer(tramite, context={"request": request}).data)


class AtenderObservacionInterna(InternaMixin, APIView):
    def post(self, request, pk):
        revision = get_object_or_404(Revision, pk=pk, tramite__in=self.get_queryset())
        try:
            atender_observacion(request.user, revision.pk)
        except DjangoValidationError as error:
            raise ValidationError({"detail": error.messages}) from error
        return Response(status=status.HTTP_204_NO_CONTENT)


class AclaracionInterna(InternaMixin, APIView):
    def post(self, request, pk):
        get_object_or_404(Revision, pk=pk, tramite__in=self.get_queryset())
        serializer = ComentarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            revision = aclarar_comentario(request.user, pk, serializer.validated_data["comentario"])
        except DjangoValidationError as error:
            raise ValidationError({"detail": error.messages}) from error
        except DjangoPermissionDenied as error:
            raise PermissionDenied(str(error)) from error
        return Response(RevisionSerializer(revision).data, status=status.HTTP_201_CREATED)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CookieCSRF(InternaMixin, APIView):
    def get(self, request):
        return Response({"detail": "Cookie CSRF disponible."})
