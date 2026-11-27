from rest_framework import serializers

class LoginSerializer(serializers.Serializer):
    usuario = serializers.CharField()
    contrasena = serializers.CharField(write_only=True)

class ActivarCuentaSerializer(serializers.Serializer):
    nombre_usuario = serializers.CharField()
    codigo = serializers.CharField()