from django.db import transaction
from rest_framework import serializers

from apps.autorizacion.models import Rol
from apps.usuarios.models import Cuenta

from .models import (
    Programa,
    Persona,
    GradoAcademico,
    Mencion,
    ProgramaMencion
)

ESTADO_ACTIVO = 'ACTIVO'
ESTADO_INACTIVO = 'INACTIVO'


def existe_duplicado(modelo, instancia=None, **filtros):
    """
    Verifica si ya existe un registro con los filtros dados,
    excluyendo la instancia que se está editando (si la hay).
    """
    queryset = modelo.objects.filter(**filtros)

    if instancia is not None:
        queryset = queryset.exclude(pk=instancia.pk)

    return queryset.exists()


# ==============================================================================================
# MENCIÓN
# ==============================================================================================

class MencionResumenSerializer(serializers.ModelSerializer):

    class Meta:
        model = Mencion
        fields = ['id', 'mencion']
        read_only_fields = ['id', 'mencion']


class MencionSerializer(serializers.ModelSerializer):

    class Meta:
        model = Mencion
        fields = ['id', 'mencion', 'estado']
        read_only_fields = ['id', 'estado']
        extra_kwargs = {
            'mencion': {'validators': []}
        }

    def validate_mencion(self, value):
        if existe_duplicado(Mencion, self.instance, mencion__iexact=value):
            raise serializers.ValidationError(
                'Ya existe una mención con este nombre.'
            )
        return value


# ==============================================================================================
# GRADO ACADÉMICO
# ==============================================================================================

class GradoAcademicoListSerializer(serializers.ModelSerializer):

    class Meta:
        model = GradoAcademico
        fields = ['estado', 'id', 'grado_academico', 'jerarquia']
        read_only_fields = ['estado', 'id', 'grado_academico', 'jerarquia']


class GradoAcademicoProgramaListSerializer(serializers.ModelSerializer):
    # Solo lectura: devuelve los ids de los programas del grado.
    programa = serializers.PrimaryKeyRelatedField(
        source='programas',
        many=True,
        read_only=True
    )

    class Meta:
        model = GradoAcademico
        fields = ['estado', 'id', 'grado_academico', 'jerarquia', 'programa']
        read_only_fields = fields


class GradoAcademicoCreateUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = GradoAcademico
        fields = ['grado_academico', 'jerarquia']
        extra_kwargs = {
            'grado_academico': {'validators': []}
        }

    def validate_grado_academico(self, value):
        if existe_duplicado(
            GradoAcademico, self.instance, grado_academico__iexact=value
        ):
            raise serializers.ValidationError(
                'Ya existe un Grado con este nombre'
            )
        return value

    def validate_jerarquia(self, value):
        if existe_duplicado(GradoAcademico, self.instance, jerarquia=value):
            raise serializers.ValidationError(
                'Ya existe un Grado con esta jerarquía'
            )
        return value


# ==============================================================================================
# PROGRAMA
# ==============================================================================================

class ProgramaListSerializer(serializers.ModelSerializer):
    grado = GradoAcademicoListSerializer(
        source='grado_academico',
        read_only=True
    )

    # Programa NO tiene un campo "mencion": las menciones se obtienen
    # a través de la tabla intermedia ProgramaMencion.
    menciones = serializers.SerializerMethodField()

    class Meta:
        model = Programa
        fields = ['estado', 'id', 'nombre_programa', 'grado', 'menciones']
        read_only_fields = fields

    def get_menciones(self, obj):
        # .all() aprovecha el prefetch hecho en el ViewSet (sin N+1).
        menciones = [
            relacion.mencion
            for relacion in obj.programamencion_set.all()
            if relacion.estado == ESTADO_ACTIVO
        ]

        return MencionResumenSerializer(menciones, many=True).data


