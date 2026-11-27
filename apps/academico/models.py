# MODELO MENCIÓN AGREGADA --> CREAR ERIALIZER Y VIEW

from apps.core.models import AuditoriaModel
from django.db import models


class Persona(AuditoriaModel):
    PERSONA_CHOICES = [
        ('MASCULINO', 'Masculino'),
        ('FEMENINO', 'Femenino'),
    ]

    nro_documento = models.CharField(max_length=30, db_comment='Número de documento de la persona')
    nombres = models.CharField(max_length=100, db_comment='Nombre del Persona')
    primer_apellido = models.CharField(max_length=50, db_comment='Primer apellido del Persona')
    segundo_apellido = models.CharField(max_length=50, blank=True, null=True, db_comment='Segundo apellido de la persona')
    expedido = models.CharField(max_length=30, blank=True, null=True, db_comment='Número de documento de la persona')
    pais_documento = models.CharField(max_length=50, blank=True, null=True, db_comment='País al cual es perteneciente el documento.')
    genero = models.CharField(max_length=15, choices=PERSONA_CHOICES, blank=True, null=True, db_comment='Género de la persona')
    celular = models.CharField(max_length=20, db_comment='Telefono de la persona')
    correo_electronico = models.CharField(max_length=255, blank=True, null=True)
    codigo_verificacion = models.CharField(db_column='codigoVerificacion', max_length=10, blank=True, null=True)
    observacion = models.CharField(max_length=255, blank=True, null=True)
    fecha_nacimiento = models.DateField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'psg_persona'
        unique_together = (('nro_documento', 'pais_documento'),)

class Programa(AuditoriaModel):
    nombre_programa = models.CharField(max_length=100, db_comment='Nombre del programa')
    grado_academico = models.ForeignKey('academico.GradoAcademico', models.PROTECT, related_name='programas', db_column='id_grado_academico', db_comment='clave forßnea que referencia la tabla de Grado Academico')

    class Meta:
        managed = False
        db_table = 'psg_programas'

class Mencion(AuditoriaModel):
    id = models.AutoField(primary_key=True)
    mencion = models.CharField(unique=True, max_length=150, db_comment='Nombre de la mención (ej. Gestión Educativa)')

    class Meta:
        managed = False
        db_table = 'psg_mencion'

#  sacar mencion de programa en serializer
class ProgramaMencion(AuditoriaModel):
    programa = models.ForeignKey('academico.Programa', models.PROTECT, db_column='id_programa')
    mencion = models.ForeignKey('academico.Mencion', models.PROTECT, db_column='id_mencion')
    
    class Meta:
        managed = False
        db_table = 'psg_programa_mencion'
        unique_together = (('programa', 'mencion'),)


class GradoAcademico(AuditoriaModel):
    id = models.AutoField(primary_key=True)
    grado_academico = models.CharField(max_length=150, db_comment='Nombre del grado', unique=True)
    jerarquia = models.IntegerField(db_comment='Jerarquia del grado')

    class Meta:
        managed = False
        db_table = 'psg_grado_academico'

class Titulado(AuditoriaModel):
    fecha_titulacion = models.DateTimeField(blank=True, null=True, db_comment='fecha del dia de titulacion')
    grado_posgraduante = models.CharField(max_length=100, db_comment='Grado en que se encuentre el estudiante')
    serie = models.CharField(max_length=50, db_comment='serie')
    nro_titulo = models.CharField(max_length=50, db_comment='numero de titulacion del estudiante')
    persona = models.ForeignKey('academico.Persona', models.PROTECT, db_column='id_persona', related_name='titulados', db_comment='clave forßnea que referencia la tabla de persona')
    programa = models.ForeignKey('academico.Programa', models.PROTECT, db_column='id_programa', db_comment='clave forßnea que referencia la tabla de programas')
    mencion = models.ForeignKey('academico.Mencion',models.PROTECT,db_column='id_mencion')

    class Meta:
        managed = False
        db_table = 'psg_titulados'

