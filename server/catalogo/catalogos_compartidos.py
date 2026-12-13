from .auditoria import registrar_cambio
from .flujo import reiniciar_por_edicion
from .models import Auditoria, Tramite


def reiniciar_tramites_asociados(elemento, usuario, accion):
    campo = "categorias" if elemento._meta.model_name == "categoria" else "requisitos"
    tramites = Tramite.objects.filter(**{campo: elemento}).order_by("pk").select_for_update(of=("self",))
    for tramite in tramites:
        if accion == "Eliminación":
            antes = sorted(getattr(tramite, campo).values_list("pk", flat=True))
            despues = [pk for pk in antes if pk != elemento.pk]
            registrar_cambio(tramite, Auditoria.Accion.RELACIONAR, antes, despues, campo)
        reiniciar_por_edicion(
            tramite, usuario,
            comentario=f"{accion} de {elemento._meta.verbose_name} compartido: {elemento.nombre}.",
        )
        tramite.actualizado_por = usuario
        tramite.save(update_fields=["estado", "actualizado_por", "actualizado"])
