import logging
import random
import string

from apps.core.seguridad import hashear_contrasena
from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ModelViewSet

from apps.autorizacion.models import UsuarioRol
from apps.core.mixins import RespuestaEstandarMixin
from apps.core.pagination import PaginacionEstandar
from apps.core.permissions import EsAdministrador
from apps.usuarios.models import Cuenta

from rest_framework.decorators import action
from rest_framework import status
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes
from django.db.models import Q, Prefetch
from apps.ceremonia.models import AsignacionButaca

import secrets
from apps.mensajeria.services import enviar_email

from .models import (
    GradoAcademico,
    Mencion,
    Persona,
    Programa,
    ProgramaMencion,
    Titulado,
)

from .serializers import (
    BusquedaPersonaSerializer,
    EstudianteUpdateSerializer,
    GradoAcademicoCreateUpdateSerializer,
    GradoAcademicoListSerializer,
    GradoAcademicoProgramaListSerializer,
    MencionSerializer,
    PerfilPersonaUpdateSerializer,
    PersonaBusquedaResultadoSerializer,
    PersonaCreateSerializer,
    PersonaListSerializer,
    ProgramaCreateUpdateSerializer,
    ProgramaListSerializer,
)

logger = logging.getLogger(__name__)


# ==========================================================================================
# UTILIDADES
# ==========================================================================================

def _entero(valor, defecto, minimo=0):
    """Convierte a int sin lanzar error (evita 500 por ?limite=abc)."""
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return defecto

    return max(numero, minimo)


def generar_codigo_serie():
    letra = random.choice(string.ascii_uppercase)
    numero = random.randint(100, 999)
    return f'{letra}{numero}'


def generar_nro_titulo():
    anio = timezone.now().year
    secuencia = random.randint(1000, 9999)
    return f'TIT-{anio}-{secuencia}'


class CambioEstadoMixin:
    def _cambiar_estado(self, request, estado, transaccion, mensaje):
        objeto = self.get_object()

        objeto.estado = estado
        objeto.usuario_modificacion = request.user
        objeto.transaccion = transaccion
        objeto.save()

        return self._wrap(
            self.get_serializer(objeto).data,
            mensaje,
            status_code=status.HTTP_200_OK
        )


# ==========================================================================================
# PERSONAS
# ==========================================================================================

class PersonaRespuestaMixin:

    def _wrap(self, datos, mensaje, status_code=200):
        return Response({
            'Status': status_code,
            'Message': mensaje,
            'Data': datos
        }, status=status_code)

    def _wrap_error(self, mensaje, errores=None, status_code=400):
        return Response({
            'Status': status_code,
            'Message': mensaje,
            'Data': None,
            'Errores': errores
        }, status=status_code)


