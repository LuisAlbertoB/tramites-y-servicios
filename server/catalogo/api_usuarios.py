from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth import get_user_model, password_validation, update_session_auth_hash
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models.deletion import ProtectedError, RestrictedError
from django.shortcuts import get_object_or_404
from rest_framework import filters, generics, serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from .models import Dependencia, Direccion, Perfil

User = get_user_model()


class SoloRoot(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user.is_authenticated and user.is_active and user.is_staff and user.is_superuser)


def perfil_usuario(usuario):
    try:
        return usuario.perfil
    except Perfil.DoesNotExist:
        return None


class UsuarioLecturaSerializer(serializers.ModelSerializer):
    rol = serializers.SerializerMethodField()
    direccion = serializers.SerializerMethodField()
    dependencia = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "first_name", "last_name", "email", "is_active",
            "is_staff", "rol", "direccion", "dependencia", "date_joined", "last_login",
        ]
        read_only_fields = fields

    def get_rol(self, obj):
        perfil = perfil_usuario(obj)
        return "root" if obj.is_superuser else perfil.rol if perfil else None

    def get_direccion(self, obj):
        perfil = perfil_usuario(obj)
        return perfil.direccion_id if perfil and not obj.is_superuser else None

    def get_dependencia(self, obj):
        perfil = perfil_usuario(obj)
        return perfil.dependencia_id if perfil and not obj.is_superuser else None


class UsuarioEscrituraSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False, max_length=1024)
    rol = serializers.ChoiceField(choices=["root", *Perfil.Rol.values], required=False)
    direccion = serializers.PrimaryKeyRelatedField(queryset=Direccion.objects.all(), required=False, allow_null=True)
    dependencia = serializers.PrimaryKeyRelatedField(queryset=Dependencia.objects.all(), required=False, allow_null=True)

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "is_active", "password", "rol", "direccion", "dependencia"]

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            no_permitidos = set(data.keys()) - set(self.fields)
            if no_permitidos:
                raise ValidationError({campo: "Este campo no se puede modificar." for campo in sorted(no_permitidos)})
        return super().to_internal_value(data)

    def validate_username(self, value):
        username = User.normalize_username(value)
        usuarios = User.objects.filter(username=username)
        if self.instance:
            usuarios = usuarios.exclude(pk=self.instance.pk)
        if usuarios.exists():
            raise ValidationError("Ya existe un usuario con este nombre.")
        return username

    def validate(self, attrs):
        instance = self.instance
        if instance is None:
            if "rol" not in attrs:
                raise ValidationError({"rol": "Selecciona un rol."})
            if "password" not in attrs:
                raise ValidationError({"password": "Es necesaria una contraseña."})

        perfil = perfil_usuario(instance) if instance else None
        rol_actual = "root" if instance and instance.is_superuser else perfil.rol if perfil else None
        rol = attrs.get("rol", rol_actual)
        cambia_ambito = any(campo in attrs for campo in ("rol", "direccion", "dependencia"))
        if cambia_ambito:
            if rol is None:
                raise ValidationError({"rol": "Asigna un rol antes de configurar el ámbito."})
            cambia_rol = rol != rol_actual
            direccion = attrs.get("direccion", None if cambia_rol else perfil.direccion if perfil else None)
            dependencia = attrs.get("dependencia", None if cambia_rol else perfil.dependencia if perfil else None)
            if rol == Perfil.Rol.SUBENLACE and (not direccion or dependencia):
                raise ValidationError("El subenlace debe tener una dirección y ninguna dependencia.")
            if rol == Perfil.Rol.ENLACE and (not dependencia or direccion):
                raise ValidationError("El enlace debe tener una dependencia y ninguna dirección.")
            if rol in ("root", Perfil.Rol.ASESOR) and (direccion or dependencia):
                raise ValidationError("Este rol no debe tener dirección ni dependencia asignada.")
            attrs.update(rol=rol, direccion=direccion, dependencia=dependencia)

        if instance and instance.pk == self.context["request"].user.pk:
            if attrs.get("is_active") is False or ("rol" in attrs and attrs["rol"] != "root"):
                raise ValidationError("No puedes desactivar ni quitar el rol root de tu propia cuenta.")
        if instance and instance.is_superuser and "rol" in attrs and attrs["rol"] != "root":
            if instance.groups.exists() or instance.user_permissions.exists():
                raise ValidationError("Retira los grupos y permisos explícitos antes de quitar el rol root.")

        if "password" in attrs:
            candidato = User(**{
                campo: attrs.get(campo, getattr(instance, campo, "") if instance else "")
                for campo in ("username", "email", "first_name", "last_name")
            })
            try:
                password_validation.validate_password(attrs["password"], candidato)
            except DjangoValidationError as error:
                raise ValidationError({"password": error.messages}) from error
        return attrs

    def create(self, validated_data):
        rol = validated_data.pop("rol")
        direccion = validated_data.pop("direccion")
        dependencia = validated_data.pop("dependencia")
        password = validated_data.pop("password")
        usuario = User.objects.create_user(
            password=password, is_staff=True, is_superuser=rol == "root", **validated_data
        )
        if rol != "root":
            Perfil.objects.create(usuario=usuario, rol=rol, direccion=direccion, dependencia=dependencia)
        return usuario

    def update(self, instance, validated_data):
        rol = validated_data.pop("rol", None)
        direccion = validated_data.pop("direccion", None)
        dependencia = validated_data.pop("dependencia", None)
        password = validated_data.pop("password", None)
        for campo, valor in validated_data.items():
            setattr(instance, campo, valor)
        if rol is not None:
            instance.is_staff = True
            instance.is_superuser = rol == "root"
        if password is not None:
            instance.set_password(password)
        instance.save()
        if rol == "root":
            Perfil.objects.filter(usuario=instance).delete()
        elif rol is not None:
            Perfil.objects.update_or_create(
                usuario=instance, defaults={"rol": rol, "direccion": direccion, "dependencia": dependencia}
            )
        return instance


