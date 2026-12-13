from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.decorators import method_decorator
from django.utils.html import format_html
from django.views.decorators.http import require_GET

from .exportacion import exportar_csv, exportar_ods, exportar_xlsx
from .flujo import (
    TRANSICIONES, atender_observacion, perfil_de, puede_atender_observaciones, puede_editar_tramites,
    puede_eliminar_tramite, reiniciar_por_edicion, tramites_visibles, transicionar,
)
from .importacion import convertir_registro
from .models import Auditoria, Categoria, Dependencia, Direccion, Perfil, RegistroImportado, Requisito, Revision, Tramite


class SoloRoot:
    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self.has_module_permission(request)


admin.site.unregister(User)
admin.site.unregister(Group)
admin.site.register(User, type("RootUserAdmin", (SoloRoot, UserAdmin), {}))
admin.site.register(Group, type("RootGroupAdmin", (SoloRoot, GroupAdmin), {}))


@admin.register(Perfil)
class PerfilAdmin(SoloRoot, admin.ModelAdmin):
    list_display = ("usuario", "rol", "direccion", "dependencia")


@admin.register(RegistroImportado)
class RegistroImportadoAdmin(SoloRoot, admin.ModelAdmin):
    list_display = ("hoja", "fila", "importado")
    list_filter = ("hoja",)
    readonly_fields = ("archivo_hash", "hoja", "fila", "datos", "importado", "conversion")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="Conversión a borrador")
    def conversion(self, obj):
        tramite = Tramite.objects.filter(Q(origen_importado=obj) | Q(fuentes_importadas=obj)).first()
        if tramite:
            url = reverse("admin:catalogo_tramite_change", args=[tramite.pk])
            return format_html('<a href="{}">Ver trámite vinculado</a>', url)
        url = reverse("admin:catalogo_registroimportado_convertir", args=[obj.pk])
        return format_html('<a href="{}">Convertir a borrador</a>', url)

    def get_urls(self):
        return [
            path("<int:object_id>/convertir/", self.admin_site.admin_view(self.convertir_view), name="catalogo_registroimportado_convertir"),
        ] + super().get_urls()

    def convertir_view(self, request, object_id):
        if not self.has_view_permission(request):
            raise PermissionDenied
        registro = get_object_or_404(RegistroImportado, pk=object_id)
        form = ConversionForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                tramite = convertir_registro(
                    request.user, registro.pk, form.cleaned_data["direccion"], form.cleaned_data["tipo"]
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Registro convertido a borrador; revisa sus datos antes de enviarlo.")
                return redirect("admin:catalogo_tramite_change", tramite.pk)
        return render(request, "admin/catalogo/convertir.html", {
            **self.admin_site.each_context(request), "title": f"Convertir {registro}",
            "registro": registro, "form": form,
        })


class DireccionChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.dependencia.nombre} / {obj.nombre}"


class ConversionForm(forms.Form):
    direccion = DireccionChoiceField(
        queryset=Direccion.objects.select_related("dependencia").order_by("dependencia__nombre", "nombre"),
        label="Dirección responsable",
    )
    tipo = forms.ChoiceField(choices=[("", "---------"), ("tramite", "Trámite"), ("servicio", "Servicio")], label="Tipo")


