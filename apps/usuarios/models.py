from apps.core.models import AuditoriaModel
from django.db import models


class Cuenta(AuditoriaModel):
    nombre_usuario = models.CharField(max_length=50, db_column='nombre_usuario', db_comment='nombre de usuario, usualmente carnet de identidad')
    contrasena = models.CharField(max_length=255, db_comment='contraseña del usuario')
    intentos = models.IntegerField(db_comment='número de intentos de inicio de sesión fallidos')
    codigo_desbloqueo = models.CharField(max_length=100, blank=True, null=True, db_comment='código de desbloqueo de la cuenta de usuario')
    codigo_recuperacion = models.CharField(max_length=100, blank=True, null=True, db_comment='código de recuperación de la cuenta de usuario')
    codigo_transaccion = models.CharField(max_length=100, blank=True, null=True, db_comment='código de transacción de la cuenta de usuario')
    codigo_activacion = models.CharField(max_length=100, blank=True, null=True, db_comment='código de activación de la cuenta de usuario')
    fecha_bloqueo = models.DateTimeField(blank=True, null=True, db_comment='fecha de bloqueo de la cuenta de usuario')
    url_foto = models.CharField(max_length=50, blank=True, null=True, db_comment='URL de la foto de perfil del usuario')
    persona = models.OneToOneField('academico.Persona', on_delete=models.SET_NULL, db_column='id_persona', blank=True, null=True, db_comment='clave foránea que referencia la tabla de persona')

    class Meta:
        managed = False
        db_table = 'cuenta'
        ordering = ['-fecha_creacion']

    @property
    def is_authenticated(self):
     return True

    def tiene_rol(self, codigo_rol):
        from django.utils import timezone

        hoy = timezone.now().date()

        return self.roles.filter(
            rol__rol=codigo_rol,
            estado='ACTIVO',
            fecha_inicio__lte=hoy,
        ).filter(
            models.Q(fecha_fin__isnull=True) |
            models.Q(fecha_fin__gte=hoy)
        ).exists()