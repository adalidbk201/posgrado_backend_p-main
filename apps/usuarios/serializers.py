from rest_framework import serializers
from apps.autorizacion.models import UsuarioRol
from .models import Cuenta

from apps.core.constants import CAMPOS_AUDITORIA

import bcrypt
# LISTAR DATOS COMPLETOS DEL PERFIL DEL USUARIO
from apps.ceremonia.serializers import (
    ButacaListSerializer,
    ColacionListSerializer
)
from apps.ceremonia.models import AsignacionButaca, Asistencia
from apps.academico.models import Titulado
from apps.academico.models import Persona

class AsistenciaPerfilSerializer(serializers.ModelSerializer):
    class Meta:
        model = Asistencia
        fields = [
            'id',
            'fecha_registro',
            'asistencia',
            'observacion',
        ]

class AsignacionPerfilSerializer(serializers.ModelSerializer):
    butaca = ButacaListSerializer(read_only=True)
    colacion = ColacionListSerializer(read_only=True)

    asistencias = AsistenciaPerfilSerializer(
        many=True,
        read_only=True,
        source='asistencia'
    )

    class Meta:
        model = AsignacionButaca
        fields = [
            'id',
            'colacion',
            'butaca',
            'asistencias',
        ]

class TituladoPerfilSerializer(serializers.ModelSerializer):
    asignaciones = serializers.SerializerMethodField()

    class Meta:
        model = Titulado
        fields = [
            'id',
            'fecha_titulacion',
            'grado_posgraduante',
            'serie',
            'nro_titulo',
            'asignaciones',
        ]

    def get_asignaciones(self, obj):
        asignaciones = AsignacionButaca.objects.filter(
            titulado=obj
        ).prefetch_related(
            'asistencia'
        ).select_related(
            'colacion',
            'butaca',
        )

        return AsignacionPerfilSerializer(
            asignaciones,
            many=True
        ).data

class PersonaPerfilSerializer(serializers.ModelSerializer):
    titulado = serializers.SerializerMethodField()

    class Meta:
        model = Persona
        fields = [
            'id',
            'nombres',
            'primer_apellido',
            'segundo_apellido',
            'nro_documento',
            'genero',
            'expedido',
            'fecha_nacimiento',
            'observacion',
            'celular',
            'titulado',
        ]

    def get_titulado(self, obj):
        titulado = obj.titulados.first()

        if not titulado:
            return None

        return TituladoPerfilSerializer(titulado).data

class RolPerfilSerializer(serializers.ModelSerializer):

    idRol = serializers.IntegerField(source='rol.id')
    rol = serializers.CharField(source='rol.rol')
    nombre = serializers.CharField(source='rol.nombre')
    descripcion = serializers.CharField(source='rol.descripcion')

    class Meta:
        model = UsuarioRol
        fields = [
            'idRol',
            'rol',
            'nombre',
            'descripcion',
        ]


class UsuarioSerializer(serializers.ModelSerializer):

    correo_electronico = serializers.EmailField(
        source='persona.correo_electronico',
        read_only=True
    )

    persona = PersonaPerfilSerializer(
        read_only=True
    )

    roles = RolPerfilSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Cuenta
        fields = [
            'nombre_usuario',
            'correo_electronico',
            'url_foto',
            'persona',
            'id',
            'fecha_creacion',
            'fecha_modificacion',
            'roles',
        ]
        read_only_fields = CAMPOS_AUDITORIA


class UsuarioCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Cuenta
        fields = '__all__'
        read_only_fields = [
            'codigo_desbloqueo',
            'codigo_recuperacion',
            'codigo_transaccion',
            'codigo_activacion',
            'fecha_bloqueo',
            'id',
            'fecha_creacion',
            'fecha_modificacion',
            'usuario_creacion',
            'usuario_modificacion',
            'estado',
            'transaccion',
            'intentos',
        ]

    def create(self, validated_data):
        contrasena_plana = validated_data.pop('contrasena')

        hash_generado = bcrypt.hashpw(
            contrasena_plana.encode('utf-8'),
            bcrypt.gensalt()
        )

        validated_data['contrasena'] = hash_generado.decode('utf-8')

        return super().create(validated_data)


class UsuarioDesbloqueoSerializer(serializers.ModelSerializer):

    class Meta:
        model = Cuenta
        fields = ['codigo_desbloqueo']


class RecuperarCuentaSerializer(serializers.Serializer):

    correo_electronico = serializers.EmailField()


class ValidarRecuperarSerializer(serializers.Serializer):

    codigo = serializers.CharField()


class NuevaContrasenaSerializer(serializers.Serializer):

    codigo = serializers.CharField()

    contrasena_nueva = serializers.CharField(
        write_only=True,
        min_length=8
    )


class ActivarCuentaSerializer(serializers.Serializer):

    codigo = serializers.CharField()


class ActualizarContrasenaSerializer(serializers.Serializer):

    contrasena_actual = serializers.CharField(
        write_only=True
    )

    contrasena_nueva = serializers.CharField(
        write_only=True,
        min_length=8
    )


class RestaurarContrasenaSerializer(serializers.Serializer):
    pass









