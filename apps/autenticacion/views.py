import bcrypt
from datetime import timedelta
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from apps.usuarios.models import Cuenta
from apps.core.mixins import RespuestaEstandarMixin
from .serializers import LoginSerializer, ActivarCuentaSerializer
from rest_framework_simplejwt.tokens import RefreshToken as RefreshTokenLib
from rest_framework_simplejwt.exceptions import TokenError

from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from drf_spectacular.utils import extend_schema
from apps.core.seguridad import verificar_contrasena
from datetime import timedelta, timezone as datetime_timezone

def normalizar_fecha_bloqueo(fecha):
    if timezone.is_naive(fecha):
        fecha = fecha.replace(tzinfo=datetime_timezone.utc)

    return fecha.astimezone(datetime_timezone.utc)
    
class CsrfTokenView(RespuestaEstandarMixin, APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        get_token(request)

        return self._wrap(None, "CSRF token generado")

INTENTOS_MAXIMOS = 5
MINUTOS_BLOQUEO = 15
 

@extend_schema(
    request=LoginSerializer, 
    responses={200: None},
    summary='API para la autenticación con usuario y contraseña',
    tags=['Autenticación'])
class LoginView(RespuestaEstandarMixin, APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        usuario_input = serializer.validated_data['usuario']
        contrasena_input = serializer.validated_data['contrasena']

        try:
            usuario = Cuenta.objects.get(nombre_usuario=usuario_input)
        except Cuenta.DoesNotExist:
            return self._wrap_error('Credenciales incorrectas', {}, status_code=401)

        if usuario.fecha_bloqueo is not None:

            fecha_bloqueo = usuario.fecha_bloqueo

            # Si la fecha no tiene zona horaria, interpretarla como UTC
            if timezone.is_naive(fecha_bloqueo):
                fecha_bloqueo = fecha_bloqueo.replace(
                    tzinfo=datetime_timezone.utc
                )

            limite_desbloqueo = fecha_bloqueo + timedelta(
                minutes=MINUTOS_BLOQUEO
            )

            ahora = timezone.now()

            # Logs temporales para verificar el bloqueo
            print('Fecha bloqueo UTC:', fecha_bloqueo)
            print('Fecha bloqueo Bolivia:', timezone.localtime(fecha_bloqueo))
            print('Desbloqueo UTC:', limite_desbloqueo)
            print('Desbloqueo Bolivia:', timezone.localtime(limite_desbloqueo))
            print('Hora actual UTC:', ahora)
            print('Hora actual Bolivia:', timezone.localtime(ahora))

            if ahora < limite_desbloqueo:
                return self._wrap_error(
                    f'Cuenta bloqueada temporalmente por {MINUTOS_BLOQUEO} minutos. '
                    f'Intentá nuevamente después de ese tiempo.',
                    {},
                    status_code=429
                )

            # Los 15 minutos ya transcurrieron: desbloquear
            usuario.intentos = 0
            usuario.fecha_bloqueo = None
            usuario.save(update_fields=['intentos', 'fecha_bloqueo'])
            

        if not verificar_contrasena(contrasena_input, usuario.contrasena):
            usuario.intentos += 1
            if usuario.intentos >= INTENTOS_MAXIMOS:
                usuario.fecha_bloqueo = timezone.now()
            usuario.save()
            return self._wrap_error('Credenciales incorrectas', {}, status_code=401)
        
        if usuario.estado != 'ACTIVO':
            mensaje = (
                'Tu cuenta aún no fue activada. Revisá tu correo.'
                if usuario.estado == 'PENDIENTE'
                else 'La cuenta no está activa'
            )
            return self._wrap_error(mensaje, {}, status_code=403)

        usuario.intentos = 0
        usuario.fecha_bloqueo = None
        usuario.save()

        refresh = RefreshToken()
        refresh['usuario_id'] = str(usuario.id)

        access = refresh.access_token
        access['usuario'] = usuario.nombre_usuario
        if usuario.tiene_rol('ADMINISTRADOR'):
            access['rol'] = 'ADMINISTRADOR'
        
        datos = {
            'access': str(access),
        }

        response = self._wrap(datos, 'Login exitoso')

        response.set_cookie(
            key='refresh_token',
            value=str(refresh),
            httponly=True,
            secure=True,
            samesite='Lax',
            max_age=7 * 24 * 60 * 60,
        )

        return response

    
class RefreshTokenView(RespuestaEstandarMixin, APIView):
    permission_classes = [AllowAny]

    @extend_schema(
            summary='API que actualiza el token de acceso usndo el refresh token',
            tags=['Refresh Token'],
    )
    @method_decorator(csrf_protect)
    def post(self, request):
        refresh_input = request.COOKIES.get('refresh_token')
        if not refresh_input:
            return self._wrap_error(
                'Falta el refresh token',
                {},
                status_code=400
            )
        try:
            refresh = RefreshTokenLib(refresh_input)
            usuario_id = refresh['usuario_id']
            usuario = Cuenta.objects.get(id=usuario_id)
        except (TokenError, Cuenta.DoesNotExist, KeyError):
            return self._wrap_error(
                'Refresh token inválido o vencido',
                {},
                status_code=401
            )
        access = refresh.access_token
        access['usuario'] = usuario.nombre_usuario
        if usuario.tiene_rol('ADMINISTRADOR'):
            access['rol'] = 'ADMINISTRADOR'

        datos = {
            'access': str(access),
        }
        return self._wrap(datos, 'Token renovado')


import secrets

from django.db import transaction

INTENTOS_MAXIMOS_ACTIVACION = 5

@extend_schema(
    request=ActivarCuentaSerializer,
    responses={200: None},
    summary='API para activar cuenta',
    tags=['Usuarios']
)
class ActivarCuentaView(RespuestaEstandarMixin, APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ActivarCuentaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        nombre_usuario = serializer.validated_data['nombre_usuario']
        codigo_input = serializer.validated_data['codigo']

        mensaje_generico = 'Usuario o código de activación incorrecto'
        with transaction.atomic():
            try:
                cuenta = (
                    Cuenta.objects
                    .select_for_update()
                    .get(nombre_usuario=nombre_usuario)
                )
            except Cuenta.DoesNotExist:
                return self._wrap_error(mensaje_generico, {}, status_code=400)

            if cuenta.estado != 'PENDIENTE':
                return self._wrap_error(mensaje_generico, {}, status_code=400)

            if cuenta.fecha_bloqueo is not None:

                fecha_bloqueo = cuenta.fecha_bloqueo

                # Interpretar fechas sin zona horaria como UTC
                if timezone.is_naive(fecha_bloqueo):
                    fecha_bloqueo = fecha_bloqueo.replace(
                        tzinfo=datetime_timezone.utc
                    )

                limite = fecha_bloqueo + timedelta(
                    minutes=MINUTOS_BLOQUEO
                )

                ahora = timezone.now()

                # Registros temporales
                print('Bloqueo UTC:', fecha_bloqueo)
                print('Bloqueo Bolivia:', timezone.localtime(fecha_bloqueo))
                print('Desbloqueo Bolivia:', timezone.localtime(limite))
                print('Hora actual Bolivia:', timezone.localtime(ahora))

                if ahora < limite:
                    return self._wrap_error(
                        f'Cuenta bloqueada temporalmente. '
                        f'Podrás intentar nuevamente en {MINUTOS_BLOQUEO} minutos.',
                        {},
                        status_code=429
                    )

                # El bloqueo venció
                cuenta.intentos = 0
                cuenta.fecha_bloqueo = None

                cuenta.save(update_fields=['intentos', 'fecha_bloqueo'])

            codigo_correcto = bool(cuenta.codigo_activacion) and secrets.compare_digest(
                str(cuenta.codigo_activacion).encode('utf-8'),
                str(codigo_input).encode('utf-8')
            )

            if not codigo_correcto:
                cuenta.intentos += 1

                if cuenta.intentos >= INTENTOS_MAXIMOS_ACTIVACION:
                    cuenta.fecha_bloqueo = timezone.now()
                    cuenta.save()

                    return self._wrap_error(
                        f'Demasiados intentos fallidos. Cuenta bloqueada '
                        f'por {MINUTOS_BLOQUEO} minutos',
                        {},
                        status_code=429
                    )

                cuenta.save()
                restantes = INTENTOS_MAXIMOS_ACTIVACION - cuenta.intentos

                return self._wrap_error(
                    f'Código de activación incorrecto. '
                    f'Te quedan {restantes} intento(s)',
                    {},
                    status_code=400
                )

            # Código correcto
            cuenta.estado = 'ACTIVO'
            cuenta.codigo_activacion = None
            cuenta.intentos = 0
            cuenta.fecha_bloqueo = None
            cuenta.save()

        return self._wrap(None, 'Cuenta activada exitosamente')


class LogoutView(RespuestaEstandarMixin, APIView):
    permission_classes = [AllowAny]

    @extend_schema(
            summary='API para cerrar sesión',
            tags=['Autenticación']
    )
    @method_decorator(csrf_protect)
    def get(self, request):
        response = self._wrap(None, 'Logout exitoso')
        response.delete_cookie('refresh_token', samesite='Lax')

        return response