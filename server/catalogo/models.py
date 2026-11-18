from django.conf import settings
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


class Direccion(models.Model):
    dependencia = models.ForeignKey(Dependencia, on_delete=models.PROTECT, related_name="direcciones")
    nombre = models.CharField(max_length=255)
    siglas = models.CharField(max_length=40)
    ubicacion = models.TextField(blank=True)
    contacto = models.TextField(blank=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [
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


class Tramite(models.Model):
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
    origen_importado = models.OneToOneField(
        "RegistroImportado", null=True, blank=True, on_delete=models.PROTECT, related_name="tramite"
    )
    tipo = models.CharField(max_length=20, choices=[("tramite", "Trámite"), ("servicio", "Servicio")])
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.BORRADOR)
    fundamento_juridico = models.TextField(blank=True)
    modalidad = models.CharField(max_length=255, blank=True)
    vinculo_oficial = models.URLField(max_length=1000, blank=True)
    vinculo_formato = models.URLField(max_length=1000, blank=True)
    genera_pago = models.BooleanField(null=True, blank=True)
    informacion_pago = models.TextField(blank=True)
    tiempo_respuesta = models.CharField(max_length=255, blank=True)
    vigencia = models.CharField(max_length=255, blank=True)
    ubicacion = models.TextField(blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nombre", "id"]
        verbose_name = "trámite o servicio"
        verbose_name_plural = "trámites y servicios"

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        if self._state.adding and not self.homoclave:
            with transaction.atomic():
                super().save(*args, **kwargs)
                self.homoclave = f"{self.direccion.dependencia.siglas}{self.direccion.siglas}{self.pk}"
                type(self).objects.filter(pk=self.pk).update(homoclave=self.homoclave)
        else:
            super().save(*args, **kwargs)


class Revision(models.Model):
    tramite = models.ForeignKey(Tramite, on_delete=models.CASCADE, related_name="revisiones")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="revisiones")
    accion = models.CharField(max_length=30)
    estado_anterior = models.CharField(max_length=30)
    estado_nuevo = models.CharField(max_length=30)
    comentario = models.TextField(blank=True)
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
