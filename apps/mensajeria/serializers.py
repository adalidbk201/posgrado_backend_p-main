from rest_framework import serializers


class EnviarCodigoSerializer(serializers.Serializer):
    numero_documento = serializers.CharField(max_length=10)
    celular = serializers.CharField(max_length=10)


class VerificarCodigoSerializer(serializers.Serializer):
    codigo_verificacion = serializers.CharField()


class ValidarCiSerializer(serializers.Serializer):
    numero_documento = serializers.CharField(max_length=10)