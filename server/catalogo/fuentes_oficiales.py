import re
import unicodedata


URL_CATALOGO = "https://www.catalogounico.gob.mx/catalogo/"
URL_AYUNTAMIENTO = "https://chiapas.gob.mx/ejecutivo/tuxtla-gutierrez"
DIRECCION_AYUNTAMIENTO = (
    "Calle Central y 2.ª Norte S/N, Colonia Centro, C.P. 29000, "
    "Tuxtla Gutiérrez, Chiapas"
)
TELEFONO_AYUNTAMIENTO = "961 612 5511"
LATITUD_AYUNTAMIENTO = "16.755348"
LONGITUD_AYUNTAMIENTO = "-93.115470"
MAPA_AYUNTAMIENTO = (
    "https://www.google.com/maps/search/?api=1&query=16.755348%2C-93.115470"
)

CATEGORIA_SLUGS = {
    "Anuncios": "anuncios",
    "Seguridad Pública": "seguridad-publica",
    "Desarrollo Urbano": "desarrollo-urbano",
    "Ecología": "ecologia",
    "Protección Civil": "proteccion-civil",
    "Tesorería": "tesoreria",
    "Gestión del Ayuntamiento": "gestion-del-ayuntamiento",
    "Servicios Públicos": "servicios-publicos",
    "Agua Potable": "agua-potable",
    "Vialidad y Movilidad": "vialidad-y-movilidad",
    "Desarrollo Económico": "desarrollo-economico",
    "Deporte, Cultura y Recreación": "deporte-cultura-y-recreacion",
    "Conectividad": "conectividad",
    "Vivienda Social": "vivienda-social",
    "Autorización Inmediata de Inversiones": "autorizacion-inmediata-de-inversiones",
    "Espectáculos": "espectaculos-2",
    "Fomento Social": "fomento-social",
}

CATEGORIA_POR_HOJA = {
    "oficialia mayor": "Gestión del Ayuntamiento",
    "economia": "Desarrollo Económico",
    "proteccion civil": "Protección Civil",
    "tesoreria": "Tesorería",
    "sec salud": "Fomento Social",
    "transparencia": "Gestión del Ayuntamiento",
    "instituto de la juventud": "Fomento Social",
    "indetux": "Deporte, Cultura y Recreación",
    "itac": "Deporte, Cultura y Recreación",
    "smapa": "Agua Potable",
    "servicios municipales": "Servicios Públicos",
    "sspt": "Vialidad y Movilidad",
    "sga": "Gestión del Ayuntamiento",
    "cmr": "Gestión del Ayuntamiento",
    "desarrollo urbano": "Desarrollo Urbano",
    "medio ambiente": "Ecología",
    "sindicatura": "Gestión del Ayuntamiento",
    "secretaria de la mujer": "Fomento Social",
}

DEPENDENCIA_POR_SECCION = {
    "Seguridad Pública": "Secretaría de seguridad pública de Tuxtla Gutiérrez",
    "Agua Potable": "Sistema Municipal de Agua Potable y Alcantarillado",
    "Desarrollo Económico": "Secretaría de Economía",
    "Deporte, Cultura y Recreación": "Instituto del Deporte Tuxtleco",
    "Autorización Inmediata de Inversiones": "Secretaría de Economía",
    "Anuncios": "Secretaría de Desarrollo Urbano",
    "Protección Civil": "Secretaría de Protección Civíl Municipal",
    "Espectáculos": "Secretaría General del Ayuntamiento",
    "Vialidad y Movilidad": "Secretaría de seguridad pública de Tuxtla Gutiérrez",
    "Desarrollo Urbano": "Secretaría de Desarrollo Urbano",
    "Ecología": "Secretaría de Medio Ambiente y Movilidad Urbana (SMAyMU)",
    "Gestión del Ayuntamiento": "Secretaría General del Ayuntamiento",
    "Tesorería": "Tesorería Municipal",
    "Servicios Públicos": "Secretaría de Servicios Municipales",
    "Fomento Social": "Secretaría para la Igualdad de las Muejres",
    "Vivienda Social": "Secretaría de Desarrollo Urbano",
    "Conectividad": "Dirección de Patrimonio y Obra Pública dependiente de la Sindicatura Municipal",
    "Catastro": "Tesorería Municipal",
}

