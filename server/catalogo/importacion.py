from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction

from .models import RegistroImportado, Requisito, Tramite


def valor_columna(datos, numero):
    prefijo = f"{numero}: "
    return next((str(valor).strip() for clave, valor in datos.items() if clave.startswith(prefijo)), "")


def registro_convertido(registro):
    return Tramite.objects.filter(origen_importado=registro).exists() or registro.tramites_asociados.exists()


def convertir_registro(usuario, registro_id, direccion, tipo):
    if not usuario.is_active or not usuario.is_staff or not usuario.is_superuser:
        raise PermissionDenied("Solo root puede convertir registros importados.")
    try:
        with transaction.atomic():
            registro = RegistroImportado.objects.select_for_update().get(pk=registro_id)
            if registro_convertido(registro):
                raise ValidationError("Este registro ya fue convertido.")
            if tipo not in {"tramite", "servicio"}:
                raise ValidationError("Selecciona un tipo válido.")
            datos = registro.datos
            tramite = Tramite(
                direccion=direccion, tipo=tipo, creado_por=usuario, origen_importado=registro,
                nombre=valor_columna(datos, 6), descripcion=valor_columna(datos, 7),
                fundamento_juridico=valor_columna(datos, 8), modalidad=valor_columna(datos, 10),
                informacion_pago=valor_columna(datos, 11), tiempo_respuesta=valor_columna(datos, 12),
                vigencia=valor_columna(datos, 13),
            )
            tramite.full_clean()
            tramite.save()
            tramite.fuentes_importadas.add(registro)
            requisitos = valor_columna(datos, 9)
            if requisitos:
                requisito = Requisito.objects.create(nombre="Requisitos del registro original", descripcion=requisitos)
                tramite.requisitos.add(requisito)
            return tramite
    except IntegrityError:
        registro = RegistroImportado.objects.get(pk=registro_id)
        if registro_convertido(registro):
            raise ValidationError("Este registro ya fue convertido.")
        raise
