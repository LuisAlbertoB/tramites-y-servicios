import csv
import json
import re
from io import BytesIO

from django.http import HttpResponse, HttpResponseBadRequest
from openpyxl import Workbook

from .models import Tramite


COLUMNAS = (
    "ID", "Homoclave", "Tipo", "Estado", "Nombre", "Descripción", "Dependencia", "Dirección",
    "Categorías (JSON)", "Requisitos (JSON)", "Fundamento jurídico", "Modalidad", "Vínculo oficial",
    "Vínculo formato", "Genera pago", "Información de pago", "Tiempo de respuesta", "Vigencia",
    "Ubicación", "Creado por", "Creado", "Actualizado", "Hoja de origen", "Fila de origen",
)
CARACTERES_INVALIDOS_EXCEL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def filas_tramites():
    tramites = Tramite.objects.select_related(
        "direccion__dependencia", "creado_por", "origen_importado"
    ).prefetch_related("categorias", "requisitos").order_by("id")
    for tramite in tramites.iterator(chunk_size=500):
        origen = tramite.origen_importado
        yield (
            tramite.pk, tramite.homoclave or "", tramite.get_tipo_display(), tramite.get_estado_display(),
            tramite.nombre, tramite.descripcion, tramite.direccion.dependencia.nombre, tramite.direccion.nombre,
            json.dumps([c.nombre for c in tramite.categorias.all()], ensure_ascii=False),
            json.dumps([{"nombre": r.nombre, "descripcion": r.descripcion} for r in tramite.requisitos.all()], ensure_ascii=False),
            tramite.fundamento_juridico, tramite.modalidad, tramite.vinculo_oficial, tramite.vinculo_formato,
            "No especificado" if tramite.genera_pago is None else ("Sí" if tramite.genera_pago else "No"),
            tramite.informacion_pago, tramite.tiempo_respuesta, tramite.vigencia, tramite.ubicacion,
            tramite.creado_por.get_username() if tramite.creado_por else "",
            tramite.creado.isoformat(), tramite.actualizado.isoformat(),
            origen.hoja if origen else "", origen.fila if origen else "",
        )


def celda_csv(valor):
    if not isinstance(valor, str):
        return valor
    if valor.startswith(("\t", "\r", "\n")) or re.sub(r"^[\s\ufeff]+", "", valor).startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


def exportar_csv():
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="tramites-y-servicios.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(COLUMNAS)
    for fila in filas_tramites():
        writer.writerow([celda_csv(valor) for valor in fila])
    return response


def exportar_xlsx():
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Trámites y servicios"
    hoja.append(COLUMNAS)
    for fila in filas_tramites():
        for columna, valor in zip(COLUMNAS, fila):
            if isinstance(valor, str):
                if len(valor) > 32767 or CARACTERES_INVALIDOS_EXCEL.search(valor):
                    libro.close()
                    return HttpResponseBadRequest(
                        f"No se puede exportar a Excel: el trámite {fila[0]} tiene contenido incompatible en «{columna}». "
                        "Corrige el dato o utiliza CSV."
                    )
        hoja.append(fila)
        for celda, valor in zip(hoja[hoja.max_row], fila):
            if isinstance(valor, str):
                celda.data_type = "s"
    archivo = BytesIO()
    libro.save(archivo)
    response = HttpResponse(
        archivo.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="tramites-y-servicios.xlsx"'
    return response
