import hashlib
from datetime import date, datetime, time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook

from catalogo.models import RegistroImportado


def serializar(valor):
    if isinstance(valor, (date, datetime, time)):
        return valor.isoformat()
    return valor


class Command(BaseCommand):
    help = "Importa filas del libro a una bandeja de revisión, sin publicarlas."

    def add_arguments(self, parser):
        parser.add_argument("archivo", type=Path)

    def handle(self, *args, **options):
        archivo = options["archivo"]
        if not archivo.is_file():
            raise CommandError(f"No existe el archivo: {archivo}")
        digest = hashlib.sha256()
        with archivo.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        archivo_hash = digest.hexdigest()
        libro = load_workbook(archivo, read_only=True, data_only=True)
        creados = 0
        try:
            with transaction.atomic():
                for hoja in libro.worksheets:
                    encabezados = [cell.value for cell in hoja[3]]
                    if len(encabezados) < 6 or not encabezados[5] or "TRÁMITE" not in str(encabezados[5]).upper():
                        raise CommandError(f"Encabezado inesperado en la hoja {hoja.title}, fila 3.")
                    for numero, fila in enumerate(hoja.iter_rows(min_row=4, values_only=True), start=4):
                        if len(fila) < 6 or not fila[5] or not str(fila[5]).strip():
                            continue
                        datos = {
                            f"{indice + 1}: {str(encabezado).strip()}": serializar(valor)
                            for indice, (encabezado, valor) in enumerate(zip(encabezados, fila))
                            if encabezado is not None and valor is not None
                        }
                        _, creado = RegistroImportado.objects.get_or_create(
                            archivo_hash=archivo_hash, hoja=hoja.title, fila=numero,
                            defaults={"datos": datos},
                        )
                        creados += int(creado)
        finally:
            libro.close()
        self.stdout.write(self.style.SUCCESS(
            f"{creados} registros nuevos en revisión; ninguno fue publicado."
        ))