DEPENDENCIA_POR_MODELO = {
    ("Desarrollo Económico", 1): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 2): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 3): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 4): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 5): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 6): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 7): "Tesorería Municipal",
    ("Desarrollo Económico", 8): "Tesorería Municipal",
    ("Desarrollo Económico", 9): "Tesorería Municipal",
    ("Desarrollo Económico", 10): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 11): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 12): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 13): "Secretaría de Servicios Municipales",
    ("Desarrollo Económico", 14): "Secretaría de Desarrollo Urbano",
    ("Desarrollo Económico", 15): "Secretaría de Desarrollo Urbano",
    ("Desarrollo Económico", 16): "Secretaría de Desarrollo Urbano",
    ("Desarrollo Económico", 18): "Secretaría de Desarrollo Urbano",
    ("Desarrollo Económico", 20): "Secretaría de Desarrollo Urbano",
    ("Desarrollo Económico", 21): "Secretaría de Desarrollo Urbano",
    ("Deporte, Cultura y Recreación", 6): "INSTITUTO TUXTLECO DE ARTE Y CULTURA",
    ("Vialidad y Movilidad", 2): "Secretaría de Desarrollo Urbano",
    ("Vialidad y Movilidad", 3): "Secretaría de Desarrollo Urbano",
    ("Vialidad y Movilidad", 4): "Secretaría de Desarrollo Urbano",
    ("Gestión del Ayuntamiento", 1): "Secretaría de Desarrollo Urbano",
    ("Gestión del Ayuntamiento", 2): "Secretaría de Desarrollo Urbano",
    ("Gestión del Ayuntamiento", 4): "Secretaría de seguridad pública de Tuxtla Gutiérrez",
    ("Gestión del Ayuntamiento", 5): "Coordinación General de la Unidad de Transparencia",
    ("Servicios Públicos", 6): "Secretaría de Desarrollo Urbano",
    ("Conectividad", 1): "Secretaría de Protección Civíl Municipal",
    ("Catastro", 2): "Secretaría de Desarrollo Urbano",
    ("Catastro", 9): "Secretaría de Desarrollo Urbano",
}

