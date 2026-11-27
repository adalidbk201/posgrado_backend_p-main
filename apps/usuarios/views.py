# Flujo de recuperación de contraseña:
#   1. recuperar           -> el usuario da su correo y recibe un codigo_recuperacion
#   2. validar-recuperar   -> manda ese código y recibe un codigo_transaccion
#   3. nueva-contrasena    -> usa el codigo_transaccion para fijar la contraseña
#
# La ACTIVACIÓN de cuenta vive en ActivarCuentaView (apps.autenticacion),
# que limita los intentos. Aquí ya no existe esa acción.

import logging
import secrets

from django.db import transaction
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet

from apps.core.pagination import PaginacionEstandar
from apps.core.permissions import EsAdministrador, EsAdministradorOPropiaCuenta
from apps.core.seguridad import hashear_contrasena, verificar_contrasena
from apps.mensajeria.services import enviar_email

from .models import Cuenta

from .serializers import (
    ActualizarContrasenaSerializer,
    NuevaContrasenaSerializer,
    RecuperarCuentaSerializer,
    RestaurarContrasenaSerializer,
    UsuarioDesbloqueoSerializer,
    UsuarioSerializer,
    ValidarRecuperarSerializer,
)

logger = logging.getLogger(__name__)

MENSAJE_RECUPERAR = 'Si el correo está registrado, recibirás un código de recuperación'


class RespuestaEstandarMixin:

    def _wrap(self, datos, mensaje, status_code=200):
        cuerpo = {
            'Status': status_code,
            'Message': mensaje,
            'Data': datos
        }
        return Response(cuerpo, status=status_code)

    def _wrap_error(self, mensaje, errores, status_code=400):
        cuerpo = {
            'Status': status_code,
            'Message': mensaje,
            'Data': None,
            'Errores': errores
        }
        return Response(cuerpo, status=status_code)


class PerfilView(RespuestaEstandarMixin, APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary='API que obtiene el perfil de usuario',
        tags=['Usuarios'],
    )
    def get(self, request):
        serializer = UsuarioSerializer(request.user)
        return self._wrap(
            serializer.data,
            'Perfil obtenido correctamente'
        )


