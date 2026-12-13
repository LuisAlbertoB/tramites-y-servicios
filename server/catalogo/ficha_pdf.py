import os
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse, HttpResponseBadRequest
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


FONT_DIR = "/usr/share/fonts/truetype/dejavu"
pdfmetrics.registerFont(TTFont("FichaDejaVu", f"{FONT_DIR}/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("FichaDejaVuBold", f"{FONT_DIR}/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("FichaDejaVu", normal="FichaDejaVu", bold="FichaDejaVuBold")
NORMAL = ParagraphStyle("Ficha", fontName="FichaDejaVu", fontSize=9, leading=14, spaceAfter=6, splitLongWords=True)
TITULO = ParagraphStyle("TituloFicha", parent=NORMAL, fontName="FichaDejaVuBold", fontSize=16, leading=21, spaceAfter=12)
SUBTITULO = ParagraphStyle("SubtituloFicha", parent=NORMAL, fontName="FichaDejaVuBold", fontSize=11, leading=16, textColor=colors.HexColor("#691c32"))


def ficha_pdf(tramite):
    campos = [
        ("Descripción", tramite.descripcion),
        ("Tipo", tramite.get_tipo_display()),
        ("Dependencia", tramite.direccion.dependencia.nombre),
        ("Dirección responsable", tramite.direccion.nombre),
        ("Fundamento jurídico", tramite.fundamento_juridico),
        ("Modalidad", tramite.modalidad),
        ("Tiempo de respuesta", tramite.tiempo_respuesta),
        ("Vigencia", tramite.vigencia),
        ("Costo", tramite.informacion_pago or ("Sin pago de derechos" if tramite.genera_pago is False else "")),
        ("Importe registrado", f"{tramite.importe_pago} {tramite.moneda_pago}" if tramite.importe_pago is not None and tramite.moneda_pago else ""),
        ("Fundamento del pago", tramite.fundamento_pago),
        ("Ubicación", tramite.ubicacion or tramite.direccion.ubicacion),
        ("Criterios", tramite.criterios),
        ("Restricciones", tramite.restricciones),
        ("Pasos", tramite.pasos),
        ("Coordenadas del trámite", f"{tramite.latitud}, {tramite.longitud}" if tramite.latitud is not None and tramite.longitud is not None else ""),
        ("Coordenadas de la dirección responsable", f"{tramite.direccion.latitud}, {tramite.direccion.longitud}" if tramite.direccion.latitud is not None and tramite.direccion.longitud is not None else ""),
        ("Contacto", tramite.direccion.contacto),
        ("Horarios", tramite.direccion.horarios),
        ("Teléfono", tramite.direccion.telefono),
        ("Correo", tramite.direccion.correo),
        ("Mapa", tramite.direccion.mapa_vinculo),
        ("Vínculo oficial", tramite.vinculo_oficial),
        ("Vínculo del formato", tramite.vinculo_formato),
    ]
    for categoria in tramite.categorias.all():
        campos.append(("Categoría", categoria.nombre))
    for servicio in tramite.servicios_relacionados:
        nombre = servicio.get("nombre", "")
        vinculo = servicio.get("vinculo", "")
        campos.append(("Servicio relacionado", f"{nombre}: {vinculo}" if vinculo else nombre))
    for requisito in tramite.requisitos.all():
        campos.append(("Requisito", f"{requisito.nombre}: {requisito.descripcion}" if requisito.descripcion else requisito.nombre))
    for referencia in tramite.referencias_normativas.all():
        campos.append(("Referencia normativa", f"{referencia.nombre}: {referencia.vinculo}"))
    textos = [tramite.nombre, tramite.homoclave or "", *(valor for _, valor in campos if valor)]
    permitidos = pdfmetrics.getFont("FichaDejaVu").face.charWidths.keys() & pdfmetrics.getFont("FichaDejaVuBold").face.charWidths.keys()
    if any(
        (ord(caracter) > 0xFFFF or ord(caracter) not in permitidos) and caracter not in "\n\r\t"
        for texto in textos for caracter in texto
    ):
        return HttpResponseBadRequest("No se puede generar el PDF porque contiene caracteres no admitidos por la fuente. Utiliza la impresión desde el navegador.")

    def parrafo(texto, estilo):
        texto = escape(str(texto).replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")).replace("\n", "<br/>")
        return Paragraph(texto, estilo)

    elementos = [
        parrafo("Ficha informativa no oficial", SUBTITULO),
        parrafo("Consulta y verifica la información antes de realizar un trámite. Esta ficha no constituye una solicitud ni un documento oficial.", NORMAL),
    ]
    if os.environ.get("CATALOGO_DATOS_DEMO") == "1":
        elementos.append(parrafo("DEMOSTRACIÓN: información no verificada y requisitos de ejemplo. No utilices este catálogo para realizar trámites.", SUBTITULO))
    elementos += [parrafo(tramite.nombre, TITULO), parrafo(f"Homoclave: {tramite.homoclave or 'No registrada'}", NORMAL)]
    for nombre, valor in campos:
        if valor:
            elementos.extend([parrafo(nombre, SUBTITULO), parrafo(valor, NORMAL), Spacer(1, 2 * mm)])
    archivo = BytesIO()
    SimpleDocTemplate(archivo, pagesize=(210 * mm, 297 * mm), leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=18 * mm, bottomMargin=18 * mm, title="Ficha informativa no oficial").build(elementos)
    response = HttpResponse(archivo.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="ficha-tramite-{tramite.pk}.pdf"'
    return response
