import secrets

from django.contrib.auth import get_user_model, password_validation
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalogo.models import Direccion, Perfil


class Command(BaseCommand):
    help = "Crea usuarios de demostración y muestra sus contraseñas una sola vez."

    def handle(self, *args, **options):
        User = get_user_model()
        nombres = ("root_demo", "subenlace_demo", "enlace_demo", "asesor_demo")
        credenciales = []
        with transaction.atomic():
            if User.objects.filter(username__in=nombres).exists():
                raise CommandError("Ya existe al menos una cuenta de demostración; no se modificó ninguna.")
            direccion = Direccion.objects.select_related("dependencia").order_by(
                "dependencia__nombre", "nombre", "pk"
            ).first()
            if not direccion:
                raise CommandError("Se necesita al menos una dirección para asignar los roles.")
            for nombre in nombres:
                password = secrets.token_urlsafe(24)
                candidato = User(username=nombre)
                password_validation.validate_password(password, candidato)
                usuario = User.objects.create_user(
                    username=nombre, password=password, is_staff=True, is_superuser=nombre == "root_demo"
                )
                if nombre == "subenlace_demo":
                    Perfil.objects.create(usuario=usuario, rol=Perfil.Rol.SUBENLACE, direccion=direccion)
                elif nombre == "enlace_demo":
                    Perfil.objects.create(usuario=usuario, rol=Perfil.Rol.ENLACE, dependencia=direccion.dependencia)
                elif nombre == "asesor_demo":
                    Perfil.objects.create(usuario=usuario, rol=Perfil.Rol.ASESOR)
                credenciales.append((nombre, password))
        self.stdout.write(f"Ámbito de ejemplo: {direccion.dependencia.nombre} / {direccion.nombre}")
        self.stdout.write("Contraseñas temporales; cámbialas y elimina esta salida después de guardarlas.")
        for nombre, password in credenciales:
            self.stdout.write(f"{nombre}: {password}")
