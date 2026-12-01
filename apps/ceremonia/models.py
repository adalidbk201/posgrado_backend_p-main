from apps.core.models import AuditoriaModel
from django.db import models

class Sala(AuditoriaModel):
    nombre_sala = models.CharField(unique=True, max_length=150, db_comment='Nombre del sala')

    class Meta:
        managed = False
        db_table = 'psg_sala'
        ordering = ['-nombre_sala']

class Nivel(AuditoriaModel):
    numero_nivel = models.IntegerField(db_comment='Número del nivel dentro de la sala')
    nombre_nivel = models.CharField(max_length=50, blank=True, null=True, db_comment='Nombre descriptivo del nivel (opcional)')
    filas = models.IntegerField(db_comment='Cantidad total de filas de butacas configuradas en este nivel')
    columnas = models.IntegerField(db_comment='Cantidad total de columnas de butacas configuradas en este nivel')
    sala = models.ForeignKey('Sala', models.PROTECT, db_column='id_sala', related_name='niveles', db_comment='clave foránea que referencia la tabla de Sala')

    class Meta:
        managed = False
        db_table = 'psg_niveles'
        unique_together = (('sala', 'numero_nivel'), ('sala', 'nombre_nivel'),)
        ordering = ['-numero_nivel']

class Butaca(AuditoriaModel):

    BUTACA_CHOICES = [
        ('FUNCIONANDO', 'Funcionando'),
        ('EN_MANTENIMIENTO', 'En Mantenimiento'),
        ('FUERA_DE_SERVICIO', 'Fuera de Servicio'),
    ]

    fila = models.IntegerField(db_comment='Número de fila dentro del nivel (1, 2, 3, etc.)')
    columna = models.IntegerField(db_comment='Número de columna dentro del nivel (1, 2, 3, etc.)')
    codigo_butaca = models.CharField(max_length=150, db_comment='Código de la Butaca')
    estado_butaca = models.CharField(max_length=150, choices=BUTACA_CHOICES, db_comment='estado de butaca')
    nivel = models.ForeignKey('Nivel', models.PROTECT, db_column='id_nivel', db_comment='clave foránea que referencia la tabla de Nivel (psg_niveles)')

    class Meta:
        managed = False
        db_table = 'psg_butaca'
        unique_together = (('nivel', 'codigo_butaca'), ('nivel', 'fila', 'columna'),)
        ordering = ['-codigo_butaca']

class Colacion(AuditoriaModel):
    fecha_colacion = models.DateField(db_comment='Fecha en la que se realiza la colación')
    turno = models.CharField(max_length=150, db_comment='Turno del día de la colación')
    descripcion = models.CharField(max_length=150, db_comment='Una descripción para la colación')
    sala = models.ForeignKey('Sala', models.PROTECT, db_column='id_sala', db_comment='clave foránea que referencia la tabla de Sala')
    programa = models.ForeignKey('academico.Programa', models.PROTECT, db_column='id_programa', related_name='colaciones', db_comment='clave foránea que referencia la tabla de Programa')

    class Meta:
        managed = False
        db_table = 'psg_colacion'
        unique_together = (('sala', 'fecha_colacion', 'turno'),)
        ordering = ['-fecha_colacion']

class AsignacionButaca(AuditoriaModel):
    colacion = models.ForeignKey('Colacion', models.PROTECT, db_column='id_colacion', db_comment='Clave foránea que referencia a la tabla colación')
    titulado = models.ForeignKey('academico.Titulado', models.PROTECT, db_column='id_titulado', db_comment='Clave foránea que referencia a la tabla titulados')
    butaca = models.ForeignKey('Butaca', models.PROTECT, db_column='id_butaca', db_comment='Clave foránea que referencia a la tabla butaca')

    class Meta:
        managed = False
        db_table = 'psg_asignacion_butaca'
        unique_together = (('colacion', 'butaca'), ('colacion', 'titulado'),)
        ordering = ['-colacion']

class Asistencia(AuditoriaModel):

    ASISTENCIA_CHOICES = [
    ('ASISTIO', 'Asistió'),
    ('NO_ASISTIO', 'No asistió'),
    ('JUSTIFICADO', 'Justificado'),
    ('RETIRADO', 'Retirado'),
    ]
    
    fecha_registro = models.DateField(db_comment='fecha  de la asistencia')
    asistencia = models.CharField(max_length=20, choices=ASISTENCIA_CHOICES, db_comment='Indica si el titulado asistió o no a la colación. Valores permitidos: ASISTIO / NO_ASISTIO')
    observacion = models.CharField(max_length=150, blank=True, null=True, db_comment='observaciones de la asistencia')
    asignacion_butaca = models.ForeignKey('AsignacionButaca', models.PROTECT, db_column='id_asignacion_butaca', related_name='asistencia', db_comment='clave foránea que referencia la tabla de asignación de butaca')

    class Meta:
        managed = False
        db_table = 'psg_asistencia'
        ordering = ['-fecha_registro']

class Comunicado(AuditoriaModel):

    COMUNICADO_CHOICES = [
        ('PUBLICADO', 'Publicado'),
        ('CANCELADO', 'Cancelado'),
        ('EXPIRADO', 'Expirado'),
    ]

    foto = models.CharField(max_length=150, db_comment='foto del comunicado para la colacion')
    fecha_expiracion = models.DateTimeField(db_comment='Fecha y hora que dura el comunicado')
    estado_comunicado = models.CharField(max_length=150, choices=COMUNICADO_CHOICES, db_comment='estado del comunicado para la colacion')
    descripcion = models.CharField(max_length=150, db_comment='descripcion del comunicado para la colacion')
    colaciones = models.ManyToManyField('Colacion', through='ComunicadoColacion', related_name='comunicados')

    class Meta:
        managed = False
        db_table = 'psg_comunicado'
        ordering = ['-fecha_expiracion']

class ComunicadoColacion(AuditoriaModel):
    comunicado = models.ForeignKey('Comunicado', models.PROTECT, db_column='id_comunicado', db_comment='clave foránea que referencia la tabla de comunicado')
    colacion = models.ForeignKey('Colacion', models.PROTECT, db_column='id_colacion', db_comment='clave foránea que referencia la tabla de colacion')

    class Meta:
        managed = False
        db_table = 'psg_comunicado_colacion'
        unique_together = (('comunicado', 'colacion'),)
        ordering = ['-fecha_creacion']