_ENCABEZADO_MODELO = re.compile(r"^\s*[A-R]\.\s*(Modelo Nacional.*?)\s*$", re.IGNORECASE)
_NUMERO_SOLO = re.compile(r"^\s*(\d{1,2})\.?\s*$")
_NUMERO_TITULO = re.compile(r"^\s*(\d{1,2})\s+([A-ZÁÉÍÓÚÜÑ].*?)\s*$")
_NUMERO_TITULO_PUNTUADO = re.compile(r"^\s*(\d{1,2})\.\s+([A-ZÁÉÍÓÚÜÑ].*?)\s*$")
_REQUISITO = re.compile(r"^\s*\d{1,2}\.\s+\S")
_REQUISITO_EN_LINEA = re.compile(r"(?<!\S)\d{1,2}\.\s+\S")
_INICIOS_TITULO = {
    "aviso", "autorizacion", "actualizacion", "solicitud", "registro", "reposicion",
    "cedula", "licencia", "permiso", "expedicion", "constancia", "factibilidad",
    "inscripcion", "renovacion", "aprobacion", "dictamen", "evaluacion", "instalacion",
    "cancelacion", "reubicacion", "busqueda", "devolucion", "emision", "cambio",
    "ocupacion", "modificacion", "intervencion", "refrendo", "elaboracion",
    "autorizacion", "asignacion", "actualizacion", "certificacion", "solicitud",
}
_MODALIDAD = re.compile(r"^\s*[a-z]\)\s+.+$", re.IGNORECASE)
_INICIOS_REQUISITO = {
    "formato", "acreditacion", "identificacion", "documento", "copia", "constancia",
    "acta", "comprobante", "permiso", "licencia", "proyecto", "dictamen", "programa",
    "escrito", "recibo", "fotografia", "carta", "resolutivo", "poliza", "factura",
    "analisis", "vigencia", "solicitud",
}
_NOMBRES_MODELO = {
    ("Ecología", 1): "Solicitud de Dictamen Ambiental Municipal",
    ("Ecología", 2): "Licencia Ambiental Municipal",
    ("Ecología", 3): "Permiso para la Operación de Fuentes Móviles de Emisiones Contaminantes",
    ("Ecología", 4): "Registro de Grandes Generadores de Residuos Sólidos Urbanos",
    ("Ecología", 5): "Autorización del Plan de Manejo de Residuos Sólidos Urbanos",
    ("Ecología", 6): "Modificación al Plan de Manejo de Residuos Sólidos Urbanos",
    ("Ecología", 7): "Inscripción al Registro Municipal de Prestadores de Servicios Ambientales",
    ("Ecología", 8): "Autorización para Prestar Servicios de Manejo de Residuos Sólidos Urbanos",
    ("Ecología", 9): "Permiso para Depósito de Basura en Relleno Sanitario Municipal",
    ("Ecología", 10): "Autorización para Intervención de Arbolado o Vegetación",
    ("Ecología", 11): "Autorización de Combustión a Cielo Abierto",
    ("Ecología", 12): "Aviso Ambiental",
    ("Catastro", 1): "Inscripción de Predio y Asignación de Clave Catastral",
    ("Catastro", 2): "Fusión y Subdivisión de Predio",
    ("Catastro", 3): "Actualización de Datos Catastrales",
    ("Catastro", 4): "Copia de Documento Catastral",
    ("Catastro", 5): "Solicitud de Avalúo",
    ("Catastro", 6): "Certificación de Información Catastral",
    ("Catastro", 7): "Levantamiento Topográfico",
    ("Catastro", 8): "Constancia de Información Catastral",
    ("Catastro", 9): "Registro de Persona Perita Especializada",
    ("Desarrollo Urbano", 11): "Autorización de Instalación de Estructuras Temporales (Protección civil Estatal)",
    ("Servicios Públicos", 5): "Búsqueda de Información en Registros del Panteón Municipal (SSM)",
}
_RESPUESTA = re.compile(
    r"^(?:inmediato|(?:\d+\s*(?:a\s*)?\d*\s*)?"
    r"(?:día|días|dia|dias|mes|meses|hora|horas|semana|semanas)"
    r"(?:\s+(?:hábil|hábiles|habil|habiles|naturales))?)$",
    re.IGNORECASE,
)


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    texto = "".join(caracter for caracter in texto if not unicodedata.combining(caracter))
    return re.sub(r"[^a-z0-9]+", " ", texto.casefold()).strip()


def clave_tramite(texto):
    texto = re.sub(r"\bmunicipa\s*\([^)]*\)\s*l\b", "Municipal", str(texto), flags=re.IGNORECASE)
    texto = re.sub(r"\s*\((?:SSM|SDUM|SMM|PC)\)", "", texto, flags=re.IGNORECASE)
    return normalizar(texto)


def categoria_del_modelo(titulo):
    titulo = normalizar(titulo)
    if "seguridad publica" in titulo:
        return "Seguridad Pública"
    if "agua potable" in titulo:
        return "Agua Potable"
    if "desarrollo economico" in titulo:
        return "Desarrollo Económico"
    if "deporte cultura y recreacion" in titulo:
        return "Deporte, Cultura y Recreación"
    if "autorizacion inmediata de inversiones" in titulo:
        return "Autorización Inmediata de Inversiones"
    if "anuncios" in titulo:
        return "Anuncios"
    if "proteccion civil" in titulo:
        return "Protección Civil"
    if "espectaculos" in titulo:
        return "Espectáculos"
    if "vialidad" in titulo:
        return "Vialidad y Movilidad"
    if "desarrollo urbano" in titulo:
        return "Desarrollo Urbano"
    if "ecologia" in titulo:
        return "Ecología"
    if "gestion del ayuntamiento" in titulo:
        return "Gestión del Ayuntamiento"
    if "tesoreria" in titulo:
        return "Tesorería"
    if "servicios publicos" in titulo:
        return "Servicios Públicos"
    if "fomento social" in titulo:
        return "Fomento Social"
    if "vivienda social" in titulo:
        return "Vivienda Social"
    if "conectividad" in titulo:
        return "Conectividad"
    if "catastro" in titulo:
        return "Catastro"
    return None


def categoria_de_hoja(hoja):
    return CATEGORIA_POR_HOJA.get(normalizar(hoja))


def dependencia_del_modelo(modelo):
    seccion = modelo.get("seccion")
    numero = modelo.get("numero")
    return DEPENDENCIA_POR_MODELO.get((seccion, numero), DEPENDENCIA_POR_SECCION.get(seccion))