def bloquear_roots(usuario):
    ids = list(
        User.objects.select_for_update().filter(
            is_active=True, is_staff=True, is_superuser=True
        ).order_by("pk").values_list("pk", flat=True)
    )
    if usuario.pk not in ids:
        raise PermissionDenied("Tu cuenta ya no tiene acceso root.")
    return ids


class UsuarioProtegido(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "El usuario tiene registros asociados y no puede eliminarse; puedes desactivarlo."
    default_code = "usuario_protegido"


class UsuariosMixin:
    authentication_classes = [SessionAuthentication]
    permission_classes = [SoloRoot]

    def get_queryset(self):
        return User.objects.select_related("perfil").order_by("pk")


class UsuariosInternos(UsuariosMixin, generics.ListCreateAPIView):
    serializer_class = UsuarioLecturaSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["username", "email", "first_name", "last_name"]

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        serializer = UsuarioEscrituraSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        usuario = serializer.save()
        LogEntry.objects.log_actions(request.user.pk, [usuario], ADDITION, change_message="Creado mediante API interna.")
        return Response(UsuarioLecturaSerializer(usuario).data, status=status.HTTP_201_CREATED)


class UsuarioInternoDetalle(UsuariosMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = UsuarioLecturaSerializer

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        usuario = get_object_or_404(User.objects.select_for_update(), pk=kwargs["pk"])
        serializer = UsuarioEscrituraSerializer(
            usuario, data=request.data, partial=kwargs.pop("partial", False), context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        cambia_password = "password" in serializer.validated_data
        usuario = serializer.save()
        LogEntry.objects.log_actions(request.user.pk, [usuario], CHANGE, change_message="Actualizado mediante API interna.")
        if cambia_password and usuario.pk == request.user.pk:
            update_session_auth_hash(request, usuario)
        usuario = self.get_queryset().get(pk=usuario.pk)
        return Response(UsuarioLecturaSerializer(usuario).data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        bloquear_roots(request.user)
        usuario = get_object_or_404(User.objects.select_for_update(), pk=kwargs["pk"])
        if usuario.pk == request.user.pk:
            raise ValidationError("No puedes eliminar tu propia cuenta root.")
        try:
            with transaction.atomic():
                LogEntry.objects.log_actions(request.user.pk, [usuario], DELETION, change_message="Eliminado mediante API interna.")
                usuario.delete()
        except (ProtectedError, RestrictedError) as error:
            raise UsuarioProtegido() from error
        return Response(status=status.HTTP_204_NO_CONTENT)
