import uuid

from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = (
        "Crea el usuario SISTEMA (autoreferenciado) necesario para poder "
        "insertar cualquier otro registro de auditoría en una base nueva. "
        "Sin este usuario, el primer INSERT en cualquier tabla falla porque "
        "usuario_creacion es NOT NULL con FK a usuarios.cuenta."
    )

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM usuarios.cuenta WHERE nombre_usuario = 'SISTEMA'"
            )
            existente = cursor.fetchone()

            if existente:
                self.stdout.write(
                    self.style.WARNING(
                        f"El usuario SISTEMA ya existe (id={existente[0]}). No se creó nada nuevo."
                    )
                )
                return

            id_sistema = str(uuid.uuid4())

            cursor.execute(
                """
                INSERT INTO usuarios.cuenta (
                    id, _estado, _transaccion, _usuario_creacion, _fecha_creacion,
                    nombre_usuario, contrasena, intentos
                )
                VALUES (%s, 'ACTIVO', 'SEED', %s, now(), 'SISTEMA', 'sin-acceso', 0)
                """,
                [id_sistema, id_sistema],
            )

        self.stdout.write(
            self.style.SUCCESS(f"Usuario SISTEMA creado con id: {id_sistema}")
        )
        self.stdout.write(
            self.style.WARNING(
                "Guardá este id — lo vas a necesitar como usuario_creacion "
                "al sembrar roles, personas u otros datos de prueba."
            )
        )
