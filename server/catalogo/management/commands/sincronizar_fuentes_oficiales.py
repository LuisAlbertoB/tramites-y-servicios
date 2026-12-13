import hashlib
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from io import StringIO

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from catalogo.fuentes_oficiales import (
    CATEGORIA_SLUGS,
    DIRECCION_AYUNTAMIENTO,
    LATITUD_AYUNTAMIENTO,
    LONGITUD_AYUNTAMIENTO,
    MAPA_AYUNTAMIENTO,
    TELEFONO_AYUNTAMIENTO,
    URL_AYUNTAMIENTO,
    URL_CATALOGO,
    analizar_acuerdo,
    categoria_de_hoja,
    clave_tramite,
    dependencia_del_modelo,
    normalizar,
)
from catalogo.importacion import valor_columna
from catalogo.models import Categoria, Dependencia, Direccion, RegistroImportado, Requisito, Tramite


class _SimulacionTerminada(Exception):
    pass


def _hash_archivo(archivo):
    digest = hashlib.sha256()
    with archivo.open("rb") as source:
        for bloque in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def _siglas(valor):
    return re.sub(r"[^A-Z0-9]", "", valor.upper())[:40] or "AYT"


def _texto_requisitos(requisitos_xls, modelos_pdf):
    requisitos_pdf = [modelo["requisitos"] for modelo in modelos_pdf if modelo["requisitos"]]
    requisitos_xls = requisitos_xls.strip()
    modelos_pdf = list(dict.fromkeys(requisitos_pdf))
    if requisitos_xls and any(normalizar(requisitos_xls) == normalizar(texto) for texto in modelos_pdf):
        return "Requisitos del trámite", requisitos_xls
    partes = []
    if requisitos_xls:
        partes.append(f"Requisitos del formato municipal (XLS):\n{requisitos_xls}")
    for texto in modelos_pdf:
        partes.append(f"Requisitos del modelo nacional (PDF):\n{texto}")
    if not partes:
        return None
    nombre = "Requisitos del trámite"
    return nombre, "\n\n".join(partes)


def _tiempo_respuesta(tiempo_xls, modelos_pdf):
    tiempos_pdf = list(dict.fromkeys(
        modelo["tiempo_respuesta"] for modelo in modelos_pdf if modelo["tiempo_respuesta"]
    ))
    tiempo_xls = tiempo_xls.strip()
    if not tiempo_xls:
        return " / ".join(tiempos_pdf)
    if not tiempos_pdf or all(normalizar(tiempo_xls) == normalizar(tiempo) for tiempo in tiempos_pdf):
        return tiempo_xls
    partes = [f"Modelo nacional (PDF): {tiempo}" for tiempo in tiempos_pdf]
    partes.append(f"Formato municipal (XLS): {tiempo_xls}")
    return " / ".join(partes)