def vinculo_catalogo(categoria, nombre):
    slug = CATEGORIA_SLUGS.get(categoria)
    if not slug:
        return ""
    nombre = re.sub(r"\s*\((?:SSM|SDUM|SMM|PC)\)", "", str(nombre), flags=re.IGNORECASE)
    tramite_slug = normalizar(nombre).replace(" ", "-")
    return f"{URL_CATALOGO}?tematicas={slug}&tramite={tramite_slug}"


def _es_encabezado(linea):
    limpio = normalizar(linea)
    return limpio in {
        "no",
        "no tramite",
        "no nombre del tramite",
        "tramite",
        "nombre del",
        "nombre del tramite",
        "modalidades",
        "modalidades requisitos",
        "requisitos",
        "tiempo de",
        "tiempo de respuesta",
        "respuesta",
    }


def _es_respuesta(linea, siguiente=""):
    linea = " ".join(linea.split()).rstrip(".")
    siguiente = " ".join(siguiente.split())
    if _RESPUESTA.fullmatch(linea):
        return f"{linea} {siguiente}".strip() if normalizar(siguiente) in {"hábiles", "habiles", "naturales"} else linea
    return None


def _separar_respuesta_inline(linea):
    respuesta = _es_respuesta(linea)
    if respuesta:
        return "", respuesta
    for espacio in re.finditer(r"\s+", linea):
        respuesta = _es_respuesta(linea[espacio.end():])
        if respuesta:
            return linea[:espacio.start()].rstrip(), respuesta
    return linea, ""


def _marcador_modelo(lineas, indice, esperado, tiene_respuesta):
    linea = lineas[indice]
    solo = _NUMERO_SOLO.fullmatch(linea)
    if solo and int(solo.group(1)) == esperado:
        for posterior in lineas[indice + 1:indice + 8]:
            if not posterior.strip() or _es_encabezado(posterior):
                continue
            if _REQUISITO.match(posterior) or _es_respuesta(posterior):
                return None
            if posterior.strip().isdigit():
                continue
            return int(solo.group(1)), ""
        return None

    titulo = _NUMERO_TITULO.fullmatch(linea)
    if titulo and int(titulo.group(1)) == esperado and not _es_respuesta(titulo.group(2)):
        return int(titulo.group(1)), titulo.group(2).strip()

    titulo_puntuado = _NUMERO_TITULO_PUNTUADO.fullmatch(linea)
    if titulo_puntuado and int(titulo_puntuado.group(1)) == esperado:
        primera_palabra = normalizar(titulo_puntuado.group(2)).split(" ", 1)[0]
        if primera_palabra in _INICIOS_TITULO and (tiene_respuesta or esperado == 1):
            return int(titulo_puntuado.group(1)), titulo_puntuado.group(2).strip()
    return None


