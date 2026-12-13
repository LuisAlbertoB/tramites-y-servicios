from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q


class Dependencia(models.Model):
    nombre = models.CharField(max_length=255, unique=True)
    siglas = models.CharField(max_length=40)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class ConCoordenadas(models.Model):
    latitud = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitud = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(latitud__isnull=True, longitud__isnull=True)
                    | Q(latitud__isnull=False, longitud__isnull=False,
                        latitud__gte=-90, latitud__lte=90, longitud__gte=-180, longitud__lte=180)
                ),
                name="%(app_label)s_%(class)s_coordenadas_validas",
            ),
        ]

    def clean(self):
        super().clean()
        if (self.latitud is None) != (self.longitud is None):
            raise ValidationError("Indica latitud y longitud juntas, o deja ambas vacías.")


class Direccion(ConCoordenadas):
    dependencia = models.ForeignKey(Dependencia, on_delete=models.PROTECT, related_name="direcciones")
    nombre = models.CharField(max_length=255)
    siglas = models.CharField(max_length=40)
    ubicacion = models.TextField(blank=True)
    contacto = models.TextField(blank=True)
    horarios = models.TextField(blank=True)
    telefono = models.CharField(max_length=50, blank=True)
    correo = models.EmailField(blank=True)
    mapa_vinculo = models.URLField(max_length=1000, blank=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [
            *ConCoordenadas.Meta.constraints,
            models.UniqueConstraint(fields=["dependencia", "nombre"], name="direccion_nombre_dependencia_unico"),
        ]
        verbose_name = "dirección"
        verbose_name_plural = "direcciones"

    def __str__(self):
        return self.nombre


class Perfil(models.Model):
    class Rol(models.TextChoices):
        SUBENLACE = "subenlace", "Subenlace de dirección"
        ENLACE = "enlace", "Enlace de dependencia"
        ASESOR = "asesor", "Asesor"

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    rol = models.CharField(max_length=20, choices=Rol.choices)
    direccion = models.ForeignKey(Direccion, null=True, blank=True, on_delete=models.PROTECT)
    dependencia = models.ForeignKey(Dependencia, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(rol="subenlace", direccion__isnull=False, dependencia__isnull=True)
                    | Q(rol="enlace", direccion__isnull=True, dependencia__isnull=False)
                    | Q(rol="asesor", direccion__isnull=True, dependencia__isnull=True)
                ),
                name="perfil_ambito_segun_rol",
            ),
        ]
        verbose_name = "perfil de acceso"
        verbose_name_plural = "perfiles de acceso"

    def clean(self):
        super().clean()
        if self.rol == self.Rol.SUBENLACE and (not self.direccion_id or self.dependencia_id):
            raise ValidationError("El subenlace debe tener una dirección y ninguna dependencia.")
        if self.rol == self.Rol.ENLACE and (not self.dependencia_id or self.direccion_id):
            raise ValidationError("El enlace debe tener una dependencia y ninguna dirección.")
        if self.rol == self.Rol.ASESOR and (self.direccion_id or self.dependencia_id):
            raise ValidationError("El asesor no debe tener dirección ni dependencia asignada.")

    def __str__(self):
        return f"{self.usuario} — {self.get_rol_display()}"