class Command(BaseCommand):
    help = (
        "Fusiona los trámites del libro municipal y los modelos del acuerdo, "
        "conservando ambas fuentes, clasificando por temática y asignando dependencias del XLS."
    )

    def add_arguments(self, parser):
        parser.add_argument("excel", type=Path)
        parser.add_argument("pdf", type=Path)
        parser.add_argument("--dry-run", action="store_true", help="Valida y cuenta sin guardar cambios.")

    def handle(self, *args, **options):
        excel = options["excel"]
        pdf = options["pdf"]
        if not excel.is_file():
            raise CommandError(f"No existe el archivo XLS: {excel}")
        if not pdf.is_file():
            raise CommandError(f"No existe el archivo PDF: {pdf}")
        try:
            resultado = subprocess.run(
                ["pdftotext", "-raw", str(pdf), "-"],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except FileNotFoundError as error:
            raise CommandError("Se requiere pdftotext (paquete poppler-utils) para leer el acuerdo PDF.") from error
        except subprocess.CalledProcessError as error:
            detalle = error.stderr.strip() or "No se pudo extraer el texto del acuerdo."
            raise CommandError(detalle) from error

        modelos = analizar_acuerdo(resultado.stdout)
        if not modelos:
            raise CommandError("No se encontraron modelos en el PDF; no se modificaron datos.")
        categorias_desconocidas = sorted({m["categoria"] for m in modelos if m["categoria"] not in CATEGORIA_SLUGS})
        if categorias_desconocidas:
            raise CommandError(f"El PDF contiene temáticas sin clasificar: {', '.join(categorias_desconocidas)}")

        excel_hash = _hash_archivo(excel)
        pdf_hash = _hash_archivo(pdf)
        contadores = {"xls": 0, "pdf": len(modelos), "coincidencias": 0, "tramites": 0}
        try:
            with transaction.atomic():
                call_command("importar_excel", excel, stdout=StringIO())
                registros_xls = list(
                    RegistroImportado.objects.filter(archivo_hash=excel_hash).order_by("hoja", "fila")
                )
                if not registros_xls:
                    raise CommandError("El libro no contiene registros municipales importables.")
                for registro in registros_xls:
                    municipio = valor_columna(registro.datos, 3)
                    municipio_normalizado = normalizar(municipio)
                    if municipio_normalizado and municipio_normalizado not in {
                        "tuxtla gutierrez",
                        "tuxtla gutierrez chiapas",
                    }:
                        raise CommandError(
                            f"El registro {registro.hoja}, fila {registro.fila} no corresponde a Tuxtla Gutiérrez."
                        )
                    if not categoria_de_hoja(registro.hoja):
                        raise CommandError(f"No hay temática configurada para la hoja {registro.hoja}.")
                dependencias_por_hoja = defaultdict(set)
                for registro in registros_xls:
                    dependencia_nombre = valor_columna(registro.datos, 4)
                    if dependencia_nombre:
                        dependencias_por_hoja[normalizar(registro.hoja)].add(dependencia_nombre)
                dependencias_xls = {
                    dependencia
                    for dependencias in dependencias_por_hoja.values()
                    for dependencia in dependencias
                }
                registros_pdf = []
                for modelo in modelos:
                    dependencia_nombre = dependencia_del_modelo(modelo)
                    if not dependencia_nombre:
                        raise CommandError(
                            f"No hay dependencia asignada para el modelo {modelo['seccion']} {modelo['numero']}."
                        )
                    if dependencia_nombre not in dependencias_xls:
                        raise CommandError(
                            f"La dependencia {dependencia_nombre} del modelo "
                            f"{modelo['seccion']} {modelo['numero']} no está respaldada por el XLS."
                        )
                    datos_pdf = {
                        "nombre": modelo["nombre"],
                        "categoria": modelo["categoria"],
                        "seccion": modelo["seccion"],
                        "modalidad": modelo["modalidad"],
                        "requisitos": modelo["requisitos"],
                        "tiempo_respuesta": modelo["tiempo_respuesta"],
                        "url_oficial": modelo["url_oficial"],
                        "dependencia": dependencia_nombre,
                    }
                    registro, _ = RegistroImportado.objects.get_or_create(
                        archivo_hash=pdf_hash,
                        hoja=modelo["seccion"],
                        fila=modelo["numero"],
                        defaults={"datos": datos_pdf},
                    )
                    if registro.datos != datos_pdf:
                        registro.datos = datos_pdf
                        registro.save(update_fields=["datos"])
                    registros_pdf.append((modelo, registro))

                modelos_por_nombre = defaultdict(list)
                for modelo, registro in registros_pdf:
                    modelos_por_nombre[clave_tramite(modelo["nombre"])].append((modelo, registro))
                contadores["xls"] = len(registros_xls)
                contadores["coincidencias"] = sum(
                    bool(modelos_por_nombre.get(clave_tramite(valor_columna(r.datos, 6))))
                    for r in registros_xls
                )

                for registro in registros_xls:
                    nombre = valor_columna(registro.datos, 6)
                    coincidencias = modelos_por_nombre.get(clave_tramite(nombre), [])
                    categoria_nombres = {
                        modelo["categoria"] for modelo, _ in coincidencias
                    } or {categoria_de_hoja(registro.hoja)}
                    dependencia_nombre = valor_columna(registro.datos, 4)
                    if not dependencia_nombre:
                        dependencias_hoja = dependencias_por_hoja[normalizar(registro.hoja)]
                        if len(dependencias_hoja) != 1:
                            raise CommandError(
                                f"No se puede identificar la dependencia del registro "
                                f"{registro.hoja}, fila {registro.fila}: el XLS no la indica "
                                "y la hoja tiene dependencias múltiples o ninguna."
                            )
                        dependencia_nombre = next(iter(dependencias_hoja))
                    self._sincronizar_tramite(
                        registro,
                        nombre,
                        valor_columna(registro.datos, 7),
                        valor_columna(registro.datos, 8),
                        valor_columna(registro.datos, 9),
                        valor_columna(registro.datos, 10),
                        valor_columna(registro.datos, 11),
                        valor_columna(registro.datos, 12),
                        valor_columna(registro.datos, 13),
                        categoria_nombres,
                        [modelo for modelo, _ in coincidencias],
                        [registro_pdf for _, registro_pdf in coincidencias],
                        dependencia_nombre=dependencia_nombre,
                    )
                    contadores["tramites"] += 1

                nombres_xls = {clave_tramite(valor_columna(r.datos, 6)) for r in registros_xls}
                for modelo, registro_pdf in registros_pdf:
                    if clave_tramite(modelo["nombre"]) in nombres_xls:
                        continue
                    self._sincronizar_tramite(
                        registro_pdf,
                        modelo["nombre"],
                        "",
                        "",
                        modelo["requisitos"],
                        "",
                        "",
                        modelo["tiempo_respuesta"],
                        "",
                        {modelo["categoria"]},
                        [modelo],
                        [],
                        solo_pdf=True,
                        dependencia_nombre=dependencia_del_modelo(modelo),
                    )
                    contadores["tramites"] += 1

                if options["dry_run"]:
                    raise _SimulacionTerminada
        except _SimulacionTerminada:
            self.stdout.write(self.style.WARNING(self._resumen(contadores, simulacion=True)))
            return

        self.stdout.write(self.style.SUCCESS(self._resumen(contadores)))

    def _sincronizar_tramite(
        self, registro, nombre, descripcion, fundamento, requisitos_xls, modalidad,
        pago, tiempo_xls, vigencia, categoria_nombres, modelos_pdf, fuentes_pdf,
        solo_pdf=False, dependencia_nombre="",
    ):
        categoria_objs = [
            Categoria.objects.get_or_create(
                nombre=nombre_categoria,
                defaults={
                    "descripcion": f"Temática del Catálogo Único de Trámites: {URL_CATALOGO}",
                },
            )[0]
            for nombre_categoria in sorted(categoria_nombres)
        ]
        if solo_pdf:
            homoclave = ""
        else:
            dependencia_nombre = dependencia_nombre or valor_columna(registro.datos, 4)
            homoclave = valor_columna(registro.datos, 5)
        if not dependencia_nombre:
            raise CommandError(
                f"No se puede sincronizar {nombre}: no hay una dependencia respaldada por las fuentes."
            )
        dependencia, _ = Dependencia.objects.get_or_create(
            nombre=dependencia_nombre,
            defaults={"siglas": _siglas(homoclave.split("-")[0] if homoclave else "AYT")},
        )
        direccion, _ = Direccion.objects.update_or_create(
            dependencia=dependencia,
            nombre="Palacio Municipal",
            defaults={
                "siglas": "PM",
                "ubicacion": DIRECCION_AYUNTAMIENTO,
                "contacto": (
                    f"Teléfono general del Ayuntamiento: {TELEFONO_AYUNTAMIENTO}\n"
                    f"Fuente de domicilio: {URL_AYUNTAMIENTO}"
                ),
                "telefono": TELEFONO_AYUNTAMIENTO,
                "latitud": LATITUD_AYUNTAMIENTO,
                "longitud": LONGITUD_AYUNTAMIENTO,
                "mapa_vinculo": MAPA_AYUNTAMIENTO,
            },
        )
        requisitos = _texto_requisitos(requisitos_xls, modelos_pdf)
        requisitos_obj = None
        if requisitos:
            requisitos_obj, _ = Requisito.objects.get_or_create(nombre=requisitos[0], descripcion=requisitos[1])

        fuentes = [registro, *fuentes_pdf]
        tramite = self._tramite_existente(registro, nombre)
        fuente_principal = registro if not solo_pdf else registro
        modalidades_pdf = list(dict.fromkeys(
            modelo["modalidad"] for modelo in modelos_pdf if modelo.get("modalidad")
        ))
        modalidad = modalidad.strip()
        if modalidades_pdf:
            modalidad_pdf = " / ".join(modalidades_pdf)
            if not modalidad:
                modalidad = modalidad_pdf
            elif normalizar(modalidad) != normalizar(modalidad_pdf):
                modalidad = f"Modelo nacional (PDF): {modalidad_pdf} / formato municipal (XLS): {modalidad}"
        campos = {
            "direccion": direccion,
            "nombre": nombre,
            "descripcion": descripcion,
            "homoclave": homoclave or None,
            "tipo": "servicio" if "servicio" in nombre.casefold() else "tramite",
            "estado": Tramite.Estado.PUBLICADO,
            "fundamento_juridico": fundamento,
            "modalidad": modalidad,
            "vinculo_oficial": modelos_pdf[0]["url_oficial"] if modelos_pdf else "",
            "genera_pago": self._genera_pago(pago) if not solo_pdf else None,
            "informacion_pago": pago,
            "importe_pago": None,
            "moneda_pago": None,
            "fundamento_pago": "",
            "tiempo_respuesta": _tiempo_respuesta(tiempo_xls, modelos_pdf),
            "vigencia": vigencia,
            "ubicacion": DIRECCION_AYUNTAMIENTO,
        }
        if tramite is None:
            tramite = Tramite(direccion=direccion, origen_importado=fuente_principal, **{
                campo: valor for campo, valor in campos.items() if campo != "direccion"
            })
        else:
            for campo, valor in campos.items():
                setattr(tramite, campo, valor)
            if tramite.origen_importado_id is None:
                tramite.origen_importado = fuente_principal
        tramite.full_clean()
        tramite.save()
        tramite.fuentes_importadas.add(*fuentes)
        tramite.categorias.set(categoria_objs)
        tramite.requisitos.set([requisitos_obj] if requisitos_obj else [])

    @staticmethod
    def _genera_pago(texto):
        valor = normalizar(texto)
        if re.match(r"^(si|sí)\b", texto.strip(), re.IGNORECASE):
            return True
        if valor.startswith("no ") or valor == "no":
            return False
        return None

    @staticmethod
    def _tramite_existente(registro, nombre):
        por_origen = Tramite.objects.filter(
            Q(origen_importado=registro) | Q(fuentes_importadas=registro)
        ).distinct().first()
        if por_origen:
            return por_origen
        return Tramite.objects.filter(
            Q(origen_importado__hoja=registro.hoja, origen_importado__fila=registro.fila)
            | Q(fuentes_importadas__hoja=registro.hoja, fuentes_importadas__fila=registro.fila)
        ).distinct().first() or Tramite.objects.filter(
            origen_importado__isnull=False, nombre__iexact=nombre
        ).first()

    @staticmethod
    def _resumen(contadores, simulacion=False):
        prefijo = "Simulación: " if simulacion else ""
        return (
            f"{prefijo}{contadores['xls']} filas XLS, {contadores['pdf']} modelos PDF, "
            f"{contadores['coincidencias']} coincidencias por nombre y "
            f"{contadores['tramites']} trámites sincronizados."
        )
