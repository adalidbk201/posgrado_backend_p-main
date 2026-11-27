from rest_framework_simplejwt.authentication import JWTAuthentication 
from rest_framework_simplejwt.exceptions import AuthenticationFailed
from apps.usuarios.models import Cuenta

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class CuentaJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = 'apps.autenticacion.authentication.CuentaJWTAuthentication'
    name = 'Bearer'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'http',
            'scheme': 'bearer',
            'bearerFormat': 'JWT',
        }

class CuentaJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        usuario_id = validated_token.get('usuario_id')
        if usuario_id is None:
            raise AuthenticationFailed('Token inválido: falta usuario_id')

        try:
            return Cuenta.objects.get(id=usuario_id)
        except Cuenta.DoesNotExist:
            raise AuthenticationFailed('Usuario no encontrado')
