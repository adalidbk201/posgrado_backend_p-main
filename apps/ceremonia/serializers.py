from rest_framework import serializers
from .models import Sala, Nivel, Butaca, Colacion, AsignacionButaca, Asistencia, Comunicado, ComunicadoColacion
from apps.core.constants import CAMPOS_AUDITORIA, CAMPOS_OCULTOS_AUDITORIA
from apps.academico.models import Persona, GradoAcademico, Programa, Titulado
from apps.academico.serializers import ProgramaListSerializer
from django.db import transaction
from apps.mensajeria.services import FileService
# =====================================================================================
class NivelLIstSerializer(serializers.ModelSerializer):
    nombre_sala = serializers.CharField(
        source='sala.nombre_sala',
        read_only=True
    )
    class Meta:
        model = Nivel
        fields = ['id', 'numero_nivel', 'nombre_nivel', 'filas', 'columnas','sala',
            'nombre_sala']

class NivelcreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Nivel
        fields = ['numero_nivel', 'nombre_nivel', 'filas', 'columnas', 'sala']


class SalaListSerializer(serializers.ModelSerializer):
    niveles = NivelLIstSerializer(
        
        many=True,
        read_only=True
    )

    class Meta:
        model = Sala
        fields = ['estado', 'id', 'nombre_sala', 'niveles']
        read_only_fields = CAMPOS_AUDITORIA

class NivelCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Nivel
        fields = ['numero_nivel','nombre_nivel','filas','columnas']

class SalaNivelCreateUpdateSerializer(serializers.ModelSerializer):
    niveles = NivelCreateSerializer(many=True)
    class Meta:
        model = Sala
        fields = ['nombre_sala', 'niveles']

    def create(self, validated_data):
        niveles_data = validated_data.pop('niveles')

        usuario_creacion = validated_data.get('usuario_creacion')
        usuario_modificacion = validated_data.get('usuario_modificacion')
        estado = validated_data.get('estado')
        transaccion = validated_data.get('transaccion')

        sala = Sala.objects.create(**validated_data)

        for nivel_data in niveles_data:
            Nivel.objects.create(
                sala=sala,
                usuario_creacion=usuario_creacion,
                usuario_modificacion=usuario_modificacion,
                estado=estado,
                transaccion=transaccion,
                **nivel_data
            )

        return sala

class SalaUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sala
        fields = ['nombre_sala']


class ButacaListSerializer(serializers.ModelSerializer):
    nivel = NivelLIstSerializer(read_only=True)
    class Meta:
        model = Butaca
        fields = ['id', 'fila', 'columna', 'codigo_butaca', 'estado_butaca', 'nivel']


class ButacaCrearSerializer(serializers.ModelSerializer):
    class Meta:
        model = Butaca
        fields = ['fila', 'columna', 'codigo_butaca']



class SalaListColacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sala
        fields = ['id', 'nombre_sala']

class ColacionListSerializer(serializers.ModelSerializer):
    sala = SalaListColacionSerializer()
    programa = ProgramaListSerializer()

    class Meta:
        model = Colacion
        fields = ['id', 'fecha_colacion', 'turno', 'descripcion', 'estado', 'sala', 'programa']

class ColacionCreateupdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Colacion
        fields = ['fecha_colacion', 'turno', 'descripcion', 'sala', 'programa']


class ColacionComunicadoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Colacion
        fields = ['id', 'fecha_colacion', 'turno', 'descripcion']

class ComunicadoListSerializer(serializers.ModelSerializer):
    colaciones = ColacionComunicadoSerializer(many=True, read_only=True)

    class Meta:
        model = Comunicado
        fields = ['id', 'foto', 'fecha_expiracion', 'estado_comunicado','estado', 'descripcion', 'colaciones']
