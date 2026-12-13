import secrets

from django.contrib.auth import get_user_model, password_validation
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Genera y muestra una contraseña nueva para un usuario existente."

    def add_arguments(self, parser):
        parser.add_argument("usuario")

    def handle(self, *args, **options):
        User = get_user_model()
        with transaction.atomic():
            try:
                usuario = User.objects.select_for_update().get(username=options["usuario"])
            except User.DoesNotExist as error:
                raise CommandError("No existe el usuario indicado.") from error
            password = secrets.token_urlsafe(24)
            password_validation.validate_password(password, usuario)
            usuario.set_password(password)
            usuario.save(update_fields=["password"])
        self.stdout.write(f"Nueva contraseña temporal para {usuario.username}: {password}")
