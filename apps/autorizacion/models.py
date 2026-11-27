from apps.core.models import AuditoriaModel
from django.db import models


class Rol(AuditoriaModel):
    id = models.AutoField(primary_key=True)
    rol = models.CharField(unique=True, max_length=50, db_comment='Rol definido')
    nombre = models.CharField(unique=True, max_length=100, db_comment='Nombre de rol')
    descripcion = models.CharField(max_length=255, db_comment='Descripción de rol')

    class Meta:
        managed = False
        db_table = 'roles'

class Modulo(AuditoriaModel):
    id = models.AutoField(primary_key=True)
    label = models.CharField(max_length=50, db_comment='Etiqueta del módulo para el Sidebar del proyecto')
    url = models.CharField(unique=True, max_length=50, db_comment='Ruta para acceder al módulo')
    nombre = models.CharField(max_length=50, db_comment='Nombre del módulo')
    propiedades = models.JSONField(default=dict, db_comment='Propiedades definidas del módulo, como orden, ícono, etc.')
    modulo = models.ForeignKey('self', models.SET_NULL, db_column='id_modulo', blank=True, null=True, db_comment='Clave foránea que indica que pertenece a otro módulo', related_name='modulos')

    class Meta:
        managed = False
        db_table = 'modulos'


class UsuarioRol(AuditoriaModel):
    rol = models.ForeignKey('Rol', models.PROTECT, db_column='id_rol', db_comment='Clave foránea que referencia la tabla de roles')
    usuario = models.ForeignKey('usuarios.Cuenta', models.PROTECT, db_column='id_usuario', related_name='roles', db_comment='Clave foránea que referencia la tabla usuarios')
    fecha_inicio = models.DateField(db_comment='Fecha desde la que la cuenta tiene asignado este rol')
    fecha_fin = models.DateField(null=True, blank=True, db_comment='Fecha hasta la que la cuenta tuvo asignado este rol')
    

    class Meta:
        managed = False
        db_table = 'usuarios_roles'
        unique_together = (('usuario', 'rol'),)