class Categoria(models.Model):
    nombre = models.CharField(max_length=255, unique=True)
    descripcion = models.TextField(blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.nombre


class Requisito(models.Model):
    nombre = models.CharField(max_length=255)
    descripcion = models.TextField(blank=True)

    def __str__(self):
        return self.nombre


class TramiteQuerySet(models.QuerySet):
    def delete(self):
        from .auditoria import omitir_auditoria_de_tramites

        with omitir_auditoria_de_tramites(self.values_list("pk", flat=True)):
            return super().delete()


class Tramite(ConCoordenadas):
    objects = models.Manager.from_queryset(TramiteQuerySet)()

    class Estado(models.TextChoices):
        BORRADOR = "borrador", "Borrador"
        REVISION_DEPENDENCIA = "revision_dependencia", "Revisión de dependencia"
        REVISION_FINAL = "revision_final", "Revisión final"
        RECHAZADO = "rechazado", "Devuelto a corrección"
        PUBLICADO = "publicado", "Publicado"

    direccion = models.ForeignKey(Direccion, on_delete=models.PROTECT, related_name="tramites")
    categorias = models.ManyToManyField(Categoria, blank=True, related_name="tramites")
    requisitos = models.ManyToManyField(Requisito, blank=True, related_name="tramites")
    nombre = models.CharField(max_length=500)
    descripcion = models.TextField(blank=True)
    homoclave = models.CharField(max_length=150, unique=True, null=True, blank=True)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="tramites_creados"
    )
    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="tramites_actualizados"
    )
    origen_importado = models.OneToOneField(
        "RegistroImportado", null=True, blank=True, on_delete=models.PROTECT, related_name="tramite"
    )
    fuentes_importadas = models.ManyToManyField(
        "RegistroImportado", blank=True, related_name="tramites_asociados",
    )
    tipo = models.CharField(max_length=20, choices=[("tramite", "Trámite"), ("servicio", "Servicio")])
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.BORRADOR)
    fundamento_juridico = models.TextField(blank=True)
    modalidad = models.CharField(max_length=255, blank=True)
    vinculo_oficial = models.URLField(max_length=1000, blank=True)
    vinculo_formato = models.URLField(max_length=1000, blank=True)
    genera_pago = models.BooleanField(null=True, blank=True)
    informacion_pago = models.TextField(blank=True)
    importe_pago = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    moneda_pago = models.CharField(
        max_length=3, null=True, blank=True,
        validators=[RegexValidator(r"^[A-Z]{3}$", "Usa un código de moneda de tres letras mayúsculas.")],
    )
    fundamento_pago = models.TextField(blank=True)
    tiempo_respuesta = models.CharField(max_length=255, blank=True)
    vigencia = models.CharField(max_length=255, blank=True)
    ubicacion = models.TextField(blank=True)
    criterios = models.TextField(blank=True)
    restricciones = models.TextField(blank=True)
    pasos = models.TextField(blank=True)
    servicios_relacionados = models.JSONField(default=list, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            *ConCoordenadas.Meta.constraints,
            models.CheckConstraint(
                condition=(
                    Q(importe_pago__isnull=True, moneda_pago__isnull=True)
                    | (
                        Q(importe_pago__isnull=False, importe_pago__gte=0, moneda_pago__isnull=False)
                        & ~Q(moneda_pago="")
                        & (Q(genera_pago=True) | Q(genera_pago__isnull=True))
                    )
                ),
                name="tramite_pago_estructurado_valido",
            ),
        ]
        ordering = ["nombre", "id"]
        verbose_name = "trámite o servicio"
        verbose_name_plural = "trámites y servicios"

    def __str__(self):
        return self.nombre

    def clean(self):
        super().clean()
        if (self.importe_pago is None) != (self.moneda_pago in (None, "")):
            raise ValidationError("Indica importe y moneda juntos, o deja ambos vacíos.")
        if self.importe_pago is not None and self.genera_pago is False:
            raise ValidationError("Un trámite sin pago no puede tener un importe registrado.")
        if not isinstance(self.servicios_relacionados, list):
            raise ValidationError("Los servicios relacionados deben ser una lista.")

    def save(self, *args, **kwargs):
        if self._state.adding and not self.homoclave:
            with transaction.atomic():
                from .auditoria import instantanea_auditable, registrar_cambio, suspender_auditoria

                with suspender_auditoria():
                    super().save(*args, **kwargs)
                    self.homoclave = f"{self.direccion.dependencia.siglas}{self.direccion.siglas}{self.pk}"
                    type(self).objects.filter(pk=self.pk).update(homoclave=self.homoclave)
                despues = instantanea_auditable(self)
                registrar_cambio(self, Auditoria.Accion.CREAR, despues=despues)
        else:
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from .auditoria import omitir_auditoria_de_tramites

        with omitir_auditoria_de_tramites({self.pk}):
            return super().delete(*args, **kwargs)