class ProgramaCreateUpdateSerializer(serializers.ModelSerializer):

    grado_academico = serializers.PrimaryKeyRelatedField(
        queryset=GradoAcademico.objects.filter(estado=ESTADO_ACTIVO)
    )

    # Opcional. Si se envía en un PATCH, la lista REEMPLAZA a las menciones
    # actuales del programa (las que no estén en la lista se desactivan).
    menciones = serializers.PrimaryKeyRelatedField(
        queryset=Mencion.objects.filter(estado=ESTADO_ACTIVO),
        many=True,
        required=False,
        write_only=True
    )

    class Meta:
        model = Programa
        fields = ['nombre_programa', 'grado_academico', 'menciones']

    def validate_nombre_programa(self, value):
        if existe_duplicado(
            Programa, self.instance, nombre_programa__iexact=value
        ):
            raise serializers.ValidationError(
                'Ya existe un programa con ese nombre'
            )
        return value

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    @transaction.atomic
    def create(self, validated_data):
        menciones = validated_data.pop('menciones', [])
        programa = super().create(validated_data)
        self._sincronizar_menciones(programa, menciones)
        return programa

    @transaction.atomic
    def update(self, instance, validated_data):
        menciones = validated_data.pop('menciones', None)
        programa = super().update(instance, validated_data)

        if menciones is not None:
            self._sincronizar_menciones(programa, menciones)

        return programa

    def _sincronizar_menciones(self, programa, menciones):
        request = self.context.get('request')
        usuario = request.user if request else None

        ids_deseados = {mencion.pk for mencion in menciones}

        existentes = {
            relacion.mencion_id: relacion
            for relacion in ProgramaMencion.objects.filter(programa=programa)
        }

        # Crear o reactivar
        for mencion in menciones:
            relacion = existentes.get(mencion.pk)

            if relacion is None:
                ProgramaMencion.objects.create(
                    programa=programa,
                    mencion=mencion,
                    usuario_creacion=usuario,
                    usuario_modificacion=usuario,
                    estado=ESTADO_ACTIVO,
                    transaccion='CREACION'
                )

            elif relacion.estado != ESTADO_ACTIVO:
                relacion.estado = ESTADO_ACTIVO
                relacion.usuario_modificacion = usuario
                relacion.transaccion = 'ACTIVACION'
                relacion.save()

        # Desactivar las que ya no están en la lista
        for mencion_id, relacion in existentes.items():
            if mencion_id not in ids_deseados and relacion.estado == ESTADO_ACTIVO:
                relacion.estado = ESTADO_INACTIVO
                relacion.usuario_modificacion = usuario
                relacion.transaccion = 'DESACTIVACION'
                relacion.save()


# ==============================================================================================
# PERSONA - DATOS BÁSICOS
# ==============================================================================================

class PersonaDatosSerializer(serializers.ModelSerializer):

    correo_electronico = serializers.EmailField(
        required=True
    )

    class Meta:
        model = Persona
        fields = [
            'pais_documento', 'nro_documento', 'nombres',
            'primer_apellido', 'segundo_apellido', 'expedido', 'genero',
            'celular', 'observacion', 'fecha_nacimiento',
            'correo_electronico'
        ]
        extra_kwargs = {
            # La fecha de nacimiento es la contraseña inicial: obligatoria.
            'fecha_nacimiento': {'required': True, 'allow_null': False},
        }
        # Se quita el UniqueTogetherValidator automático (mensaje en inglés)
        # y se valida manualmente en validate().
        validators = []

    def validate(self, attrs):
        if Persona.objects.filter(
            nro_documento=attrs['nro_documento'],
            pais_documento=attrs.get('pais_documento')
        ).exists():
            raise serializers.ValidationError({
                'nro_documento':
                    'Ya existe una persona con este número de documento.'
            })

        return attrs


# ==============================================================================================
# PERSONA - LISTADO
# ==============================================================================================