class UsuarioViewSet(RespuestaEstandarMixin, GenericViewSet):
    queryset = Cuenta.objects.all()
    pagination_class = PaginacionEstandar

    ACCIONES_PUBLICAS = (
        'recuperar',
        'validar_recuperar',
        'nueva_contrasena',
        'desbloquear',
    )

    ACCIONES_ADMIN = (
        'restaurar_contrasena',
        'reenviar_activacion',
    )

    # --------------------------------------------------------------------------------------
    # SERIALIZERS Y PERMISOS
    # --------------------------------------------------------------------------------------

    def get_serializer_class(self):
        if self.action == 'desbloquear':
            return UsuarioDesbloqueoSerializer
        if self.action == 'recuperar':
            return RecuperarCuentaSerializer
        if self.action == 'validar_recuperar':
            return ValidarRecuperarSerializer
        if self.action == 'nueva_contrasena':
            return NuevaContrasenaSerializer
        if self.action == 'actualizar_contrasena':
            return ActualizarContrasenaSerializer
        if self.action == 'restaurar_contrasena':
            return RestaurarContrasenaSerializer
        return UsuarioSerializer

    def get_permissions(self):

        if self.action in self.ACCIONES_PUBLICAS:
            return [AllowAny()]

        if self.action in self.ACCIONES_ADMIN:
            return [EsAdministrador()]

        # Solo opera sobre request.user: basta con estar autenticado
        if self.action == 'actualizar_contrasena':
            return [IsAuthenticated()]

        return [EsAdministradorOPropiaCuenta()]

    # --------------------------------------------------------------------------------------
    # DESBLOQUEAR CUENTA
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para desbloquear cuenta',
        tags=['Usuarios'],
        parameters=[
            OpenApiParameter(
                name='id',
                type=str,
                location=OpenApiParameter.QUERY,
                description='Código de desbloqueo recibido por correo',
                required=True
            )
        ]
    )
    @action(
        detail=False,
        methods=['post'],
        url_path='cuenta/desbloqueo'
    )
    def desbloquear(self, request, *args, **kwargs):

        codigo = request.query_params.get('id')

        # Sin esta validación, filter(codigo_desbloqueo=None) coincidiría
        # con TODAS las cuentas que no tienen código (IS NULL).
        usuario = (
            Cuenta.objects.filter(codigo_desbloqueo=codigo).first()
            if codigo else None
        )

        if not usuario:
            return self._wrap_error(
                'Código de desbloqueo inválido',
                {'codigo': 'Código de desbloqueo inválido'},
                status_code=status.HTTP_404_NOT_FOUND
            )

        if usuario.fecha_bloqueo is None:
            return self._wrap(
                {
                    'codigo': codigo,
                    'mensaje': 'La cuenta no está bloqueada'
                },
                'La cuenta no está bloqueada',
                status_code=status.HTTP_200_OK
            )

        usuario.fecha_bloqueo = None
        usuario.intentos = 0
        usuario.codigo_desbloqueo = None

        usuario.save(
            update_fields=[
                'fecha_bloqueo',
                'intentos',
                'codigo_desbloqueo'
            ]
        )

        return self._wrap(
            {'codigo': codigo},
            'La cuenta fue desbloqueada',
            status_code=status.HTTP_200_OK
        )

    # --------------------------------------------------------------------------------------
    # RECUPERACIÓN - PASO 1: SOLICITAR CÓDIGO
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para recuperar una cuenta',
        tags=['Usuarios'],
        request=RecuperarCuentaSerializer
    )
    @action(
        detail=False,
        methods=['post'],
        url_path='recuperar'
    )
    def recuperar(self, request, *args, **kwargs):
        serializer = RecuperarCuentaSerializer(data=request.data)

        if not serializer.is_valid():
            return self._wrap_error(
                'Error de validación',
                serializer.errors
            )

        correo = serializer.validated_data['correo_electronico']

        # Las cuentas INACTIVAS (desactivadas por el admin) no pueden recuperarse.
        usuario = Cuenta.objects.filter(
            persona__correo_electronico=correo,
            estado__in=['ACTIVO', 'PENDIENTE']
        ).select_related('persona').first()

        if usuario:
            codigo = secrets.token_urlsafe(32)
            usuario.codigo_recuperacion = codigo
            usuario.save(update_fields=['codigo_recuperacion'])

            try:
                enviar_email(
                    destinatario=usuario.persona.correo_electronico,
                    asunto='Recuperación de cuenta',
                    contenido_html=(
                        '<p>Para recuperar tu cuenta utiliza '
                        'el siguiente código:</p>'
                        f'<p><strong>{codigo}</strong></p>'
                    )
                )
            except Exception:
                logger.exception('No se pudo enviar el correo de recuperación')

        # Misma respuesta exista o no el correo: no se revela quién tiene cuenta.
        return self._wrap(None, MENSAJE_RECUPERAR)

    # --------------------------------------------------------------------------------------
    # RECUPERACIÓN - PASO 2: VALIDAR CÓDIGO
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para validar recuperación de una cuenta',
        tags=['Usuarios'],
        request=ValidarRecuperarSerializer
    )
    @action(
        detail=False,
        methods=['post'],
        url_path='validar-recuperar'
    )
    def validar_recuperar(self, request, *args, **kwargs):
        serializer = ValidarRecuperarSerializer(data=request.data)

        if not serializer.is_valid():
            return self._wrap_error(
                'Error de validación',
                serializer.errors
            )

        codigo = serializer.validated_data['codigo']

        usuario = Cuenta.objects.filter(
            codigo_recuperacion=codigo,
            estado__in=['ACTIVO', 'PENDIENTE']
        ).first()

        if not usuario:
            return self._wrap_error(
                'Usuario inválido',
                {'codigo': 'El código de recuperación no es válido'},
                status_code=status.HTTP_412_PRECONDITION_FAILED
            )

        codigo_transaccion = secrets.token_urlsafe(32)

        usuario.codigo_transaccion = codigo_transaccion
        # El código de recuperación es de un solo uso
        usuario.codigo_recuperacion = None

        usuario.save(
            update_fields=['codigo_transaccion', 'codigo_recuperacion']
        )

        return self._wrap(
            {'codigo': codigo_transaccion},
            'Operación realizada correctamente'
        )

    # --------------------------------------------------------------------------------------
    # RECUPERACIÓN - PASO 3: NUEVA CONTRASEÑA
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para establecer una nueva contraseña',
        tags=['Usuarios'],
        request=NuevaContrasenaSerializer
    )
    @action(
        detail=False,
        methods=['patch'],
        url_path='cuenta/nueva-contrasena'
    )
    def nueva_contrasena(self, request, *args, **kwargs):
        serializer = NuevaContrasenaSerializer(data=request.data)

        if not serializer.is_valid():
            return self._wrap_error(
                'Error de validación',
                serializer.errors
            )

        codigo = serializer.validated_data['codigo']
        contrasena_nueva = serializer.validated_data['contrasena_nueva']

        usuario = Cuenta.objects.filter(codigo_transaccion=codigo).first()

        if not usuario:
            return self._wrap_error(
                'Usuario inválido',
                {'codigo': 'El código de transacción no es válido'},
                status_code=status.HTTP_412_PRECONDITION_FAILED
            )

        # Una cuenta desactivada por el administrador no se reactiva sola
        if usuario.estado == 'INACTIVO':
            return self._wrap_error(
                'La cuenta no está activa',
                {'estado': 'La cuenta se encuentra inactiva'},
                status_code=status.HTTP_403_FORBIDDEN
            )

        # No se toca 'estado': una cuenta PENDIENTE sigue necesitando
        # su código de activación.
        usuario.contrasena = hashear_contrasena(contrasena_nueva)
        usuario.fecha_bloqueo = None
        usuario.intentos = 0
        usuario.codigo_desbloqueo = None
        usuario.codigo_transaccion = None
        usuario.codigo_recuperacion = None

        usuario.save(
            update_fields=[
                'contrasena',
                'fecha_bloqueo',
                'intentos',
                'codigo_desbloqueo',
                'codigo_transaccion',
                'codigo_recuperacion',
            ]
        )

        return self._wrap(
            {'id': usuario.id},
            'Contraseña actualizada correctamente'
        )

    # --------------------------------------------------------------------------------------
    # ACTUALIZAR CONTRASEÑA (usuario autenticado)
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para actualizar contraseña',
        tags=['Usuarios'],
        request=ActualizarContrasenaSerializer
    )
    @action(
        detail=False,
        methods=['patch'],
        url_path='cuenta/contrasena'
    )
    def actualizar_contrasena(self, request, *args, **kwargs):

        serializer = ActualizarContrasenaSerializer(data=request.data)

        if not serializer.is_valid():
            return self._wrap_error(
                'Error de validación',
                serializer.errors
            )

        usuario = request.user

        contrasena_actual = serializer.validated_data['contrasena_actual']
        contrasena_nueva = serializer.validated_data['contrasena_nueva']

        if not verificar_contrasena(contrasena_actual, usuario.contrasena):
            return self._wrap_error(
                'La contraseña actual es incorrecta',
                {'contrasena_actual': 'La contraseña actual no coincide'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        if contrasena_actual == contrasena_nueva:
            return self._wrap_error(
                'La contraseña nueva debe ser distinta a la actual',
                {
                    'contrasena_nueva':
                    'La contraseña nueva no puede ser igual a la actual'
                },
                status_code=status.HTTP_400_BAD_REQUEST
            )

        usuario.contrasena = hashear_contrasena(contrasena_nueva)
        usuario.usuario_modificacion = request.user
        usuario.transaccion = 'MODIFICACION'

        usuario.save()

        return self._wrap(
            {
                'id': str(usuario.id),
                'estado': usuario.estado
            },
            'Contraseña actualizada correctamente'
        )

    # --------------------------------------------------------------------------------------
    # RESTAURAR CONTRASEÑA (administrador)
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para restaurar contraseña',
        tags=['Usuarios']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='restauracion'
    )
    def restaurar_contrasena(self, request, *args, **kwargs):

        usuario = self.get_object()

        if usuario.id == request.user.id:
            return self._wrap_error(
                'No puede restaurar su propia contraseña',
                {
                    'id':
                    'No puede realizar esta acción '
                    'sobre su propia cuenta'
                },
                status_code=status.HTTP_400_BAD_REQUEST
            )

        if usuario.estado not in ['ACTIVO', 'PENDIENTE']:
            return self._wrap_error(
                'La cuenta no puede ser restaurada',
                {
                    'estado':
                    'El estado de la cuenta no permite '
                    'restaurar la contraseña'
                },
                status_code=status.HTTP_400_BAD_REQUEST
            )

        correo = usuario.persona.correo_electronico

        if not correo:
            return self._wrap_error(
                'La persona no tiene correo electrónico',
                {'correo_electronico': 'No hay un correo al que enviar la contraseña'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        contrasena_temporal = secrets.token_urlsafe(8)

        try:
            # Si el correo falla se revierte el cambio: así nunca queda una
            # contraseña nueva que nadie conoce.
            with transaction.atomic():
                usuario.contrasena = hashear_contrasena(contrasena_temporal)
                usuario.intentos = 0
                usuario.fecha_bloqueo = None
                usuario.usuario_modificacion = request.user
                usuario.transaccion = 'MODIFICACION'
                usuario.save()

                enviar_email(
                    destinatario=correo,
                    asunto='Restauración de contraseña',
                    contenido_html=(
                        f'<p>Tu contraseña temporal es: '
                        f'<strong>{contrasena_temporal}</strong></p>'
                    )
                )

        except Exception:
            logger.exception('Error al restaurar la contraseña')

            return self._wrap_error(
                'No se pudo restaurar la contraseña',
                {'error': 'No se pudo enviar el correo. No se realizó ningún cambio.'},
                status_code=status.HTTP_502_BAD_GATEWAY
            )

        return self._wrap(
            {
                'id': str(usuario.id),
                'estado': usuario.estado
            },
            'Contraseña restaurada correctamente. Revise la bandeja de entrada de su correo electrónico.'
        )

    # --------------------------------------------------------------------------------------
    # REENVIAR CÓDIGO DE ACTIVACIÓN (administrador)
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para reenviar correo de activación',
        tags=['Usuarios']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='reenviar'
    )
    def reenviar_activacion(self, request, *args, **kwargs):

        usuario = self.get_object()

        if usuario.estado != 'PENDIENTE':
            return self._wrap_error(
                'La cuenta no está pendiente de activación',
                {
                    'estado':
                    'La cuenta no se encuentra pendiente '
                    'de activación'
                },
                status_code=status.HTTP_400_BAD_REQUEST
            )

        correo = usuario.persona.correo_electronico

        if not correo:
            return self._wrap_error(
                'La persona no tiene correo electrónico',
                {'correo_electronico': 'No hay un correo al que enviar el código'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        codigo = str(secrets.randbelow(900000) + 100000)

        try:
            with transaction.atomic():
                usuario.codigo_activacion = codigo
                # Código nuevo = contador de intentos de activación en cero
                usuario.intentos = 0
                usuario.fecha_bloqueo = None
                usuario.usuario_modificacion = request.user
                usuario.transaccion = 'MODIFICACION'
                usuario.save()

                enviar_email(
                    destinatario=correo,
                    asunto='Activá tu cuenta',
                    contenido_html=(
                        f'<p>Tu nuevo código de activación es: '
                        f'<strong>{codigo}</strong></p>'
                    )
                )

        except Exception:
            logger.exception('Error al reenviar el código de activación')

            return self._wrap_error(
                'No se pudo reenviar el código',
                {'error': 'No se pudo enviar el correo. Intente nuevamente.'},
                status_code=status.HTTP_502_BAD_GATEWAY
            )

        return self._wrap(
            {
                'id': str(usuario.id),
                'estado': usuario.estado
            },
            'Correo de activación reenviado correctamente'
        )