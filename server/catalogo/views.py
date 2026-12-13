from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .ficha_pdf import ficha_pdf
from .models import Categoria, Dependencia, Direccion, Tramite
from .serializers import CategoriaSerializer, DependenciaSerializer, DireccionSerializer, TramiteSerializer


class TramitePagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 500


class TramiteList(generics.ListAPIView):
    serializer_class = TramiteSerializer
    permission_classes = [AllowAny]
    pagination_class = TramitePagination

    def get_queryset(self):
        queryset = Tramite.objects.filter(estado=Tramite.Estado.PUBLICADO).select_related(
            "direccion__dependencia"
        ).prefetch_related("categorias", "requisitos", "referencias_normativas")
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
    ).prefetch_related("categorias", "requisitos", "referencias_normativas")


class TramiteFichaPDF(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        tramite = get_object_or_404(TramiteDetail.queryset, pk=pk)
        return ficha_pdf(tramite)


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
