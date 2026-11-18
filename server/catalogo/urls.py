from django.urls import path

from .api_interna import (
    AtenderObservacionInterna, CategoriasInternas, CookieCSRF, DireccionesInternas,
    RequisitosInternos, RevisionesInternas, TramiteInterno, TramitesInternos, TransicionInterna,
)
from .api_usuarios import UsuarioInternoDetalle, UsuariosInternos
from .views import CategoriaList, DependenciaList, DireccionList, TramiteDetail, TramiteList

urlpatterns = [
    path("interno/csrf/", CookieCSRF.as_view(), name="interno-csrf"),
    path("interno/usuarios/", UsuariosInternos.as_view(), name="interno-usuarios"),
    path("interno/usuarios/<int:pk>/", UsuarioInternoDetalle.as_view(), name="interno-usuario"),
    path("interno/direcciones/", DireccionesInternas.as_view(), name="interno-direcciones"),
    path("interno/categorias/", CategoriasInternas.as_view(), name="interno-categorias"),
    path("interno/requisitos/", RequisitosInternos.as_view(), name="interno-requisitos"),
    path("interno/tramites/", TramitesInternos.as_view(), name="interno-tramites"),
    path("interno/tramites/<int:pk>/", TramiteInterno.as_view(), name="interno-tramite"),
    path("interno/tramites/<int:pk>/revisiones/", RevisionesInternas.as_view(), name="interno-revisiones"),
    path("interno/tramites/<int:pk>/transiciones/", TransicionInterna.as_view(), name="interno-transiciones"),
    path("interno/observaciones/<int:pk>/atender/", AtenderObservacionInterna.as_view(), name="interno-atender"),
    path("tramites/", TramiteList.as_view(), name="tramites"),
    path("tramites/<int:pk>/", TramiteDetail.as_view(), name="tramite"),
    path("dependencias/", DependenciaList.as_view(), name="dependencias"),
    path("direcciones/", DireccionList.as_view(), name="direcciones"),
    path("categorias/", CategoriaList.as_view(), name="categorias"),
]