class PersonaListSerializer(serializers.ModelSerializer):
    usuario_id = serializers.UUIDField(source='cuenta.id', read_only=True)
    usuario = serializers.CharField(source='cuenta.nombre_usuario', read_only=True)
    correo_electronico = serializers.EmailField(read_only=True)
    estado = serializers.CharField(source='cuenta.estado', read_only=True)
    fecha_creacion = serializers.DateTimeField(source='cuenta.fecha_creacion', read_only=True)
    roles = serializers.SerializerMethodField()
    titulado = serializers.SerializerMethodField()

    class Meta:
        model = Persona
        fields = [
            'usuario_id', 'usuario', 'correo_electronico', 'estado',
            'fecha_creacion', 'roles', 'id', 'nombres', 'primer_apellido',
            'segundo_apellido', 'nro_documento', 'genero', 'expedido','fecha_nacimiento',  
            'observacion',
            'celular', 'titulado',
        ]
        read_only_fields = fields

    def get_roles(self, obj):
        cuenta = getattr(obj, 'cuenta', None)

        if cuenta is None:
            return []

        return [
            {
                'id': usuario_rol.rol.id,
                'rol': usuario_rol.rol.rol,
                'nombre': usuario_rol.rol.nombre,
            }
            for usuario_rol in cuenta.roles.all()
            if usuario_rol.rol.estado == ESTADO_ACTIVO
        ]

    def get_titulado(self, obj):
        # Se usa .all() y no .first() para aprovechar el prefetch
        # (.first() lanzaría una consulta nueva por cada persona).
        titulados = list(obj.titulados.all())

        if not titulados:
            return None

        titulado = titulados[0]

        return {
            'id': titulado.id,
            'fecha_titulacion': titulado.fecha_titulacion,
            'grado_posgraduante': titulado.grado_posgraduante,
            'serie': titulado.serie,
            'nro_titulo': titulado.nro_titulo,

            'mencion': {
                'id': titulado.mencion.id,
                'mencion': titulado.mencion.mencion
            },

            'programa': {
                'id': titulado.programa.id,
                'nombre_programa': titulado.programa.nombre_programa
            },

            'grado': {
                'id': titulado.programa.grado_academico.id,
                'grado_academico':
                    titulado.programa.grado_academico.grado_academico
            },
        }


# ==============================================================================================
# PERSONA - RESULTADO DE BÚSQUEDA
# ==============================================================================================

class PersonaBusquedaResultadoSerializer(serializers.ModelSerializer):

    class Meta:
        model = Persona
        fields = [
            'id', 'nombres', 'primer_apellido', 'segundo_apellido',
            'nro_documento', 'genero', 'expedido', 'celular'
        ]
        read_only_fields = fields


# ==============================================================================================
# CREAR PERSONA
# ==============================================================================================

class PersonaCreateSerializer(serializers.Serializer):

    persona = PersonaDatosSerializer()

    id_rol = serializers.PrimaryKeyRelatedField(
        queryset=Rol.objects.all()
    )

    fecha_fin = serializers.DateField(
        required=False,
        allow_null=True
    )

    # Datos académicos: solo obligatorios para ESTUDIANTE
    id_programa = serializers.PrimaryKeyRelatedField(
        queryset=Programa.objects.all(),
        required=False,
        allow_null=True
    )

    id_mencion = serializers.PrimaryKeyRelatedField(
        queryset=Mencion.objects.all(),
        required=False,
        allow_null=True
    )

    def validate(self, attrs):
        rol = attrs['id_rol']

        if rol.estado != ESTADO_ACTIVO:
            raise serializers.ValidationError({
                'id_rol': 'El rol seleccionado no está activo.'
            })

        # El nombre de usuario de la cuenta será el nro. de documento.
        nro_documento = attrs['persona']['nro_documento']

        if Cuenta.objects.filter(nombre_usuario=nro_documento).exists():
            raise serializers.ValidationError({
                'persona': {
                    'nro_documento':
                        'Ya existe un usuario con este número de documento.'
                }
            })

        programa = attrs.get('id_programa')
        mencion = attrs.get('id_mencion')

        if rol.rol.upper() == 'ESTUDIANTE':

            if not programa:
                raise serializers.ValidationError({
                    'id_programa':
                        'El programa es obligatorio para un estudiante.'
                })

            if not mencion:
                raise serializers.ValidationError({
                    'id_mencion':
                        'La mención es obligatoria para un estudiante.'
                })

            if not ProgramaMencion.objects.filter(
                programa=programa,
                mencion=mencion,
                estado=ESTADO_ACTIVO
            ).exists():
                raise serializers.ValidationError({
                    'id_mencion':
                        'La mención no pertenece al programa seleccionado.'
                })

        else:
            # Los demás roles no llevan datos académicos
            attrs['id_programa'] = None
            attrs['id_mencion'] = None

        return attrs


# ==============================================================================================
# ACTUALIZAR PERSONA
# ==============================================================================================

class PersonaUpdateSerializer(serializers.ModelSerializer):

    correo_electronico = serializers.EmailField(
        required=False,
        allow_null=True,
        allow_blank=True
    )

    class Meta:
        model = Persona
        fields = [
            'nro_documento',
            'nombres',
            'primer_apellido',
            'segundo_apellido',
            'celular',
            'observacion',
            'fecha_nacimiento',
            'correo_electronico'
        ]
        extra_kwargs = {
            'nro_documento': {'required': False},
            'nombres': {'required': True},
            'primer_apellido': {'required': True},
            'segundo_apellido': {'required': False},
            'celular': {'required': False},
            'observacion': {'required': False},
            'fecha_nacimiento': {'required': False},
        }


