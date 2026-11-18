from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Perfil, Revision, Tramite


def perfil_de(usuario):
    if not usuario.is_authenticated or not usuario.is_active or not usuario.is_staff:
        return None
    try:
        return usuario.perfil
    except Perfil.DoesNotExist:
        return None


def tramites_visibles(usuario):
    if not usuario.is_authenticated or not usuario.is_active or not usuario.is_staff:
        return Tramite.objects.none()
    if usuario.is_superuser:
        return Tramite.objects.all()
    perfil = perfil_de(usuario)
    if not perfil:
        return Tramite.objects.none()
    if perfil.rol == Perfil.Rol.SUBENLACE:
        return Tramite.objects.filter(direccion_id=perfil.direccion_id)
    if perfil.rol == Perfil.Rol.ENLACE:
        return Tramite.objects.filter(direccion__dependencia_id=perfil.dependencia_id)
    if perfil.rol == Perfil.Rol.ASESOR:
        return Tramite.objects.all()
    return Tramite.objects.none()


def puede_editar_tramites(usuario):
    if not usuario.is_authenticated or not usuario.is_active or not usuario.is_staff:
        return False
    perfil = perfil_de(usuario)
    return usuario.is_superuser or (perfil is not None and perfil.rol == Perfil.Rol.SUBENLACE)


def puede_eliminar_tramite(usuario, tramite):
    if not puede_editar_tramites(usuario):
        return False
    return usuario.is_superuser or (
        tramite.creado_por_id == usuario.pk
        and tramite.estado in (Tramite.Estado.BORRADOR, Tramite.Estado.RECHAZADO)
    )


def reiniciar_por_edicion(tramite, usuario):
    if tramite.estado != Tramite.Estado.BORRADOR:
        Revision.objects.create(
            tramite=tramite, autor=usuario, accion="editar",
            estado_anterior=tramite.estado, estado_nuevo=Tramite.Estado.BORRADOR,
        )
        tramite.estado = Tramite.Estado.BORRADOR


TRANSICIONES = {
    "enviar": (Perfil.Rol.SUBENLACE, {Tramite.Estado.BORRADOR, Tramite.Estado.RECHAZADO}, Tramite.Estado.REVISION_DEPENDENCIA),
    "validar": (Perfil.Rol.ENLACE, {Tramite.Estado.REVISION_DEPENDENCIA}, Tramite.Estado.REVISION_FINAL),
    "devolver_enlace": (Perfil.Rol.ENLACE, {Tramite.Estado.REVISION_DEPENDENCIA}, Tramite.Estado.RECHAZADO),
    "publicar": (Perfil.Rol.ASESOR, {Tramite.Estado.REVISION_FINAL}, Tramite.Estado.PUBLICADO),
    "devolver_asesor": (Perfil.Rol.ASESOR, {Tramite.Estado.REVISION_FINAL}, Tramite.Estado.RECHAZADO),
    "retirar": (Perfil.Rol.ASESOR, {Tramite.Estado.PUBLICADO}, Tramite.Estado.RECHAZADO),
}


@transaction.atomic
def transicionar(usuario, tramite_id, accion, comentario=""):
    if accion not in TRANSICIONES:
        raise ValidationError("La acción seleccionada no existe.")
    tramite = tramites_visibles(usuario).select_for_update().filter(pk=tramite_id).first()
    if not tramite:
        raise PermissionDenied("No tienes acceso a este trámite.")
    rol, estados, destino = TRANSICIONES[accion]
    perfil = perfil_de(usuario)
    if not usuario.is_superuser and (not perfil or perfil.rol != rol):
        raise PermissionDenied("Tu rol no permite esta acción.")
    if tramite.estado not in estados:
        raise ValidationError("La acción no corresponde al estado actual del trámite.")
    comentario = comentario.strip()
    if (rol == Perfil.Rol.ASESOR or accion == "devolver_enlace") and not comentario:
        raise ValidationError("Debes incluir un comentario para esta decisión.")
    if accion == "enviar" and tramite.revisiones.filter(pendiente=True).exists():
        raise ValidationError("Atiende las observaciones pendientes antes de enviar el trámite.")
    anterior = tramite.estado
    tramite.estado = destino
    tramite.save(update_fields=["estado", "actualizado"])
    Revision.objects.create(
        tramite=tramite, autor=usuario, accion=accion, estado_anterior=anterior,
        estado_nuevo=destino, comentario=comentario,
        pendiente=accion in {"devolver_enlace", "devolver_asesor", "retirar"},
    )
    return tramite


@transaction.atomic
def atender_observacion(usuario, revision_id):
    revision = Revision.objects.select_for_update().select_related("tramite").filter(pk=revision_id).first()
    if not revision or not tramites_visibles(usuario).filter(pk=revision.tramite_id).exists():
        raise PermissionDenied("No tienes acceso a esta observación.")
    perfil = perfil_de(usuario)
    if not usuario.is_superuser and (not perfil or perfil.rol != Perfil.Rol.SUBENLACE):
        raise PermissionDenied("Tu rol no permite atender esta observación.")
    if not revision.pendiente:
        raise ValidationError("Esta observación ya fue atendida.")
    revision.pendiente = False
    revision.atendido_por = usuario
    revision.atendido_en = timezone.now()
    revision.save(update_fields=["pendiente", "atendido_por", "atendido_en"])