class RevisionForm(forms.Form):
    accion = forms.ChoiceField(label="Acción")
    comentario = forms.CharField(label="Comentario", required=False, widget=forms.Textarea(attrs={"rows": 4}))

    def __init__(self, *args, opciones, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["accion"].choices = opciones


@admin.register(Tramite)
class TramiteAdmin(admin.ModelAdmin):
    change_list_template = "admin/catalogo/tramite/change_list.html"
    list_display = ("nombre", "homoclave", "direccion", "estado", "observaciones_pendientes")
    search_fields = ("nombre", "homoclave")
    readonly_fields = (
        "estado", "homoclave", "creado_por", "actualizado_por", "origen_importado",
        "fuentes_importadas", "revision",
    )
    filter_horizontal = ("categorias", "requisitos")

    def get_queryset(self, request):
        return tramites_visibles(request.user).select_related("direccion__dependencia")

    def has_module_permission(self, request):
        return request.user.is_superuser or perfil_de(request.user) is not None

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request) and (
            obj is None or tramites_visibles(request.user).filter(pk=obj.pk).exists()
        )

    def has_add_permission(self, request):
        return puede_editar_tramites(request.user)

    def has_change_permission(self, request, obj=None):
        if not self.has_add_permission(request):
            return False
        return obj is None or self.has_view_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return puede_editar_tramites(request.user) and (
            obj is None or (self.has_view_permission(request, obj) and puede_eliminar_tramite(request.user, obj))
        )

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def get_list_filter(self, request):
        return ("estado", "direccion__dependencia") if request.user.is_superuser else ("estado",)

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj:
            fields.append("direccion")
        return fields

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "direccion" and not request.user.is_superuser:
            perfil = perfil_de(request.user)
            kwargs["queryset"] = Direccion.objects.filter(pk=perfil.direccion_id) if perfil else Direccion.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        if request.method == "POST" and object_id:
            with transaction.atomic():
                get_object_or_404(self.get_queryset(request).select_for_update(), pk=object_id)
                return super().changeform_view(request, object_id, form_url, extra_context)
        return super().changeform_view(request, object_id, form_url, extra_context)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.creado_por = request.user
        elif form.changed_data:
            reiniciar_por_edicion(obj, request.user)
            obj.actualizado_por = request.user
        super().save_model(request, obj, form, change)

    @admin.display(description="Observaciones pendientes")
    def observaciones_pendientes(self, obj):
        return obj.revisiones.filter(pendiente=True).count()

    @admin.display(description="Revisión y comentarios")
    def revision(self, obj):
        if not obj or not obj.pk:
            return "Disponible después de guardar."
        url = reverse("admin:catalogo_tramite_revision", args=[obj.pk])
        return format_html('<a href="{}">Ver historial y gestionar revisión</a>', url)

    def get_urls(self):
        return [
            path("exportar/<str:formato>/", self.admin_site.admin_view(self.exportar_view), name="catalogo_tramite_exportar"),
            path("<int:object_id>/revision/", self.admin_site.admin_view(self.revision_view), name="catalogo_tramite_revision"),
        ] + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        perfil = perfil_de(request.user)
        puede_exportar = request.user.is_superuser or (perfil is not None and perfil.rol == Perfil.Rol.ASESOR)
        return super().changelist_view(request, {**(extra_context or {}), "puede_exportar": puede_exportar})

    @method_decorator(require_GET)
    def exportar_view(self, request, formato):
        perfil = perfil_de(request.user)
        if not request.user.is_superuser and (not perfil or perfil.rol != Perfil.Rol.ASESOR):
            raise PermissionDenied
        if formato == "csv":
            return exportar_csv()
        if formato == "xlsx":
            return exportar_xlsx()
        if formato == "ods":
            return exportar_ods()
        from django.http import Http404
        raise Http404("Formato de exportación desconocido.")

    def revision_view(self, request, object_id):
        tramite = get_object_or_404(self.get_queryset(request), pk=object_id)
        perfil = perfil_de(request.user)
        rol = perfil.rol if perfil else None
        labels = {
            "enviar": "Enviar a revisión de dependencia",
            "validar": "Enviar a revisión final",
            "devolver_enlace": "Devolver a corrección",
            "publicar": "Publicar",
            "devolver_asesor": "Devolver a corrección",
            "retirar": "Retirar de publicación",
        }
        opciones = [
            (accion, labels[accion]) for accion, (rol_requerido, estados, _) in TRANSICIONES.items()
            if tramite.estado in estados and (request.user.is_superuser or rol == rol_requerido)
        ]
        puede_atender = puede_atender_observaciones(request.user)
        form = RevisionForm(request.POST or None, opciones=opciones)
        if request.method == "POST":
            try:
                if "atender" in request.POST:
                    revision = get_object_or_404(Revision, pk=request.POST["atender"], tramite=tramite)
                    atender_observacion(request.user, revision.pk)
                    messages.success(request, "Observación marcada como atendida.")
                    return redirect("admin:catalogo_tramite_revision", object_id)
                if form.is_valid():
                    transicionar(request.user, tramite.pk, form.cleaned_data["accion"], form.cleaned_data["comentario"])
                    messages.success(request, "La revisión se registró correctamente.")
                    return redirect("admin:catalogo_tramite_revision", object_id)
            except ValidationError as error:
                form.add_error(None, error)
            except PermissionDenied:
                raise
        return render(request, "admin/catalogo/revision.html", {
            **self.admin_site.each_context(request),
            "title": f"Revisión: {tramite.nombre}",
            "tramite": tramite,
            "revisiones": tramite.revisiones.select_related("autor", "atendido_por"),
            "form": form,
            "opciones": opciones,
            "puede_atender": puede_atender,
            "opts": self.model._meta,
        })


class CatalogoCompartidoAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser or perfil_de(request.user) is not None

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        perfil = perfil_de(request.user)
        return request.user.is_superuser or (perfil is not None and perfil.rol == Perfil.Rol.SUBENLACE)

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and (obj is None or not obj.tramites.exists())

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and (obj is None or not obj.tramites.exists())

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        if request.method == "POST" and object_id:
            with transaction.atomic():
                get_object_or_404(self.model.objects.select_for_update(), pk=object_id)
                return super().changeform_view(request, object_id, form_url, extra_context)
        return super().changeform_view(request, object_id, form_url, extra_context)

    def delete_view(self, request, object_id, extra_context=None):
        if request.method == "POST":
            with transaction.atomic():
                get_object_or_404(self.model.objects.select_for_update(), pk=object_id)
                return super().delete_view(request, object_id, extra_context)
        return super().delete_view(request, object_id, extra_context)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions


admin.site.register(Categoria, CatalogoCompartidoAdmin)
admin.site.register(Requisito, CatalogoCompartidoAdmin)
admin.site.register(Dependencia, type("DependenciaAdmin", (SoloRoot, admin.ModelAdmin), {}))
admin.site.register(Direccion, type("DireccionAdmin", (SoloRoot, admin.ModelAdmin), {}))


@admin.register(Auditoria)
class AuditoriaAdmin(SoloRoot, admin.ModelAdmin):
    list_display = ("creada", "actor_nombre", "accion", "content_type", "objeto_id", "relacion", "tramite")
    list_filter = ("accion", "content_type", "creada")
    search_fields = ("actor_nombre", "objeto_id", "relacion")
    readonly_fields = ("creada", "actor_identificador", "actor_nombre", "content_type", "objeto_id", "tramite",
                      "accion", "relacion", "antes", "despues")
    date_hierarchy = "creada"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
