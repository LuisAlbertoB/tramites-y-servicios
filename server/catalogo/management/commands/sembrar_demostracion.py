import hashlib
import re
from collections import defaultdict
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalogo.importacion import valor_columna
from catalogo.models import Categoria, Dependencia, Direccion, RegistroImportado, Requisito, Tramite


AVISO = "DATOS DE DEMOSTRACIÓN NO VERIFICADOS. No utilizar para realizar trámites."


def siglas(valor):
    return re.sub(r"[^A-Z0-9]", "", valor.upper())[:40] or "SINCLAVE"


class Command(BaseCommand):
    help = "Siembra datos públicos de demostración desde un libro municipal, sin validar su contenido."

    def add_arguments(self, parser):
        parser.add_argument("archivo", type=Path)

    def handle(self, *args, **options):
        archivo = options["archivo"]
        if not archivo.is_file():
            raise CommandError(f"No existe el archivo: {archivo}")
        with archivo.open("rb") as source:
            archivo_hash = hashlib.file_digest(source, "sha256").hexdigest()

        with transaction.atomic():
            call_command("importar_excel", archivo, stdout=StringIO())
            hojas = defaultdict(list)
            for registro in RegistroImportado.objects.filter(archivo_hash=archivo_hash):
                hojas[registro.hoja].append(registro)

            creados = 0
            omitidos = 0
            for hoja, registros in hojas.items():
                instituciones = {valor_columna(r.datos, 4) for r in registros} - {""}
                if len(instituciones) != 1:
                    raise CommandError(f"La hoja {hoja} no identifica una única institución.")
                nombre_dependencia = instituciones.pop()
                primera_clave = next((valor_columna(r.datos, 5) for r in registros if valor_columna(r.datos, 5)), "")
                dependencia, _ = Dependencia.objects.get_or_create(
                    nombre=nombre_dependencia,
                    defaults={"siglas": siglas(primera_clave.split("-")[0] or hoja)},
                )
                categoria, _ = Categoria.objects.get_or_create(
                    nombre=f"Ejemplo: {hoja}",
                    defaults={"descripcion": "Categoría de demostración, no oficial."},
                )
                for registro in registros:
                    if Tramite.objects.filter(origen_importado=registro).exists():
                        omitidos += 1
                        continue
                    clave = valor_columna(registro.datos, 5)
                    partes = [parte.strip() for parte in clave.split("-")]
                    area = partes[-2] if len(partes) >= 3 else ""
                    nombre_direccion = f"Área no verificada ({area})" if area else "Área no especificada"
                    direccion, _ = Direccion.objects.get_or_create(
                        dependencia=dependencia, nombre=nombre_direccion,
                        defaults={"siglas": siglas(area or "SINAREA")},
                    )
                    nombre = valor_columna(registro.datos, 6)
                    descripcion = valor_columna(registro.datos, 7)
                    tramite = Tramite(
                        direccion=direccion, origen_importado=registro, nombre=nombre,
                        descripcion=f"{AVISO}\n\n{descripcion}".strip(),
                        tipo="servicio" if "servicio" in nombre.casefold() else "tramite",
                        estado=Tramite.Estado.PUBLICADO,
                        fundamento_juridico=valor_columna(registro.datos, 8),
                        modalidad=valor_columna(registro.datos, 10),
                        informacion_pago=valor_columna(registro.datos, 11),
                        tiempo_respuesta=valor_columna(registro.datos, 12),
                        vigencia=valor_columna(registro.datos, 13),
                    )
                    tramite.full_clean()
                    tramite.save()
                    tramite.categorias.add(categoria)
                    requisitos = valor_columna(registro.datos, 9)
                    if requisitos:
                        requisito = Requisito.objects.create(
                            nombre="Requisitos del libro (sin verificar)", descripcion=requisitos,
                        )
                        tramite.requisitos.add(requisito)
                    ejemplo, _ = Requisito.objects.get_or_create(
                        nombre="Ejemplo ficticio: identificación",
                        descripcion="Dato de prueba; no es un requisito oficial.",
                    )
                    tramite.requisitos.add(ejemplo)
                    creados += 1
        self.stdout.write(self.style.SUCCESS(
            f"{creados} registros públicos de demostración creados; {omitidos} conversiones existentes conservadas."
        ))
