from rest_framework import serializers
from .models import Rol, Modulo, UsuarioRol
from apps.core.constants import CAMPOS_AUDITORIA, CAMPOS_OCULTOS_AUDITORIA

# =================================================================================

class RolListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rol
        fields = ['id', 'rol', 'nombre', 'descripcion', 'estado']

class RolListAllSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rol
        fields = ['id', 'rol', 'nombre', 'descripcion', 'fecha_creacion', 'estado']

class RolCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rol
        fields = ['rol', 'nombre', 'descripcion']


class ModuloListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Modulo
        fields = ['estado', 'fecha_creacion', 'id', 'label', 'url', 'nombre', 'propiedades', 'modulo']


# class SubmoduloListSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Modulo
#         fields = [
#             'id',
#             'label',
#             'url',
#             'nombre',
#             'propiedades',
#             'estado'
#         ]


# class ModuloSubmoduloSerializer(serializers.ModelSerializer):

#     modulos = SubmoduloListSerializer(many=True)

#     class Meta:
#         model = Modulo
#         fields = [
#             'id',
#             'label',
#             'url',
#             'nombre',
#             'propiedades',
#             'estado',
#             'modulos'
#         ]

class PropiedadesModuloSerializer(serializers.Serializer):
    icono = serializers.CharField(required=False, allow_null=True)
    descripcion = serializers.CharField(required=False, allow_null=True)
    orden = serializers.IntegerField(min_value=0, required=False)


class ModuloCreateUpdateSerializer(serializers.ModelSerializer):
    propiedades = PropiedadesModuloSerializer()

    class Meta:
        model = Modulo
        fields = [
            'label',
            'url',
            'nombre',
            'propiedades',
            'estado',
        ]
        read_only_fields = CAMPOS_AUDITORIA

class ModuloRespuestaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Modulo
        fields ='__all__'


# =================================================================================

class CambioRolSerializer(serializers.Serializer):
    id_rol = serializers.IntegerField()