class ReferenciaNormativa(models.Model):
    tramite = models.ForeignKey(Tramite, on_delete=models.CASCADE, related_name="referencias_normativas")
    nombre = models.CharField(max_length=255)
    vinculo = models.URLField(max_length=1000)

    class Meta:
        ordering = ["id"]
        verbose_name = "referencia normativa"
        verbose_name_plural = "referencias normativas"

    def __str__(self):
        return self.nombre


class Revision(models.Model):
    class Accion(models.TextChoices):
        ENVIAR = "enviar", "Enviar a dependencia"
        VALIDAR = "validar", "Enviar a revisión final"
        DEVOLVER_ENLACE = "devolver_enlace", "Devolver por enlace"
        PUBLICAR = "publicar", "Publicar"
        DEVOLVER_ASESOR = "devolver_asesor", "Devolver por asesor"
        RETIRAR = "retirar", "Retirar de publicación"
        EDITAR = "editar", "Editar"
        COMENTAR = "comentar", "Comentar"
        ACLARAR = "aclarar", "Aclarar comentario"

    tramite = models.ForeignKey(Tramite, on_delete=models.CASCADE, related_name="revisiones")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="revisiones")
    accion = models.CharField(max_length=30, choices=Accion.choices)
    estado_anterior = models.CharField(max_length=30)
    estado_nuevo = models.CharField(max_length=30)
    comentario = models.TextField(blank=True)
    aclaracion_de = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="aclaraciones")
    pendiente = models.BooleanField(default=False)
    atendido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="observaciones_atendidas"
    )
    atendido_en = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado", "-id"]
        verbose_name = "revisión"
        verbose_name_plural = "revisiones"

    def __str__(self):
        return f"{self.tramite}: {self.accion}"


class RegistroImportado(models.Model):
    archivo_hash = models.CharField(max_length=64)
    hoja = models.CharField(max_length=255)
    fila = models.PositiveIntegerField()
    datos = models.JSONField()
    importado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["hoja", "fila"]
        constraints = [
            models.UniqueConstraint(fields=["archivo_hash", "hoja", "fila"], name="origen_importado_unico"),
        ]
        verbose_name = "registro importado para revisión"
        verbose_name_plural = "registros importados para revisión"

    def __str__(self):
        return f"{self.hoja}, fila {self.fila}"


class AuditoriaQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("Los registros de auditoría son inmutables.")

    def delete(self):
        raise TypeError("Los registros de auditoría son inmutables.")


class Auditoria(models.Model):
    class Accion(models.TextChoices):
        CREAR = "crear", "Crear"
        ACTUALIZAR = "actualizar", "Actualizar"
        ELIMINAR = "eliminar", "Eliminar"
        RELACIONAR = "relacionar", "Relacionar"

    creada = models.DateTimeField(auto_now_add=True)
    actor_identificador = models.CharField(max_length=100, blank=True)
    actor_nombre = models.CharField(max_length=150, blank=True)
    content_type = models.ForeignKey("contenttypes.ContentType", on_delete=models.PROTECT)
    objeto_id = models.CharField(max_length=100)
    tramite = models.ForeignKey(Tramite, null=True, blank=True, on_delete=models.CASCADE, related_name="auditorias")
    accion = models.CharField(max_length=20, choices=Accion.choices)
    relacion = models.CharField(max_length=100, blank=True)
    antes = models.JSONField(null=True, blank=True)
    despues = models.JSONField(null=True, blank=True)

    objects = AuditoriaQuerySet.as_manager()

    class Meta:
        ordering = ["-creada", "-id"]
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registros de auditoría"

    def save(self, *args, **kwargs):
        if self.pk:
            raise TypeError("Los registros de auditoría son inmutables.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Los registros de auditoría son inmutables.")

    def __str__(self):
        return f"{self.get_accion_display()} — {self.content_type} #{self.objeto_id}"
