from django.db.models import Q
from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Categoria, Dependencia, Direccion, Tramite
from .serializers import CategoriaSerializer, DependenciaSerializer, DireccionSerializer, TramiteSerializer


class TramiteList(generics.ListAPIView):
    serializer_class = TramiteSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Tramite.objects.filter(estado=Tramite.Estado.PUBLICADO).select_related(
            "direccion__dependencia"
        ).prefetch_related("categorias", "requisitos")
        query = self.request.query_params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(nombre__icontains=query) | Q(descripcion__icontains=query) |
                Q(homoclave__icontains=query) | Q(direccion__nombre__icontains=query) |
                Q(direccion__dependencia__nombre__icontains=query) | Q(categorias__nombre__icontains=query)
            ).distinct()
        for field in ("direccion", "categoria", "dependencia"):
            value = self.request.query_params.get(field)
            if value:
                if not value.isdecimal():
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError({field: "Debe ser un identificador numérico."})
                lookup = {
                    "direccion": "direccion_id",
                    "categoria": "categorias__id",
                    "dependencia": "direccion__dependencia_id",
                }[field]
                queryset = queryset.filter(**{lookup: int(value)})
        return queryset


class TramiteDetail(generics.RetrieveAPIView):
    serializer_class = TramiteSerializer
    permission_classes = [AllowAny]
    queryset = Tramite.objects.filter(estado=Tramite.Estado.PUBLICADO).select_related(
        "direccion__dependencia"
    ).prefetch_related("categorias", "requisitos")


class FiltroList(generics.ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = None


class DependenciaList(FiltroList):
    serializer_class = DependenciaSerializer
    queryset = Dependencia.objects.filter(direcciones__tramites__estado=Tramite.Estado.PUBLICADO).distinct()


class DireccionList(FiltroList):
    serializer_class = DireccionSerializer
    queryset = Direccion.objects.filter(tramites__estado=Tramite.Estado.PUBLICADO).select_related("dependencia").distinct()


class CategoriaList(FiltroList):
    serializer_class = CategoriaSerializer
    queryset = Categoria.objects.filter(tramites__estado=Tramite.Estado.PUBLICADO).distinct()
