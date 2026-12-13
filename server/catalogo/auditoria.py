from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models.signals import m2m_changed, post_save, pre_delete, pre_save
from django.dispatch import receiver

from .models import Auditoria


_actor_actual = ContextVar("catalogo_auditoria_actor", default=None)
_tramites_eliminados = ContextVar("catalogo_auditoria_tramites_eliminados", default=frozenset())
_suspension_auditoria = ContextVar("catalogo_auditoria_suspendida", default=False)
_modelos_auditados = {
    ("catalogo", nombre)
    for nombre in (
        "categoria",
        "dependencia",
        "direccion",
        "perfil",
        "referencianormativa",
        "registroimportado",
        "requisito",
        "revision",
        "tramite",
    )
}
_modelo_usuario = get_user_model()
_modelos_auditados.add((_modelo_usuario._meta.app_label, _modelo_usuario._meta.model_name))
_campos_omitidos = {"password", "creado", "actualizado", "date_joined", "last_login", "datos"}


def es_auditado(modelo):
    return (modelo._meta.app_label, modelo._meta.model_name) in _modelos_auditados


def _serializar_valor(valor):
    if isinstance(valor, (date, datetime, time, Decimal, UUID)):
        return DjangoJSONEncoder().default(valor)
    return valor


def _instantanea(instancia):
    return {
        campo.attname: _serializar_valor(getattr(instancia, campo.attname))
        for campo in instancia._meta.concrete_fields
        if campo.name not in _campos_omitidos and campo.attname not in _campos_omitidos
    }


def registrar_cambio(instancia, accion, antes=None, despues=None, relacion=""):
    from .models import Tramite

    content_type = ContentType.objects.get_for_model(instancia, for_concrete_model=False)
    actor = _actor_actual.get()
    usuario = actor if actor and actor.is_authenticated else None
    tramite_id = instancia.pk if isinstance(instancia, Tramite) else getattr(instancia, "tramite_id", None)
    Auditoria.objects.create(
        actor_identificador=str(usuario.pk) if usuario else "",
        actor_nombre=usuario.get_username() if usuario else "",
        content_type=content_type,
        objeto_id=str(instancia.pk),
        tramite_id=tramite_id,
        accion=accion,
        relacion=relacion,
        antes=antes,
        despues=despues,
    )


def instantanea_auditable(instancia):
    return _instantanea(instancia)


@contextmanager
def suspender_auditoria():
    token = _suspension_auditoria.set(True)
    try:
        yield
    finally:
        _suspension_auditoria.reset(token)


@contextmanager
def omitir_auditoria_de_tramites(tramite_ids):
    actuales = _tramites_eliminados.get()
    token = _tramites_eliminados.set(actuales | set(tramite_ids))
    try:
        yield
    finally:
        _tramites_eliminados.reset(token)


class AuditoriaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _actor_actual.set(getattr(request, "user", None))
        try:
            return self.get_response(request)
        finally:
            _actor_actual.reset(token)


@receiver(pre_save, dispatch_uid="catalogo_auditoria_pre_save")
def capturar_estado_anterior(sender, instance, raw=False, **kwargs):
    if _suspension_auditoria.get() or raw or not es_auditado(sender) or not instance.pk:
        return
    anterior = sender._base_manager.filter(pk=instance.pk).first()
    instance._auditoria_antes = _instantanea(anterior) if anterior else None


@receiver(post_save, dispatch_uid="catalogo_auditoria_post_save")
def registrar_guardado(sender, instance, created, raw=False, **kwargs):
    if _suspension_auditoria.get() or raw or not es_auditado(sender):
        return
    antes = None if created else getattr(instance, "_auditoria_antes", None)
    guardado = sender._base_manager.filter(pk=instance.pk).first()
    despues = _instantanea(guardado) if guardado else _instantanea(instance)
    if created or antes is None:
        registrar_cambio(instance, Auditoria.Accion.CREAR, despues=despues)
    elif antes != despues:
        registrar_cambio(instance, Auditoria.Accion.ACTUALIZAR, antes=antes, despues=despues)


@receiver(pre_delete, dispatch_uid="catalogo_auditoria_pre_delete")
def registrar_eliminacion(sender, instance, **kwargs):
    from .models import Tramite

    tramite_id = instance.pk if isinstance(instance, Tramite) else getattr(instance, "tramite_id", None)
    if (
        not _suspension_auditoria.get()
        and es_auditado(sender)
        and not isinstance(instance, Tramite)
        and tramite_id not in _tramites_eliminados.get()
    ):
        registrar_cambio(instance, Auditoria.Accion.ELIMINAR, antes=_instantanea(instance))


@receiver(m2m_changed, dispatch_uid="catalogo_auditoria_m2m")
def registrar_cambio_relacion(sender, instance, action, reverse, model, pk_set, **kwargs):
    if _suspension_auditoria.get() or not es_auditado(type(instance)):
        return

    modelo_origen = sender._meta.auto_created
    campo = next(
        campo for campo in modelo_origen._meta.many_to_many if campo.remote_field.through is sender
    )
    relacion = campo.remote_field.get_accessor_name() if reverse else campo.name
    manager = getattr(instance, relacion)
    cache_key = f"_auditoria_relacion_{relacion}"
    ids_actuales = lambda: sorted(manager.values_list("pk", flat=True))

    if action == "pre_clear":
        instance.__dict__[cache_key] = ids_actuales()
        return
    if action not in {"post_add", "post_remove", "post_clear"}:
        return

    despues = ids_actuales()
    if action == "post_clear":
        antes = instance.__dict__.pop(cache_key, [])
    elif action == "post_add":
        antes = sorted(set(despues) - (pk_set or set()))
    else:
        antes = sorted(set(despues) | (pk_set or set()))
    if antes != despues:
        registrar_cambio(instance, Auditoria.Accion.RELACIONAR, antes, despues, relacion)
