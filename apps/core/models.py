from django.db import models
import uuid

class AuditoriaModel(models.Model):
    id = models.UUIDField(default = uuid.uuid4, primary_key=True, editable=False)
    estado = models.CharField(max_length=30, db_column='_estado')
    transaccion = models.CharField(max_length=30, db_column='_transaccion')
    usuario_creacion = models.ForeignKey('usuarios.Cuenta', on_delete=models.PROTECT, related_name='%(app_label)s_%(class)s_creaciones', db_column='_usuario_creacion')
    fecha_creacion = models.DateTimeField(auto_now_add=True, db_column='_fecha_creacion')
    usuario_modificacion = models.ForeignKey('usuarios.Cuenta', on_delete=models.PROTECT, related_name='%(app_label)s_%(class)s_modificaciones', db_column='_usuario_modificacion', null=True, blank=True)
    fecha_modificacion = models.DateTimeField(auto_now=True, db_column='_fecha_modificacion', null=True)

    class Meta:
        abstract = True