def _crear_registro(categoria, numero, lineas):
    modo = "titulo"
    titulo = []
    modalidades = []
    requisitos = []
    respuesta = ""
    omitir_siguiente = False
    for indice, linea in enumerate(lineas):
        linea = linea.strip()
        if omitir_siguiente:
            omitir_siguiente = False
            continue
        if respuesta and normalizar(linea.rstrip(".")) in {"habil", "habiles", "naturales"}:
            if normalizar(respuesta).split()[-1] not in {"habil", "habiles", "naturales"}:
                respuesta = f"{respuesta} {linea}"
            continue
        if not linea or linea.isdigit() or _es_encabezado(linea):
            continue
        if categoria == "Catastro" and numero == 1 and modo == "titulo":
            requisito_inline = re.search(r"\b1\.\s+Formato\b", linea, re.IGNORECASE)
            if requisito_inline:
                titulo_continuacion = linea[:requisito_inline.start()].replace("N/A", "").strip()
                if titulo_continuacion:
                    titulo.append(titulo_continuacion)
                linea = linea[requisito_inline.start():]
                tiempo_inline = re.search(r"\s+(\d+\s+d[ií]as?)$", linea, re.IGNORECASE)
                if tiempo_inline:
                    requisitos.append(linea[:tiempo_inline.start()].strip())
                    respuesta = f"{tiempo_inline.group(1)} hábiles"
                    modo = "requisitos"
                    continue
        if modo == "titulo":
            requisito_inline = _REQUISITO_EN_LINEA.search(linea)
            if requisito_inline:
                titulo_continuacion = linea[:requisito_inline.start()].strip()
                if titulo_continuacion:
                    titulo.append(titulo_continuacion)
                linea = linea[requisito_inline.start():]
                modo = "requisitos"
            else:
                if _MODALIDAD.match(linea):
                    modalidades.append(linea)
                    continue
                titulo.append(linea)
                continue
        linea, tiempo_inline = _separar_respuesta_inline(linea)
        if tiempo_inline:
            if len(tiempo_inline) > len(respuesta):
                respuesta = tiempo_inline
            if not linea:
                continue
        if not linea:
            continue
        siguiente = lineas[indice + 1].strip() if indice + 1 < len(lineas) else ""
        tiempo = _es_respuesta(linea, siguiente)
        if tiempo:
            if len(tiempo) > len(respuesta):
                respuesta = tiempo
            if normalizar(siguiente) in {"habiles", "naturales"}:
                omitir_siguiente = True
            continue
        requisitos.append(linea)

    nombre = " ".join(" ".join(titulo).split())
    nombre = re.sub(
        r"\s*\((?:no existe actualmente este concepto en nuestro mpio|medio ambiente|media ambiente)\)",
        "",
        nombre,
        flags=re.IGNORECASE,
    )
    nombre = re.sub(r"\s+comentarlo con.*$", "", nombre, flags=re.IGNORECASE)
    nombre = _NOMBRES_MODELO.get((categoria, numero), nombre)
    texto_requisitos = "\n".join(" ".join(requisitos).splitlines()).strip()
    texto_requisitos = re.sub(r"\n{2,}", "\n", texto_requisitos)
    if categoria == "Catastro" and numero == 1:
        texto_requisitos = texto_requisitos.replace("Asignación de Clave Catastral", "").strip()
    if not nombre:
        return None
    return {
        "numero": numero,
        "nombre": nombre,
        "categoria": categoria,
        "modalidad": "\n".join(modalidades),
        "requisitos": texto_requisitos,
        "tiempo_respuesta": respuesta,
        "url_oficial": vinculo_catalogo(categoria, nombre),
    }


def analizar_acuerdo(texto):
    modelos = []
    categoria = None
    activo = None
    esperado = 1

    def cerrar():
        nonlocal activo
        if activo:
            registro = _crear_registro(categoria, activo["numero"], activo["lineas"])
            if registro:
                registro["seccion"] = categoria
                if categoria == "Catastro":
                    registro["categoria"] = "Gestión del Ayuntamiento"
                    registro["url_oficial"] = vinculo_catalogo(
                        registro["categoria"], registro["nombre"]
                    )
                modelos.append(registro)
        activo = None

    lineas = texto.splitlines()
    for indice, linea in enumerate(lineas):
        encabezado = _ENCABEZADO_MODELO.match(linea)
        if encabezado:
            cerrar()
            titulo_seccion = encabezado.group(1)
            categoria = categoria_del_modelo(titulo_seccion)
            if categoria is None and linea.lstrip().startswith("K."):
                categoria = "Ecología"
            if categoria is None and indice + 1 < len(lineas):
                categoria = categoria_del_modelo(f"{titulo_seccion} {lineas[indice + 1].strip()}")
            esperado = 1
            continue
        if categoria is None:
            continue
        tiene_respuesta = bool(
            activo and any(_es_respuesta(actual) for actual in reversed(activo["lineas"]))
        )
        marcador = _marcador_modelo(lineas, indice, esperado, tiene_respuesta)
        if (
            marcador is None
            and activo is None
            and esperado == 1
            and normalizar(linea).split(" ", 1)[0] in _INICIOS_TITULO
        ):
            marcador = (1, linea.strip())
        if marcador:
            cerrar()
            numero, titulo_inicial = marcador
            lineas_iniciales = [titulo_inicial] if titulo_inicial else []
            activo = {"numero": numero, "lineas": lineas_iniciales}
            esperado += 1
            continue
        if activo:
            if re.match(r"^\s*(?:Duda:|No existe\b|No está\b|No esta\b)", linea, re.IGNORECASE):
                continue
            activo["lineas"].append(linea)
    cerrar()
    return modelos