class PersonaViewSet(PersonaRespuestaMixin, GenericViewSet):

    queryset = Persona.objects.all()
    permission_classes = [EsAdministrador]

    CAMPOS_ORDEN = {
        'nroDocumento': 'nro_documento',
        'nombres': 'nombres',
        'usuario': 'cuenta__nombre_usuario',
        'estado': 'cuenta__estado',
        'celular': 'celular',
    }

    # --------------------------------------------------------------------------------------
    # PERMISOS
    # --------------------------------------------------------------------------------------

    def get_permissions(self):
        # Cada usuario debe poder editar SU propio perfil, no solo el admin.
        if self.action == 'actualizar_perfil':
            return [IsAuthenticated()]

        return super().get_permissions()

    # --------------------------------------------------------------------------------------
    # SERIALIZERS
    # --------------------------------------------------------------------------------------

    def get_serializer_class(self):

        if self.action == 'busqueda':
            return BusquedaPersonaSerializer

        if self.action == 'create':
            return PersonaCreateSerializer

        if self.action == 'partial_update':
            return EstudianteUpdateSerializer

        if self.action == 'actualizar_perfil':
            return PerfilPersonaUpdateSerializer

        return PersonaListSerializer

    # --------------------------------------------------------------------------------------
    # QUERYSET
    # --------------------------------------------------------------------------------------

    def get_queryset(self):
        return Persona.objects.select_related(
            'cuenta'
        ).prefetch_related(
            'cuenta__roles__rol',
            'titulados__programa__grado_academico',
            'titulados__mencion'
        )

    # --------------------------------------------------------------------------------------
    # LISTAR PERSONAS
    # --------------------------------------------------------------------------------------

    
    @extend_schema(
        summary='API para obtener el listado de personas',
        tags=['Personas'],
    )
    def list(self, request, *args, **kwargs):

        # Parámetros de paginación
        pagina = _entero(
            request.query_params.get('pagina'),
            1,
            minimo=1
        )

        limite = _entero(
            request.query_params.get('limite'),
            10,
            minimo=1
        )

        # Compatibilidad con el parámetro anterior "saltar"
        if 'saltar' in request.query_params:
            saltar = _entero(
                request.query_params.get('saltar'),
                0
            )
        else:
            saltar = (pagina - 1) * limite

        # Parámetro de búsqueda
        buscar = (
            request.query_params.get('buscar')
            or request.query_params.get('filtro')
            or ''
        ).strip()

        orden = request.query_params.get('orden')
        sentido = request.query_params.get('sentido', 'ASC').upper()

        # Obtener personas y excluir administradores
        queryset = self.get_queryset().exclude(
            cuenta__roles__rol__rol='ADMINISTRADOR'
        )

        # BÚSQUEDA GLOBAL
        if buscar:
            queryset = queryset.filter(
                Q(nro_documento__icontains=buscar) |
                Q(nombres__icontains=buscar) |
                Q(primer_apellido__icontains=buscar) |
                Q(segundo_apellido__icontains=buscar) |
                Q(celular__icontains=buscar) |
                Q(cuenta__nombre_usuario__icontains=buscar) |
                Q(cuenta__estado__icontains=buscar) |
                Q(cuenta__roles__rol__rol__icontains=buscar)
            ).distinct()

        # ORDENAMIENTO
        campo = self.CAMPOS_ORDEN.get(orden)

        if campo is None:
            campo = 'cuenta__id'
            sentido = 'ASC'

        if sentido == 'DESC':
            campo = f'-{campo}'

        # Ordenamiento estable
        queryset = queryset.order_by(campo, 'id')

        # Contar después de filtrar y antes de paginar
        total = queryset.count()

        # Aplicar paginación
        queryset = queryset[saltar:saltar + limite]

        serializer = self.get_serializer(queryset, many=True)

        return self._wrap(
            {
                'total': total,
                'filas': serializer.data
            },
            'Listado obtenido correctamente',
            status_code=status.HTTP_200_OK
        )


    # --------------------------------------------------------------------------------------
    # BÚSQUEDA
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para buscar personas',
        tags=['Personas'],
        parameters=[BusquedaPersonaSerializer],
        responses=PersonaBusquedaResultadoSerializer(many=True)
    )
    @action(detail=False, methods=['get'], url_path='busqueda')
    def busqueda(self, request):

        serializer = self.get_serializer(data=request.query_params)

        if not serializer.is_valid():
            return self._wrap_error('Error de validación', serializer.errors)

        limite = serializer.validated_data['limite']
        filtro = serializer.validated_data.get('filtro')

        queryset = Persona.objects.all()

        if filtro:
            queryset = queryset.filter(
                Q(nombres__icontains=filtro) |
                Q(primer_apellido__icontains=filtro) |
                Q(segundo_apellido__icontains=filtro) |
                Q(nro_documento__icontains=filtro) |
                Q(celular__icontains=filtro)
            )

        queryset = queryset.order_by('primer_apellido', 'nombres', 'id')[:limite]

        return self._wrap(
            PersonaBusquedaResultadoSerializer(queryset, many=True).data,
            'Búsqueda realizada correctamente',
            status_code=status.HTTP_200_OK
        )

    # --------------------------------------------------------------------------------------
    # CREAR PERSONA
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para crear persona',
        tags=['Personas']
    )
    def create(self, request, *args, **kwargs):

        serializer = self.get_serializer(data=request.data)

        if not serializer.is_valid():
            return self._wrap_error('Error de validación', serializer.errors)
 
        datos = serializer.validated_data

        rol_persona = datos['id_rol']
        nombre_rol = rol_persona.rol.upper()
        usuario = request.user

        codigo = str(secrets.randbelow(900000) + 100000)

        try:
            with transaction.atomic():

                # 1. PERSONA
                persona = Persona.objects.create(
                    **datos['persona'],
                    usuario_creacion=usuario,
                    usuario_modificacion=usuario,
                    estado='ACTIVO',
                    transaccion='CREACION'
                )

                # 2. CUENTA (inactiva hasta que se active con el código)
                cuenta = Cuenta.objects.create(
                    nombre_usuario=persona.nro_documento,
                    contrasena=hashear_contrasena(
                        persona.fecha_nacimiento.strftime('%Y-%m-%d')
                    ),
                    persona=persona,
                    usuario_creacion=usuario,
                    usuario_modificacion=usuario,
                    estado='PENDIENTE',
                    transaccion='CREACION',
                    intentos=0,
                    codigo_activacion=codigo,
                    codigo_desbloqueo=None,
                    codigo_recuperacion=None,
                    codigo_transaccion=None,
                    fecha_bloqueo=None
                )

                # 3. TITULADO (solo estudiantes)
                if nombre_rol == 'ESTUDIANTE':
                    Titulado.objects.create(
                        fecha_titulacion=None,
                        grado_posgraduante='',
                        serie=generar_codigo_serie(),
                        nro_titulo=generar_nro_titulo(),
                        persona=persona,
                        programa=datos['id_programa'],
                        mencion=datos['id_mencion'],
                        usuario_creacion=usuario,
                        usuario_modificacion=usuario,
                        estado='ACTIVO',
                        transaccion='CREACION'
                    )

                # 4. USUARIO-ROL
                UsuarioRol.objects.create(
                    usuario=cuenta,
                    rol=rol_persona,
                    fecha_inicio=timezone.now().date(),
                    fecha_fin=datos.get('fecha_fin'),
                    usuario_creacion=usuario,
                    usuario_modificacion=usuario,
                    estado='ACTIVO',
                    transaccion='CREACION'
                )

        except Exception:
            logger.exception('Error al crear la persona')

            return self._wrap_error(
                'Error al crear la persona',
                {'error': 'Ocurrió un error inesperado al crear la persona'},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # 5. MENSAJE
        mensajes = {
            'ESTUDIANTE': 'Estudiante creado con éxito',
            'PERSONAL': 'Personal creado con éxito',
            'ADMINISTRADOR': 'Administrador creado con éxito',
        }

        mensaje = mensajes.get(nombre_rol, 'Persona creada con éxito')

        # 6. CORREO DE ACTIVACIÓN
        # Se envía fuera de la transacción: si algo fallara arriba, no se
        # mandaría un código de una cuenta que fue revertida.
        try:
            enviar_email(
                destinatario=persona.correo_electronico,
                asunto='Activá tu cuenta',
                contenido_html=(
                    f'<p>Tu código de activación es: '
                    f'<strong>{codigo}</strong></p>'
                ),
            )
        except Exception:
            logger.exception('No se pudo enviar el correo de activación')
            mensaje += ' (no se pudo enviar el correo de activación)'

        return self._wrap(
            {'id': persona.id},
            mensaje,
            status_code=status.HTTP_201_CREATED
        )

    # --------------------------------------------------------------------------------------
    # ACTUALIZAR PERSONA
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para actualizar una persona (y programa/mención si es estudiante)',
        tags=['Personas']
    )
    def partial_update(self, request, *args, **kwargs):

        persona = self.get_object()

        # Se pasa la instancia: el serializer la usa para validar duplicados
        # y la combinación programa-mención ANTES de guardar nada.
        serializer = self.get_serializer(
            persona,
            data=request.data,
            partial=True
        )

        if not serializer.is_valid():
            return self._wrap_error('Error de validación', serializer.errors)

        datos = serializer.validated_data

        try:
            with transaction.atomic():

                # 1. DATOS DE LA PERSONA
                for campo, valor in datos.get('persona', {}).items():
                    setattr(persona, campo, valor)

                persona.usuario_modificacion = request.user
                persona.transaccion = 'MODIFICACION'
                persona.save()

                # 2. SI ES ESTUDIANTE, ACTUALIZAR TITULADO
                actualiza_academico = (
                    'id_programa' in datos or 'id_mencion' in datos
                )

                if actualiza_academico:

                    es_estudiante = UsuarioRol.objects.filter(
                        usuario__persona=persona,
                        estado='ACTIVO',
                        rol__rol__iexact='ESTUDIANTE'
                    ).exists()

                    titulado = persona.titulados.first()

                    if es_estudiante and titulado:

                        if 'id_programa' in datos:
                            titulado.programa = datos['id_programa']

                        if 'id_mencion' in datos:
                            titulado.mencion = datos['id_mencion']

                        titulado.usuario_modificacion = request.user
                        titulado.transaccion = 'MODIFICACION'
                        titulado.save()

        except Exception:
            logger.exception('Error al actualizar la persona')

            return self._wrap_error(
                'Error al actualizar la persona',
                {'error': 'Ocurrió un error inesperado al actualizar la persona'},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return self._wrap(
            {'id': persona.id},
            'Persona actualizada correctamente',
            status_code=status.HTTP_200_OK
        )

    # --------------------------------------------------------------------------------------
    # ACTUALIZAR PERFIL
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para actualizar perfil de persona',
        tags=['Personas'],
        request=PerfilPersonaUpdateSerializer
    )
    @action(detail=False, methods=['patch'], url_path='actualizar-perfil')
    def actualizar_perfil(self, request, *args, **kwargs):

        cuenta = request.user

        if cuenta.estado == 'INACTIVO':
            return self._wrap_error(
                'Usuario con el estado inactivo',
                {'estado': 'El usuario se encuentra inactivo'},
                status_code=status.HTTP_412_PRECONDITION_FAILED
            )

        # get_serializer incluye el request en el contexto, que el
        # serializer necesita para validar correo / usuario duplicados.
        serializer = self.get_serializer(data=request.data)

        if not serializer.is_valid():
            return self._wrap_error('Error de validación', serializer.errors)

        datos = serializer.validated_data

        try:
            with transaction.atomic():

                persona = cuenta.persona

                for campo in (
                    'nombres', 'primer_apellido', 'segundo_apellido',
                    'celular', 'correo_electronico',
                    'nro_documento', 'observacion'
                ):
                    if campo in datos:
                        setattr(persona, campo, datos[campo])

                persona.usuario_modificacion = cuenta
                persona.transaccion = 'MODIFICACION'
                persona.save()

                if 'usuario' in datos:
                    cuenta.nombre_usuario = datos['usuario']

                cuenta.usuario_modificacion = cuenta
                cuenta.transaccion = 'MODIFICACION'
                cuenta.save()

        except Exception:
            logger.exception('Error al actualizar el perfil')

            return self._wrap_error(
                'Error al actualizar el perfil',
                {'error': 'Ocurrió un error inesperado al actualizar el perfil'},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return self._wrap(
            {'id': persona.id},
            'Perfil actualizado correctamente'
        )

    # --------------------------------------------------------------------------------------
    # ACTIVAR / INACTIVAR USUARIO
    # --------------------------------------------------------------------------------------

    def _cambiar_estado_cuenta(self, request, id_usuario, estado,
                               mensaje_ok, mensaje_error):
        try:
            cuenta = Cuenta.objects.get(id=id_usuario)

            cuenta.estado = estado
            cuenta.usuario_modificacion = request.user
            cuenta.transaccion = 'MODIFICACION'
            cuenta.save()

            return self._wrap({'id': cuenta.id}, mensaje_ok)

        except Cuenta.DoesNotExist:
            return self._wrap_error(
                'Usuario no encontrado',
                {'id_usuario': 'El usuario no existe'},
                status_code=status.HTTP_404_NOT_FOUND
            )

        except Exception:
            logger.exception(mensaje_error)

            return self._wrap_error(
                mensaje_error,
                {'id_usuario': 'Identificador de usuario inválido o error inesperado'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

    @extend_schema(summary='API para activar usuario', tags=['Personas'])
    @action(
        detail=False,
        methods=['patch'],
        url_path=r'activar/(?P<id_usuario>[^/.]+)'
    )
    def activar(self, request, id_usuario=None):
        return self._cambiar_estado_cuenta(
            request, id_usuario, 'ACTIVO',
            'Usuario activado correctamente',
            'Error al activar el usuario'
        )

    @extend_schema(summary='API para inactivar usuario', tags=['Personas'])
    @action(
        detail=False,
        methods=['patch'],
        url_path=r'inactivar/(?P<id_usuario>[^/.]+)'
    )
    def inactivar(self, request, id_usuario=None):
        return self._cambiar_estado_cuenta(
            request, id_usuario, 'INACTIVO',
            'Usuario inactivado correctamente',
            'Error al inactivar el usuario'
        )

    # --------------------------------------------------------------------------------------
    # RESTAURAR CONTRASEÑA
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API para restaurar contraseña de usuario',
        tags=['Personas']
    )
    @action(
        detail=False,
        methods=['patch'],
        url_path=r'restaurar-contrasena/(?P<id_usuario>[^/.]+)'
    )
    def restaurar_contrasena(self, request, id_usuario=None):

        try:
            cuenta = Cuenta.objects.select_related('persona').get(id=id_usuario)

            if not cuenta.persona:
                return self._wrap_error(
                    'La cuenta no tiene una persona asociada',
                    {'persona': 'La cuenta no tiene una persona asociada'},
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            if not cuenta.persona.fecha_nacimiento:
                return self._wrap_error(
                    'La persona no tiene fecha de nacimiento',
                    {'fecha_nacimiento': 'La fecha de nacimiento es necesaria'},
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            cuenta.contrasena = hashear_contrasena(
                cuenta.persona.fecha_nacimiento.strftime('%Y-%m-%d')
            )
            cuenta.intentos = 0
            cuenta.fecha_bloqueo = None
            cuenta.usuario_modificacion = request.user
            cuenta.transaccion = 'MODIFICACION'
            cuenta.save()

            return self._wrap(
                {'id': cuenta.id},
                'Contraseña restaurada correctamente'
            )

        except Cuenta.DoesNotExist:
            return self._wrap_error(
                'Usuario no encontrado',
                {'id_usuario': 'El usuario no existe'},
                status_code=status.HTTP_404_NOT_FOUND
            )

        except Exception:
            logger.exception('Error al restaurar la contraseña')

            return self._wrap_error(
                'Error al restaurar la contraseña',
                {'id_usuario': 'Identificador de usuario inválido o error inesperado'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

    # --------------------------------------------------------------------------------------
    # OBTENER PERSONA POR ID
    # --------------------------------------------------------------------------------------

    @extend_schema(
        summary='API que obtiene una persona por ID',
        tags=['Personas']
    )
    def retrieve(self, request, *args, **kwargs):
        persona = self.get_object()

        return self._wrap(
            self.get_serializer(persona).data,
            'Persona obtenida correctamente'
        )
    
    # LISTAR TITULADOS DE UNA PERSONA QUE NO ESTE ASIGNADO A BUTACA
    @extend_schema(
        summary='Listar personas con titulados disponibles para asignación',
        tags=['Personas'],
        parameters=[
            OpenApiParameter(
                name='id_colacion',
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=True,
                description='UUID de la colación'
            ),
            OpenApiParameter(
                name='id_asignacion',
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=False,
                description='UUID de la asignación actual (para edición)'
            ),
        ]
    )
    @action(
        detail=False,
        methods=['get'],
        url_path='disponibles'
    )
    def disponibles(self, request):

        id_colacion = request.query_params.get('id_colacion')
        id_asignacion = request.query_params.get('id_asignacion')

        # 1. Validar colación
        if not id_colacion:
            return self._wrap_error(
                'Debe proporcionar el ID de la colación',
                {'id_colacion': 'Este parámetro es obligatorio'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 2. Obtener asignaciones activas de la colación
        asignaciones = AsignacionButaca.objects.filter(
            colacion_id=id_colacion,
            estado='ACTIVO'
        )

        # 3. Excluir asignación actual al editar
        if id_asignacion:
            asignaciones = asignaciones.exclude(
                id=id_asignacion
            )

        # 4. Obtener titulados ocupados
        titulados_ocupados = asignaciones.values_list(
            'titulado_id',
            flat=True
        )

        # 5. Obtener personas cuyos titulados no estén asignados
        personas = Persona.objects.filter(
            titulados__isnull=False
        ).exclude(
            titulados__id__in=titulados_ocupados
        ).distinct().order_by(
            'primer_apellido',
            'nombres'
        )

        # 6. Serializar personas
        serializer = PersonaListSerializer(
            personas,
            many=True
        )

        return self._wrap(
            serializer.data,
            'Personas disponibles obtenidas correctamente',
            status_code=status.HTTP_200_OK
        )


# ==========================================================================================
# GRADOS ACADÉMICOS
# ==========================================================================================

class GradoAcademicoViewSet(CambioEstadoMixin, RespuestaEstandarMixin, ModelViewSet):
    queryset = GradoAcademico.objects.prefetch_related('programas').order_by('id')
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_serializer_class(self):
        if self.action == 'grado_programa':
            return GradoAcademicoProgramaListSerializer
        if self.action in ['create', 'partial_update']:
            return GradoAcademicoCreateUpdateSerializer
        return GradoAcademicoListSerializer

    # El detalle no se documenta en Swagger
    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(summary='API para obtener listado de los grados académicos', tags=['Grados'])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(
        summary='API para obtener el listado de los programas relacionados a los grados',
        tags=['Grados']
    )
    @action(detail=False, methods=['get'], url_path='lista-grado')
    def grado_programa(self, request):
        serializer = self.get_serializer(self.get_queryset(), many=True)

        return self._wrap(
            serializer.data,
            'Listado obtenido correctamente',
            status_code=status.HTTP_200_OK
        )

    # Las validaciones de nombre / jerarquía duplicados viven ahora en
    # GradoAcademicoCreateUpdateSerializer (y excluyen el propio registro
    # al editar, cosa que antes impedía guardar sin cambiar el nombre).
    @extend_schema(summary='API para crear un nuevo grado académico', tags=['Grados'])
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @extend_schema(summary='API que actualiza el grado académico existente', tags=['Grados'])
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary='Activar un Grado Académico', tags=['Grados'])
    @action(detail=True, methods=['patch'], url_path='activar')
    def activar(self, request, pk=None):
        return self._cambiar_estado(
            request, 'ACTIVO', 'ACTIVACION',
            'Grado activado correctamente'
        )

    @extend_schema(summary='Desactivar un Grado académico', tags=['Grados'])
    @action(detail=True, methods=['patch'], url_path='desactivar')
    def desactivar(self, request, pk=None):
        return self._cambiar_estado(
            request, 'INACTIVO', 'DESACTIVACION',
            'Grado académico desactivado correctamente'
        )


# ==========================================================================================
# PROGRAMAS
# ==========================================================================================

class ProgramaViewSet(CambioEstadoMixin, RespuestaEstandarMixin, ModelViewSet):
    # Las menciones de un programa salen de la tabla intermedia ProgramaMencion.
    queryset = (
        Programa.objects
        .select_related('grado_academico')
        .prefetch_related(
            Prefetch(
                'programamencion_set',
                queryset=ProgramaMencion.objects.select_related('mencion')
            )
        )
        .order_by('id')
    )
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_serializer_class(self):
        if self.action in ['create', 'partial_update']:
            return ProgramaCreateUpdateSerializer
        return ProgramaListSerializer

    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(
        summary='API para obtener el listado de los programas con grado y menciones',
        tags=['Programas']
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    # El nombre duplicado se valida en el serializer (antes se buscaba el
    # campo "nombre_program", con typo, por lo que nunca validaba nada).
    @extend_schema(
        summary='API para crear un nuevo programa (opcionalmente con sus menciones)',
        tags=['Programas']
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @extend_schema(
        summary='API para actualizar un programa existente (y sus menciones)',
        tags=['Programas']
    )
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary='Activar un Programa', tags=['Programas'])
    @action(detail=True, methods=['patch'], url_path='activar')
    def activar(self, request, pk=None):
        return self._cambiar_estado(
            request, 'ACTIVO', 'ACTIVACION',
            'Programa activado correctamente'
        )

    @extend_schema(summary='Desactivar un Programa', tags=['Programas'])
    @action(detail=True, methods=['patch'], url_path='desactivar')
    def desactivar(self, request, pk=None):
        return self._cambiar_estado(
            request, 'INACTIVO', 'DESACTIVACION',
            'Programa desactivado correctamente'
        )

    # Nuevo embudo para obtener programas activos con sus menciones activas, para
    # que el front pueda mostrar solo opciones válidas al crear un titulado.
    def get_queryset(self):
        queryset = (
            Programa.objects
            .select_related('grado_academico')
            .prefetch_related(
                Prefetch(
                    'programamencion_set',
                    queryset=ProgramaMencion.objects.select_related('mencion')
                )
            )
            .order_by('id')
        )

        buscar = self.request.query_params.get('buscar', '').strip()

        if buscar:
            queryset = queryset.filter(
                Q(nombre_programa__icontains=buscar) |
                Q(grado_academico__grado_academico__icontains=buscar) |
                Q(programamencion__mencion__mencion__icontains=buscar)
            ).distinct()

        return queryset

# ==========================================================================================
# MENCIONES
# ==========================================================================================

class MencionViewSet(CambioEstadoMixin, RespuestaEstandarMixin, ModelViewSet):
    queryset = Mencion.objects.all().order_by('id')
    serializer_class = MencionSerializer
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(summary='API para obtener el listado de menciones', tags=['Menciones'])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(summary='API para crear una nueva mención', tags=['Menciones'])
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @extend_schema(summary='API para actualizar una mención existente', tags=['Menciones'])
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary='Activar una Mención', tags=['Menciones'])
    @action(detail=True, methods=['patch'], url_path='activar')
    def activar(self, request, pk=None):
        return self._cambiar_estado(
            request, 'ACTIVO', 'ACTIVACION',
            'Mención activada correctamente'
        )

    @extend_schema(summary='Desactivar una Mención', tags=['Menciones'])
    @action(detail=True, methods=['patch'], url_path='desactivar')
    def desactivar(self, request, pk=None):
        return self._cambiar_estado(
            request, 'INACTIVO', 'DESACTIVACION',
            'Mención desactivada correctamente'
        )
    
    def get_queryset(self):
        queryset = Mencion.objects.all()

        buscar = self.request.query_params.get('buscar', '').strip()

        if buscar:
            queryset = queryset.filter(
                Q(mencion__icontains=buscar)
            )

        return queryset.order_by('id')