# ==============================================================================================
# ACTUALIZAR ESTUDIANTE
# ==============================================================================================

class EstudianteUpdateSerializer(serializers.Serializer):
    """
    Uso: EstudianteUpdateSerializer(persona, data=..., partial=True)
    (self.instance es la Persona que se está editando).
    """

    persona = PersonaUpdateSerializer(required=False)

    # Opcional: si se envía debe coincidir con el grado del programa.
    id_grado = serializers.PrimaryKeyRelatedField(
        queryset=GradoAcademico.objects.all(),
        required=False
    )

    id_programa = serializers.PrimaryKeyRelatedField(
        queryset=Programa.objects.all(),
        required=False
    )

    id_mencion = serializers.PrimaryKeyRelatedField(
        queryset=Mencion.objects.all(),
        required=False
    )

    def validate(self, attrs):
        persona = self.instance

        # --------------------------------------------------------------
        # Documento duplicado
        # --------------------------------------------------------------
        nro_documento = attrs.get('persona', {}).get('nro_documento')

        if nro_documento and persona is not None:
            if existe_duplicado(
                Persona,
                persona,
                nro_documento=nro_documento,
                pais_documento=persona.pais_documento
            ):
                raise serializers.ValidationError({
                    'persona': {
                        'nro_documento':
                            'Ya existe una persona con este número de documento.'
                    }
                })

        # --------------------------------------------------------------
        # Programa / Mención / Grado
        # --------------------------------------------------------------
        if any(c in attrs for c in ('id_programa', 'id_mencion', 'id_grado')):

            titulados = list(persona.titulados.all()) if persona else []
            titulado = titulados[0] if titulados else None

            programa = attrs.get('id_programa') or (
                titulado.programa if titulado else None
            )
            mencion = attrs.get('id_mencion') or (
                titulado.mencion if titulado else None
            )

            if 'id_grado' in attrs and programa:
                if programa.grado_academico_id != attrs['id_grado'].pk:
                    raise serializers.ValidationError({
                        'id_programa':
                            'El programa no pertenece al grado seleccionado.'
                    })

            if programa and mencion:
                if not ProgramaMencion.objects.filter(
                    programa=programa,
                    mencion=mencion,
                    estado=ESTADO_ACTIVO
                ).exists():
                    raise serializers.ValidationError({
                        'id_mencion':
                            'La mención no pertenece al programa seleccionado.'
                    })

        return attrs


# ==============================================================================================
# ACTUALIZAR PERFIL
# ==============================================================================================

class PerfilPersonaUpdateSerializer(serializers.Serializer):
    usuario = serializers.CharField(required=False)
    nro_documento = serializers.CharField(required=False)
    nombres = serializers.CharField()
    primer_apellido = serializers.CharField()
    segundo_apellido = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    celular = serializers.CharField()
    observacion = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    correo_electronico = serializers.EmailField()

    def validate(self, attrs):
        # Requiere context={'request': request} (get_serializer lo incluye).
        cuenta = self.context['request'].user
        persona = cuenta.persona

        if existe_duplicado(
            Persona, persona, correo_electronico=attrs['correo_electronico']
        ):
            raise serializers.ValidationError({
                'correo_electronico':
                    'El correo electrónico ya está registrado'
            })

        if 'usuario' in attrs and existe_duplicado(
            Cuenta, cuenta, nombre_usuario=attrs['usuario']
        ):
            raise serializers.ValidationError({
                'usuario': 'El nombre de usuario ya está en uso'
            })

        if 'nro_documento' in attrs and existe_duplicado(
            Persona,
            persona,
            nro_documento=attrs['nro_documento'],
            pais_documento=persona.pais_documento
        ):
            raise serializers.ValidationError({
                'nro_documento':
                    'Ya existe una persona con este número de documento.'
            })

        return attrs


# ==============================================================================================
# BÚSQUEDA
# ==============================================================================================

class BusquedaPersonaSerializer(serializers.Serializer):
    limite = serializers.IntegerField(min_value=1, max_value=100, default=10)
    filtro = serializers.CharField(required=False, allow_blank=True)