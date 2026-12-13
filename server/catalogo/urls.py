from django.urls import path

from .api_interna import (
    AclaracionInterna, AtenderObservacionInterna, CategoriasInternas, CookieCSRF, DireccionesInternas, OrganizacionPropia,
    RequisitosInternos, RevisionesInternas, SesionInterna, TramiteInterno, TramitesInternos, TransicionInterna,
)
from .api_usuarios import UsuarioInternoDetalle, UsuariosInternos
from .api_catalogos import CategoriaRoot, CategoriasRoot, RequisitoRoot, RequisitosRoot
from .api_matriz import MatrizTramite
from .api_organizaciones import DependenciaRoot, DependenciasRoot, DireccionRoot, DireccionesRoot
from .health import HealthCheck
from .views import CategoriaList, DependenciaList, DireccionList, TramiteDetail, TramiteFichaPDF, TramiteList

urlpatterns = [
    path("health/", HealthCheck.as_view(), name="health"),
    path("interno/csrf/", CookieCSRF.as_view(), name="interno-csrf"),
    path("interno/sesion/", SesionInterna.as_view(), name="interno-sesion"),
    path("interno/usuarios/", UsuariosInternos.as_view(), name="interno-usuarios"),
    path("interno/usuarios/<int:pk>/", UsuarioInternoDetalle.as_view(), name="interno-usuario"),
    path("interno/organizaciones/dependencias/", DependenciasRoot.as_view(), name="interno-admin-dependencias"),
    path("interno/organizaciones/dependencias/<int:pk>/", DependenciaRoot.as_view(), name="interno-admin-dependencia"),
    path("interno/organizaciones/direcciones/", DireccionesRoot.as_view(), name="interno-admin-direcciones"),
    path("interno/organizaciones/direcciones/<int:pk>/", DireccionRoot.as_view(), name="interno-admin-direccion"),
    path("interno/catalogos/categorias/", CategoriasRoot.as_view(), name="interno-admin-categorias"),
    path("interno/catalogos/categorias/<int:pk>/", CategoriaRoot.as_view(), name="interno-admin-categoria"),
    path("interno/catalogos/requisitos/", RequisitosRoot.as_view(), name="interno-admin-requisitos"),
    path("interno/catalogos/requisitos/<int:pk>/", RequisitoRoot.as_view(), name="interno-admin-requisito"),
    path("interno/direcciones/", DireccionesInternas.as_view(), name="interno-direcciones"),
    path("interno/mi-organizacion/", OrganizacionPropia.as_view(), name="interno-mi-organizacion"),
    path("interno/categorias/", CategoriasInternas.as_view(), name="interno-categorias"),
    path("interno/requisitos/", RequisitosInternos.as_view(), name="interno-requisitos"),
    path("interno/tramites/", TramitesInternos.as_view(), name="interno-tramites"),
    path("interno/tramites/<int:pk>/", TramiteInterno.as_view(), name="interno-tramite"),
    path("interno/matriz/<int:pk>/", MatrizTramite.as_view(), name="interno-matriz-tramite"),
    path("interno/tramites/<int:pk>/revisiones/", RevisionesInternas.as_view(), name="interno-revisiones"),
    path("interno/tramites/<int:pk>/transiciones/", TransicionInterna.as_view(), name="interno-transiciones"),
    path("interno/observaciones/<int:pk>/atender/", AtenderObservacionInterna.as_view(), name="interno-atender"),
    path("interno/observaciones/<int:pk>/aclaraciones/", AclaracionInterna.as_view(), name="interno-aclaracion"),
    path("tramites/", TramiteList.as_view(), name="tramites"),
    path("tramites/<int:pk>/", TramiteDetail.as_view(), name="tramite"),
    path("tramites/<int:pk>/ficha-pdf/", TramiteFichaPDF.as_view(), name="tramite-ficha-pdf"),
    path("dependencias/", DependenciaList.as_view(), name="dependencias"),
    path("direcciones/", DireccionList.as_view(), name="direcciones"),
    path("categorias/", CategoriaList.as_view(), name="categorias"),
]
