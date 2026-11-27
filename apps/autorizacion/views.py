from .serializers import RolListSerializer, RolCreateUpdateSerializer, ModuloListSerializer, ModuloCreateUpdateSerializer, ModuloRespuestaSerializer, CambioRolSerializer, RolListAllSerializer
# from .serializers import ModuloSubmoduloSerializer
from .models import UsuarioRol, Rol, Modulo
from apps.core.mixins import RespuestaEstandarMixin
from apps.core.pagination import PaginacionEstandar
from rest_framework.viewsets import ModelViewSet
from apps.core.permissions import EsAdministrador

from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes
from rest_framework.decorators import action
from rest_framework import status

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

# ============================================================================================0

class RolViewSet(RespuestaEstandarMixin, ModelViewSet):

    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    
    def get_queryset(self):
        if self.action == 'list':
            return Rol.objects.filter(estado='ACTIVO')
        if self.action == 'obtener_personal':
            return Rol.objects.filter(rol='ADMINISTRADOR')
        if self.action == 'obtener_cliente':
            return Rol.objects.filter(rol='PERSONA')
        return Rol.objects.all()

    def get_serializer_class(self):
        if self.action in ['list', 'activar', 'desactivar']:
            return RolListSerializer
        if self.action in ['create', 'partial_update']:
            return RolCreateUpdateSerializer
        if self.action in ['listar_todos', 'obtener_personal', 'obtener_cliente']:
            return RolListAllSerializer
        return RolListSerializer


    @extend_schema(summary='Obtener listado de los Roles', tags=['Roles'],)
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
    
    @extend_schema(summary='API para obtener el listado de todos lo roles (incluido inactivos)', tags=['Roles'])
    @action(detail=False, methods=['get'], url_path='todos')
    def listar_todos(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(summary='API para obtener los roles definidos para personal', tags=['Roles'])
    @action(detail=False, methods=['get'], url_path='personal')
    def obtener_personal(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(summary='API para obtener los roles definidos para cliente', tags=['Roles'])
    @action(detail=False, methods=['get'], url_path='cliente')
    def obtener_cliente(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(summary='API para crear un Rol', tags=['Roles'],)
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @extend_schema(summary='API para actualizar un Rol', tags=['Roles'],)
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary='Activar un Rol', tags=['Roles'],)
    @action(detail=True, methods=['patch'], url_path='activar')
    def activar(self, request, pk=None):
        rol = self.get_object()

        rol.estado = 'ACTIVO'
        rol.usuario_modificacion = request.user
        rol.transaccion = 'ACTIVACION'

        rol.save(update_fields=['estado', 'usuario_modificacion', 'transaccion'])

        return self._wrap(
            self.get_serializer(rol).data,
            'Rol activado correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(summary='Desactivar un Rol', tags=['Roles'],)
    @action(detail=True, methods=['patch'], url_path='desactivar')
    def desactivar(self, request, pk=None):
        rol = self.get_object()

        rol.estado = 'INACTIVO'
        rol.usuario_modificacion = request.user
        rol.transaccion = 'DESACTIVACION'

        rol.save(update_fields=[
            'estado',
            'usuario_modificacion',
            'transaccion'
        ])

        return self._wrap(
            self.get_serializer(rol).data,
            'Rol desactivado correctamente',
            status_code=status.HTTP_200_OK
        )
    
    
class ModuloViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = Modulo.objects.all()
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        if self.action == 'list':
            return Modulo.objects.filter(estado='ACTIVO')
        # if self.action == 'modulo_submodulo':
        #     return Modulo.objects.filter(modulo = None, estado = 'ACTIVO')
        return Modulo.objects.all()

    def get_serializer_class(self):
        if self.action == 'list':
            return ModuloListSerializer
        if self.action in ['create', 'partial_update']:
            return ModuloCreateUpdateSerializer
        # if self.action == 'modulo_submodulo':
        #     return ModuloSubmoduloSerializer
        return ModuloListSerializer

    
    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(summary='API pra obtener el listado de Módulos', tags=['Módulos'])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
    
    # @extend_schema(summary='API para obtener el listado de los módulos y sus submódulos', tags=['Módulos'])
    # @action(detail=False, methods=['get'], url_path='todos')
    # def modulo_submodulo(self, request, *args, **kwargs):
    #     return super().list(request, *args, **kwargs)

    @extend_schema(summary='API para crear un Módulo', tags=['Módulos'])
    def create(self, request, *args, **kwargs):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        self.perform_create(serializer)

        modulo = serializer.instance

        respuesta = ModuloRespuestaSerializer(modulo)

        return self._wrap(
            respuesta.data,
            'Módulo creado correctamente',
            status_code=status.HTTP_201_CREATED
        )

    @extend_schema(summary='API para eliminar un Módulo', tags=['Módulos'])
    def destroy(self, request, *args, **kwargs):
        modulo = self.get_object()
        modulo.delete()

        return self._wrap(
            None,
            'Módulo eliminado correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(summary='API para actualizar Módulo', tags=['Módulos'])
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary='Activar un Módulo', tags=['Módulos'],)
    @action(detail=True, methods=['patch'], url_path='activar')
    def activar(self, request, pk=None):
        modulo = self.get_object()

        modulo.estado = 'ACTIVO'
        modulo.usuario_modificacion = request.user
        modulo.transaccion = 'ACTIVACION'

        modulo.save(update_fields=['estado', 'usuario_modificacion', 'transaccion'])

        return self._wrap(
            self.get_serializer(modulo).data,
            'Módulo activado correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(summary='Desactivar un Módulo', tags=['Módulos'],)
    @action(detail=True, methods=['patch'], url_path='desactivar')
    def desactivar(self, request, pk=None):
        modulo = self.get_object()

        modulo.estado = 'INACTIVO'
        modulo.usuario_modificacion = request.user
        modulo.transaccion = 'DESACTIVACION'

        modulo.save(update_fields=[
            'estado',
            'usuario_modificacion',
            'transaccion'
        ])

        return self._wrap(
            self.get_serializer(modulo).data,
            'Módulo desactivado correctamente',
            status_code=status.HTTP_200_OK
        )

# ============================================================================================0

class CambiarRolView(RespuestaEstandarMixin, APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(request=CambioRolSerializer, responses={200: None}, summary='API para cambiar de rol', tags=['Autenticación'],)
    def patch(self, request):

        serializer = CambioRolSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        id_rol = serializer.validated_data['id_rol']

        hoy = timezone.now().date()

        usuario_rol = request.user.roles.filter(
            rol_id=id_rol,
            estado='ACTIVO',
            fecha_inicio__lte=hoy,
            fecha_fin__gte=hoy,
        ).select_related('rol').first()

        if not usuario_rol:
            return self._wrap_error(
                'El usuario no tiene asignado este rol o el rol no está vigente',
                {},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        refresh = RefreshToken()
        refresh['usuario_id'] = str(request.user.id)
        access = refresh.access_token

        access['usuario'] = request.user.nombre_usuario
        access['rol'] = usuario_rol.rol.rol
        access['idRol'] = usuario_rol.rol.id

        datos = {
            'access': str(access),
            'usuario': request.user.nombre_usuario,
            'idRol': usuario_rol.rol.id,
            'rol': usuario_rol.rol.rol,
        }

        response = self._wrap(
            datos,
            'Rol cambiado correctamente',
            status_code=status.HTTP_200_OK
        )

        response.set_cookie(
            key='refresh_token',
            value=str(refresh),
            httponly=True,
            secure=False,
            samesite='Lax',
            max_age=7 * 24 * 60 * 60,
        )

        return response