class ComunicadoCreateUpdateSerializer(serializers.ModelSerializer):

    # Recibe un archivo, no una cadena de texto.
    foto = serializers.ImageField(write_only=True)

    colaciones = serializers.PrimaryKeyRelatedField(
        queryset=Colacion.objects.filter(estado='ACTIVO'),
        many=True
    )

    class Meta:
        model = Comunicado
        fields = [
            'foto',
            'fecha_expiracion',
            'descripcion',
            'colaciones'
        ]

    def create(self, validated_data):

        foto_archivo = validated_data.pop('foto')
        colaciones = validated_data.pop('colaciones')

        filename = None

        try:
            # 1. Guardar la imagen físicamente.
            filename = FileService.save_image(
                foto_archivo,
                'comunicados'
            )

            # 2. Crear comunicado y relaciones en una transacción.
            with transaction.atomic():

                comunicado = Comunicado.objects.create(
                    foto=filename,
                    **validated_data
                )

                for colacion in colaciones:
                    ComunicadoColacion.objects.create(
                        comunicado=comunicado,
                        colacion=colacion,
                        usuario_creacion=validated_data.get(
                            'usuario_creacion'
                        ),
                        usuario_modificacion=validated_data.get(
                            'usuario_modificacion'
                        ),
                        estado=validated_data.get('estado'),
                        transaccion=validated_data.get('transaccion')
                    )

            return comunicado

        except ValueError as error:
            raise serializers.ValidationError({
                'foto': str(error)
            })

        except Exception:
            # Si falla la operación en la BD, eliminar la imagen.
            if filename:
                try:
                    FileService.delete_image(
                        filename,
                        'comunicados'
                    )
                except OSError:
                    pass

            raise

    def update(self, instance, validated_data):

        foto_archivo = validated_data.pop('foto', None)
        colaciones = validated_data.pop('colaciones', None)

        usuario_modificacion = validated_data.pop(
            'usuario_modificacion',
            None
        )

        transaccion = validated_data.pop(
            'transaccion',
            None
        )

        foto_anterior = instance.foto
        nuevo_filename = None

        # Si se envía una nueva foto, guardarla físicamente.
        if foto_archivo:
            try:
                nuevo_filename = FileService.save_image(
                    foto_archivo,
                    'comunicados'
                )
            except ValueError as error:
                raise serializers.ValidationError({
                    'foto': str(error)
                })

        try:
            with transaction.atomic():

                # Actualizar los campos recibidos.
                for campo, valor in validated_data.items():
                    setattr(instance, campo, valor)

                if nuevo_filename:
                    instance.foto = nuevo_filename

                if usuario_modificacion:
                    instance.usuario_modificacion = usuario_modificacion

                if transaccion:
                    instance.transaccion = transaccion

                instance.save()

                # Actualizar las colaciones solamente si fueron enviadas.
                if colaciones is not None:

                    instance.colaciones.clear()

                    for colacion in colaciones:
                        ComunicadoColacion.objects.create(
                            comunicado=instance,
                            colacion=colacion,
                            usuario_creacion=usuario_modificacion,
                            usuario_modificacion=usuario_modificacion,
                            estado='ACTIVO',
                            transaccion='CREACION'
                        )

        except Exception:
            if nuevo_filename:
                try:
                    FileService.delete_image(
                        nuevo_filename,
                        'comunicados'
                    )
                except OSError:
                    pass

            raise

        # Eliminar la foto anterior después de confirmar la actualización.
        if nuevo_filename and foto_anterior:
            try:
                FileService.delete_image(
                    foto_anterior,
                    'comunicados'
                )
            except OSError:
                pass

        return instance



class PersonaAsistenciaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Persona
        fields = ['id', 'nombres', 'primer_apellido', 'segundo_apellido', 'nro_documento', 'celular']


class GradoAsistenciaSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradoAcademico
        fields = ['id', 'grado_academico']


class ProgramaAsistenciaSerializer(serializers.ModelSerializer):
    grado = GradoAsistenciaSerializer(
        source='grado_academico',
        read_only=True
    )

    class Meta:
        model = Programa
        fields = ['id', 'nombre_programa', 'grado',]


class TituladoAsistenciaSerializer(serializers.ModelSerializer):
    persona = PersonaAsistenciaSerializer(
        read_only=True
    )

    programa = ProgramaAsistenciaSerializer(
        read_only=True
    )

    class Meta:
        model = Titulado
        fields = ['id', 'grado_posgraduante', 'persona', 'programa',]


class AsignacionButacaAsistenciaSerializer(serializers.ModelSerializer):
    butaca = ButacaListSerializer(
        read_only=True
    )

    titulado = TituladoAsistenciaSerializer(
        read_only=True
    )

    colacion = ColacionListSerializer(
        read_only=True
    )

    class Meta:
        model = AsignacionButaca
        fields = ['id','colacion', 'butaca', 'titulado',]


class AsistenciaListSerializer(serializers.ModelSerializer):
    asignacion_butaca = AsignacionButacaAsistenciaSerializer(
        read_only=True
    )

    class Meta:
        model = Asistencia
        fields = ['id', 'asistencia', 'asignacion_butaca',]

class AsistenciaSerializer(serializers.ModelSerializer):

    ci = serializers.CharField(
        write_only=True,
        required=True
    )

    class Meta:
        model = Asistencia
        fields = ['ci']

class AsistenciaUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Asistencia
        fields = ['asistencia']

class AsistenciaRetrieveSerializer(serializers.ModelSerializer):

    class Meta:
        model = Asistencia
        fields = ['asistencia']

# =====================================================================================
    
class AsignacionButacaListSerializer(serializers.ModelSerializer):
    colacion = ColacionListSerializer(read_only=True)
    
    persona = PersonaAsistenciaSerializer(
        source='titulado.persona',
        read_only=True
    )

    programa = ProgramaAsistenciaSerializer(
        source='titulado.programa',
        read_only=True
    )

    butaca = ButacaListSerializer(read_only=True)

    class Meta:
        model = AsignacionButaca
        fields = [
            'id',
            'colacion',
            'titulado',
            'butaca',
            'persona',
            'programa',
        ]

class AsignacionButacaCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AsignacionButaca
        fields = ['colacion','titulado','butaca']

class AsignacionAutomaticaButacaSerializer(serializers.ModelSerializer):
    class Meta:
        model = AsignacionButaca
        fields = ['colacion']