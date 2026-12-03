from rest_framework.viewsets import ModelViewSet, GenericViewSet
from apps.core.mixins import RespuestaEstandarMixin
from apps.core.pagination import PaginacionEstandar
from .serializers import (SalaListSerializer, AsignacionButacaListSerializer, ComunicadoCreateUpdateSerializer, 
                          AsignacionButacaCreateUpdateSerializer, ComunicadoListSerializer, AsistenciaSerializer,
                          ButacaCrearSerializer, AsistenciaListSerializer, AsignacionAutomaticaButacaSerializer,
                          SalaNivelCreateUpdateSerializer, SalaUpdateSerializer, ButacaListSerializer, 
                          NivelLIstSerializer, NivelcreateUpdateSerializer, ColacionListSerializer, 
                          ColacionCreateupdateSerializer)
from .models import Sala, Nivel, Butaca, Colacion, AsignacionButaca, Asistencia, Comunicado, ComunicadoColacion
from apps.core.permissions import EsAdministrador
from django.utils import timezone

from apps.academico.models import Programa, Titulado
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes
from rest_framework.decorators import action
from rest_framework import status
from django.db.models import Q
from django.db import transaction
from rest_framework import serializers
from .serializers import (
    AsistenciaListSerializer,
    AsistenciaUpdateSerializer,
    AsistenciaRetrieveSerializer,
)
from rest_framework.parsers import MultiPartParser, FormParser
# =====================================================================================

class SalaViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = Sala.objects.all()
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_serializer_class(self):
        if self.action == 'list':
            return SalaListSerializer
        if self.action == 'create':
            return SalaNivelCreateUpdateSerializer
        if self.action == 'partial_update':
            return SalaUpdateSerializer
        if self.action == 'actualizar_nivel':
            return NivelcreateUpdateSerializer
        return SalaListSerializer
    
    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)
    
    @extend_schema(exclude=False)
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    @extend_schema(
    summary='Eliminar físicamente una sala',
    tags=['Salas']
    )
    @action(
        detail=True,
        methods=['delete'],
        url_path='eliminar'
    )
    def eliminar(self, request, pk=None):
        sala = self.get_object()
        sala.delete()

        return self._wrap(
            None,
            'Sala eliminada correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
            summary='API para obtener el listado de las salas',
            tags=['Salas'],
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(
            summary='API para crear una nueva sala',
            tags=['Salas'],
            )
    def create(self, request, *args, **kwargs):
        existe = Sala.objects.filter(nombre_sala=request.data.get('nombre_sala')).exists()
        if existe:
            return self._wrap_error(
                'Ya existe una sala con este nombre',
                {'nombre_sala','La sala ya existe'},
                status_code=status.HTTP_400_BAD_REQUEST
           )

        if not request.data.get('niveles'):
            return self._wrap_error(
                'Debe proporcionar al menos un piso',
                {'niveles':'La sala debe tener por lo menos un nivel'},
                status_code=status.HTTP_400_BAD_REQUEST
            )        
        return super().create(request, *args, **kwargs)

    @extend_schema(
            summary='API para actualizar una sala existente',
            tags=['Salas'],
    )
    def partial_update(self, request, *args, **kwargs):
        sala =Sala.objects.filter(id=kwargs.get('pk'))
        if not sala.exists():
            return self._wrap_error(
                'Sala no encontrada',
                {'id':'No existe sala con este id'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        existe = Sala.objects.filter(nombre_sala=request.data.get('nombre_sala')).exists()
        if existe:
            return self._wrap_error(
                'Ya existe una sala con este nombre',
                {'nombre_sala','La sala ya existe'},
                status_code=status.HTTP_400_BAD_REQUEST
           )
        return super().partial_update(request, *args, **kwargs)


    @extend_schema(
                summary='Activar una Sala',
                tags=['Salas'],
            )
    @action(
        detail=True,
        methods=['patch'],
        url_path='activar'
    )
    def activar(self, request, pk=None):
        sala = self.get_object()

        sala.estado = 'ACTIVO'
        sala.usuario_modificacion = request.user
        sala.transaccion = 'ACTIVACION'

        sala.save(update_fields=[
            'estado',
            'usuario_modificacion',
            'transaccion'
        ])

        return self._wrap(
            self.get_serializer(sala).data,
            'Sala activada correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='Desactivar una sala',
        tags=['Salas'],
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='desactivar'
    )
    def desactivar(self, request, pk=None):
        sala = self.get_object()

        sala.estado = 'INACTIVO'
        sala.usuario_modificacion = request.user
        sala.transaccion = 'DESACTIVACION'

        sala.save(update_fields=[
            'estado',
            'usuario_modificacion',
            'transaccion'
        ])

        return self._wrap(
            self.get_serializer(sala).data,
            'Sala desactivado correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='API para obtener los niveles de una sala',
        tags=['Salas'],
    )
    @action(
        detail=True,
        methods=['get'],
        url_path='niveles'
    )
    def niveles_sala (self, request, *args, **kwargs):
        niveles = Nivel.objects.filter(sala_id=kwargs.get('pk'))
        serializer = NivelLIstSerializer(niveles, many=True)
        return self._wrap(
            serializer.data,
            'Registros obtenidos correctamente'
        )
    
    @extend_schema(
        summary='API para eliminar todos los niveles y butacas de una sala (resetear)',
        tags=['Salas'],
    )
    @action(
        detail=True,
        methods=['delete'],
        url_path='resetear'
    )
    def resetear (self, request, *args, **kwargs):
        id_sala = kwargs.get('pk')
        niveles = Nivel.objects.filter(sala_id=id_sala)
        for nivel in niveles:
            Butaca.objects.filter(nivel_id=nivel.id).delete()
        Nivel.objects.filter(sala_id=id_sala).delete()
        return self._wrap(
            None,
            'Niveles y butacas eliminados, Sala reseteada.'
        )
    
    def get_queryset(self):
        queryset = Sala.objects.all()

        buscar = self.request.query_params.get('buscar', '').strip()

        if buscar:
            queryset = queryset.filter(
                Q(nombre_sala__icontains=buscar) |
                Q(niveles__nombre_nivel__icontains=buscar) |
                Q(niveles__numero_nivel__icontains=buscar)
            ).distinct()

        return queryset.order_by('id')


class ButacaViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = Butaca.objects.all()
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_serializer_class(self):
        if self.action in ['create','partial_update']:
            return ButacaCrearSerializer
        if self.action == 'list':
            return ButacaListSerializer
        return ButacaListSerializer
    
    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(
    summary='API para obtener las butacas de una sala con un piso en especifico',
    tags=['Butacas'],
    parameters=[
        OpenApiParameter(
                    name='id_nivel',
                    type=OpenApiTypes.UUID,
                    location=OpenApiParameter.QUERY,
                    required=True,
                    description='UUID del nivel dentro de la sala'
                    ),
        ]
    )
    def list(self, request, *args, **kwargs):

        id_nivel = request.query_params.get('id_nivel')                
        butacas = Butaca.objects.filter(
            nivel_id=id_nivel,
            estado = 'ACTIVO'
        )

        serializer = self.get_serializer(butacas, many=True)
        return self._wrap(
            serializer.data,
            'Registros obtenidos correctamente',
            status_code=status.HTTP_200_OK
        )
    
    @extend_schema(
            summary='API pra crear una butaca',
            tags=['Butacas'],
            parameters=[
            OpenApiParameter(
                name='id_nivel',
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=True,
                description='UUID del nivel dentro de la sala'
            ),
        ],
    )
    
    def create(self, request, *args, **kwargs):

        id_nivel = request.query_params.get('id_nivel')

        # 1. Verificar que se haya enviado el nivel
        nivel = Nivel.objects.filter(id=id_nivel).first()

        if not nivel:
            return self._wrap_error(
                'No se encontró el nivel indicado',
                {'id_nivel': 'El nivel no existe'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 2. Obtener fila y columna
        try:
            fila = int(request.data.get('fila'))
            columna = int(request.data.get('columna'))
        except (TypeError, ValueError):
            return self._wrap_error(
                'La fila y columna deben ser valores numéricos',
                {'posicion': 'Ingrese valores válidos'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 3. Validar límites de filas
        if fila < 1 or fila > nivel.filas:
            return self._wrap_error(
                f'La fila debe estar entre 1 y {nivel.filas}',
                {'fila': f'Este nivel solamente tiene {nivel.filas} filas'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 4. Validar límites de columnas
        if columna < 1 or columna > nivel.columnas:
            return self._wrap_error(
                f'La columna debe estar entre 1 y {nivel.columnas}',
                {'columna': f'Este nivel solamente tiene {nivel.columnas} columnas'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 5. Validar código duplicado
        if Butaca.objects.filter(
            nivel=nivel,
            codigo_butaca=request.data.get('codigo_butaca')
        ).exists():
            return self._wrap_error(
                'Ya existe una butaca en este nivel con ese código',
                {'codigo_butaca': 'Código repetido'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 6. Validar posición duplicada
        if Butaca.objects.filter(
            nivel=nivel,
            fila=fila,
            columna=columna
        ).exists():
            return self._wrap_error(
                'Ya existe una butaca en ese nivel en esta posición',
                {'nivel': 'Ya existe una butaca en esta posición'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        return super().create(request, *args, **kwargs)


    def perform_create(self, serializer):
        nivel = Nivel.objects.get(
            id=self.request.query_params.get('id_nivel')
        )

        serializer.save(
            nivel=nivel,
            estado_butaca='FUNCIONANDO',
            usuario_creacion=self.request.user,
            estado = 'ACTIVO',
            transaccion= 'CREACION'
        )

    # PROBAR API
    @extend_schema(
        summary='API para reordenar las butacas',
        tags=['Butacas'],
        parameters=[
            OpenApiParameter(
                name='id_nivel',
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=True,
                description='UUID del nivel dentro de la sala'
            ),
        ],
    )
    @action(
        detail=False,
        methods=['patch'],
        url_path='reordenar'
    )
    def reordenar(self, request):

        FILA_CODIGO = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H',
                       'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q',
                       'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z']

        nivel = Nivel.objects.get(id=self.request.query_params.get('id_nivel'))
        Butaca.objects.filter(nivel=Nivel.objects.get(id=self.request.query_params.get('id_nivel')), estado='INACTIVO').delete()
        butacas = Butaca.objects.filter(nivel=Nivel.objects.get(id=self.request.query_params.get('id_nivel')), estado='ACTIVO').order_by('fila','columna')
        
        with transaction.atomic():

            for butaca in butacas:
                butaca.codigo_butaca = f'TEMP_{butaca.id}'
                butaca.save()

            for indice, butaca in enumerate(butacas):
                fila = (indice // nivel.columnas) + 1
                columna = (indice % nivel.columnas) + 1

                if not Butaca.objects.filter(fila=fila, columna=columna).exists():
                    butaca.fila = fila
                    butaca.columna = columna
                butaca.codigo_butaca = FILA_CODIGO[fila - 1]+ '-' + str(columna)
                butaca.save()

            return self._wrap(
                None,
                'Butacas reordenadas exitosamente',
                status_code=status.HTTP_200_OK
            )


    
    @extend_schema(
        summary='API para actualizar una butaca existente',
        tags=['Butacas'],
        parameters=[
            OpenApiParameter(
                name='id_nivel',
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=True,
                description='UUID del nivel donde se encuentra la butaca'
            ),
        ],
    )
    def partial_update(self, request, *args, **kwargs):
        # Obtener la butaca que se está editando
        butaca_actual = self.get_object()

        # Obtener el nivel enviado o conservar el nivel actual
        id_nivel = request.query_params.get('id_nivel')

        if id_nivel:
            nivel = Nivel.objects.filter(id=id_nivel).first()

            if not nivel:
                return self._wrap_error(
                    'Nivel no encontrado',
                    {'id_nivel': 'El nivel indicado no existe'},
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            # Evitar editar la butaca usando un nivel diferente
            if butaca_actual.nivel_id != nivel.id:
                return self._wrap_error(
                    'La butaca no pertenece al nivel indicado',
                    {'id_nivel': 'El nivel no corresponde a la butaca'},
                    status_code=status.HTTP_400_BAD_REQUEST
                )
        else:
            nivel = butaca_actual.nivel

        # En PATCH, conservar los valores que no fueron enviados
        codigo = request.data.get(
            'codigo_butaca',
            butaca_actual.codigo_butaca
        )
        fila = request.data.get('fila', butaca_actual.fila)
        columna = request.data.get('columna', butaca_actual.columna)

        # Excluir la propia butaca para no detectar sus datos como duplicados
        otras_butacas = Butaca.objects.filter(
            nivel=nivel,
            estado='ACTIVO'
        ).exclude(pk=butaca_actual.pk)

        # Validar código duplicado
        if otras_butacas.filter(codigo_butaca=codigo).exists():
            return self._wrap_error(
                'Ya existe otra butaca en este nivel con ese código',
                {'codigo_butaca': 'código repetido'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # Validar posición duplicada
        if otras_butacas.filter(fila=fila, columna=columna).exists():
            return self._wrap_error(
                'Ya existe otra butaca en este nivel en esa posición',
                {'posicion': 'ya existe una butaca en esta fila y columna'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # Actualizar normalmente mediante DRF
        return super().partial_update(request, *args, **kwargs)


    @extend_schema(
            summary='API para eliminar una butaca existente',
            tags=['Butacas']
    )
    def destroy(self, request, *args, **kwargs):
        Butaca.objects.filter(id=kwargs.get('pk')).delete()
        return self._wrap(
            None,
            'Butaca eliminada correctamente'
        )
    
    @extend_schema(
        summary='Activar una butaca',
        tags=['Butacas']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='activar'
    )
    def activar_butaca(self, request, pk=None):
        butaca = self.get_object()

        butaca.estado = 'ACTIVO'
        butaca.estado_butaca = 'FUNCIONANDO'
        butaca.usuario_modificacion = request.user
        butaca.transaccion = 'ACTIVACION'

        butaca.save(update_fields=[
                    'estado',
                    'estado_butaca',
                    'usuario_modificacion',
                    'transaccion'
                ])

        return self._wrap(
                    self.get_serializer(butaca).data,
                    'Butaca activada correctamente',
                    status_code=status.HTTP_200_OK
                )

    @extend_schema(
        summary='Desactivar una butaca',
        tags=['Butacas']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='desactivar'
    )
    def desactivar(self, request, pk=None):
        butaca = self.get_object()

        butaca.estado = 'INACTIVO'
        butaca.estado_butaca = 'FUERA_DE_SERVICIO'
        butaca.usuario_modificacion = request.user
        butaca.transaccion = 'INACTIVACION' \

        butaca.save(update_fields=[
            'estado',
            'estado_butaca',
            'usuario_modificacion',
            'transaccion'
        ])

        return self._wrap(
            self.get_serializer(butaca).data,
            'Butaca desactivada correctamente',
            status_code=status.HTTP_200_OK
        )
    # LISTAR BUTACAS POR NIVEL DISPONIBLE PARA ASIGNACION DE TITULADO
    @action(
    detail=False,
    methods=['get'],
    url_path='disponibles'
    )
    # LISTAR BUTACAS DISPONIBLES PARA ASIGNACIÓN
    @extend_schema(
        summary='Listar butacas disponibles para una colación',
        tags=['Butacas'],
        parameters=[
            OpenApiParameter(
                name='id_nivel',
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=True,
                description='UUID del nivel'
            ),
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
                description='UUID de la asignación actual (solo para edición)'
            ),
        ]
    )
    def disponibles(self, request):

        id_nivel = request.query_params.get('id_nivel')
        id_colacion = request.query_params.get('id_colacion')
        id_asignacion = request.query_params.get('id_asignacion')

        # 1. Validar parámetros
        if not id_nivel or not id_colacion:
            return self._wrap_error(
                'Debe proporcionar el nivel y la colación',
                {
                    'id_nivel': 'Este parámetro es obligatorio',
                    'id_colacion': 'Este parámetro es obligatorio'
                },
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 2. Obtener asignaciones activas de la colación
        asignaciones = AsignacionButaca.objects.filter(
            colacion_id=id_colacion,
            estado='ACTIVO'
        )

        # 3. Si estamos editando, excluir la asignación actual
        if id_asignacion:
            asignaciones = asignaciones.exclude(
                id=id_asignacion
            )

        # 4. Obtener las butacas ocupadas
        butacas_ocupadas = asignaciones.values_list(
            'butaca_id',
            flat=True
        )

        # 5. Obtener butacas disponibles
        butacas = Butaca.objects.filter(
            nivel_id=id_nivel,
            estado='ACTIVO',
            estado_butaca='FUNCIONANDO'
        ).exclude(
            id__in=butacas_ocupadas
        )

        # 6. Serializar resultados
        serializer = ButacaListSerializer(
            butacas,
            many=True
        )

        return self._wrap(
            serializer.data,
            'Butacas disponibles obtenidas correctamente',
            status_code=status.HTTP_200_OK
        )

class ColacionViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = Colacion.objects.all()
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch' , 'delete', 'head', 'options']

    def get_serializer_class(self):
        if self.action == 'list':
            return ColacionListSerializer
        if self.action in ['create', 'partial_update']:
            return ColacionCreateupdateSerializer
        return ColacionListSerializer
    
    @extend_schema(exclude=True)
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    # flta incluir para que también se mande información de la sala
    @extend_schema(
            summary='API para obtener el listado de colaciones',
            tags=['Colacion'],
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(
            summary='API para crear una nueva colación',
            tags=['Colacion'],
    )
    def create(self, request, *args, **kwargs):
        sala_id = request.data.get('sala')
        programa_id = request.data.get('programa')
        fecha_colacion = request.data.get('fecha_colacion')
        turno = request.data.get('turno')

        if Colacion.objects.filter(fecha_colacion=fecha_colacion, turno=turno, sala_id=sala_id, estado='ACTIVO').exists():
            return self._wrap_error(
                'Ya existe una colación es esa fecha, turno y sala',
                {'error':'Ya existe una colación con esas caracteristicas'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if not Sala.objects.filter(id=sala_id, estado='ACTIVO').exists():
            return self._wrap_error(
                'No existe la sala mencionada o no se encuentra activa',
                {'sala':'La sala con ese id no existe'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if not Programa.objects.filter(id=programa_id, estado='ACTIVO').exists():
            return self._wrap_error(
                'No existe el programa mencionado o no se encuentra activo',
                {'program':'El programa con ese id no existe'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        
        return super().create(request, *args, **kwargs)

    @extend_schema(
    summary='API para actualizar una colación existente',
    tags=['Colacion']
    )
    def partial_update(self, request, *args, **kwargs):

        colacion = self.get_object()
        sala_id = request.data.get('sala', colacion.sala_id)
        programa_id = request.data.get('programa', colacion.programa_id)
        fecha_colacion = request.data.get('fecha_colacion', colacion.fecha_colacion)
        turno = request.data.get('turno', colacion.turno)

        if Colacion.objects.filter(fecha_colacion=fecha_colacion, turno=turno, sala_id=sala_id, estado='ACTIVO').exclude(id=colacion.id).exists():
            return self._wrap_error(
                'Ya existe una colación en esa fecha, turno y sala',
                {'error': 'Ya existe una colación con esas características'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        if not Sala.objects.filter(id=sala_id, estado='ACTIVO').exists():
            return self._wrap_error(
                'No existe la sala mencionada o no se encuentra activa',
                {'sala': 'La sala con ese id no existe o no está activa'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        
        if not Programa.objects.filter(id=programa_id, estado='ACTIVO').exists():
            return self._wrap_error(
                'No existe programa mencionado o no se encuentra activo',
                {'programa': 'El programa con ese id no existe o no está activo'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        return super().partial_update(request, *args, **kwargs)
    
    @extend_schema(
        summary='Eliminar físicamente una colación',
        tags=['Colacion']
    )
    def destroy(self, request, *args, **kwargs):
        colacion = self.get_object()
        colacion.delete()

        return self._wrap(
            None,
            'Colación eliminada correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='Activar una colación',
        tags=['Colacion']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='activar'
    )
    def activar(self, request, pk=None):
        colacion = self.get_object()

        colacion.estado = 'ACTIVO'
        colacion.usuario_modificacion = request.user
        colacion.transaccion = 'ACTIVACION'

        colacion.save(update_fields=[
                    'estado',
                    'usuario_modificacion',
                    'transaccion'
                ])

        return self._wrap(
                    self.get_serializer(colacion).data,
                    'Colación activada correctamente',
                    status_code=status.HTTP_200_OK
                )

    @extend_schema(
        summary='Desactivar una colación',
        tags=['Colacion']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='desactivar'
    )
    def desactivar(self, request, pk=None):
        colacion = self.get_object()

        colacion.estado = 'INACTIVO'
        colacion.usuario_modificacion = request.user
        colacion.transaccion = 'INACTIVACION' \

        colacion.save(update_fields=[
            'estado',
            'usuario_modificacion',
            'transaccion'
        ])

        return self._wrap(
            self.get_serializer(colacion).data,
            'Colación desactivada correctamente',
            status_code=status.HTTP_200_OK
        )

    def get_queryset(self):
        queryset = Colacion.objects.select_related(
            'sala',
            'programa'
        )

        buscar = self.request.query_params.get('buscar', '').strip()

        if buscar:
            queryset = queryset.filter(
                Q(turno__icontains=buscar) |
                Q(descripcion__icontains=buscar) |
                Q(estado__icontains=buscar) |
                Q(sala__nombre_sala__icontains=buscar) |
                Q(programa__nombre_programa__icontains=buscar)
            )

        return queryset.distinct().order_by('-fecha_colacion', '-id')


class ComunicadoViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = Comunicado.objects.all()
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]
    parser_classes = [MultiPartParser, FormParser]
    http_method_names = ['get', 'post', 'patch' ,'head', 'options']

    def get_serializer_class(self):
        if self.action == 'list':
            return ComunicadoListSerializer
        if self.action in ['create', 'partial_update']:
            return ComunicadoCreateUpdateSerializer
        return ComunicadoListSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()

        buscar = self.request.query_params.get('buscar', '').strip()

        if buscar:
            queryset = queryset.filter(
                Q(estado_comunicado__icontains=buscar) |
                Q(descripcion__icontains=buscar) |
                Q(fecha_expiracion__icontains=buscar)
            )

        return queryset.order_by('-fecha_expiracion')
    
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(
        summary='API para listar los comunicados',
        tags=['Comunicado']
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(
            summary='API para crear un nuevo comunicado',
            tags=['Comunicado']
        )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(
            usuario_creacion=self.request.user,
            usuario_modificacion=self.request.user,
            estado='ACTIVO',
            transaccion='CREACION',
            estado_comunicado='PUBLICADO'
            )

    @extend_schema(
            summary='API para actualizar un comunicado existente',
            tags=['Comunicado']
    )
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)


    @extend_schema(
        summary='Activar un Comunicado',
        tags=['Comunicado']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='activar'
    )
    def activar(self, request, pk=None):
        comunicado = self.get_object()

        comunicado.estado = 'ACTIVO'
        comunicado.usuario_modificacion = request.user
        comunicado.transaccion = 'ACTIVACION'

        comunicado.save(update_fields=[
                    'estado',
                    'usuario_modificacion',
                    'transaccion'
                ])

        return self._wrap(
                    self.get_serializer(comunicado).data,
                    'comunicado activado correctamente',
                    status_code=status.HTTP_200_OK
                )

    @extend_schema(
        summary='Desactivar un comunicado',
        tags=['Comunicado']
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='desactivar'
    )
    def desactivar(self, request, pk=None):
        comunicado = self.get_object()

        comunicado.estado = 'INACTIVO'
        comunicado.usuario_modificacion = request.user
        comunicado.transaccion = 'INACTIVACION' \

        comunicado.save(update_fields=[
            'estado',
            'usuario_modificacion',
            'transaccion'
        ])

        return self._wrap(
            self.get_serializer(comunicado).data,
            'Comunicado desactivada correctamente',
            status_code=status.HTTP_200_OK
        )
    
    def perform_update(self, serializer):
        serializer.save(
            usuario_modificacion=self.request.user,
            transaccion='MODIFICACION'
        )


# PONER ASIGNACIÓN BUTACA AQUIIIII

class AsistenciaViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = Asistencia.objects.all()
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_serializer_class(self):
        if self.action == 'list':
            return AsistenciaListSerializer

        if self.action == 'partial_update':
            return AsistenciaUpdateSerializer
        
        if self.action == 'retrieve':
            return AsistenciaRetrieveSerializer

        return AsistenciaSerializer

    def get_queryset(self):
        queryset = Asistencia.objects.select_related(
            'asignacion_butaca',
            'asignacion_butaca__butaca',
            'asignacion_butaca__colacion',
            'asignacion_butaca__titulado',
            'asignacion_butaca__titulado__persona',
            'asignacion_butaca__titulado__programa',
            'asignacion_butaca__titulado__programa__grado_academico',
        )

        # FILTRO POR COLACIÓN
        id_colacion = self.request.query_params.get('colacion')

        if id_colacion:
            queryset = queryset.filter(
                asignacion_butaca__colacion_id=id_colacion
            )

        # BÚSQUEDA POR NOMBRE, APELLIDOS, CI O ESTADO
        buscar = self.request.query_params.get('buscar', '').strip()

        if buscar:
            queryset = queryset.filter(
                Q(asignacion_butaca__titulado__persona__nombres__icontains=buscar) |
                Q(asignacion_butaca__titulado__persona__primer_apellido__icontains=buscar) |
                Q(asignacion_butaca__titulado__persona__segundo_apellido__icontains=buscar) |
                Q(asignacion_butaca__titulado__persona__nro_documento__icontains=buscar) |
                Q(asistencia__icontains=buscar)
            )

        return queryset.order_by('-fecha_registro')
    
    @extend_schema(
    summary='API para obtener una asistencia por ID',
    tags=['Asistencia'],
    responses=AsistenciaRetrieveSerializer
    )
    def retrieve(self, request, *args, **kwargs):
        asistencia = self.get_object()

        serializer = self.get_serializer(asistencia)

        return self._wrap(
            serializer.data,
            'Registro obtenido correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='API para listar todas las asistencias',
        tags=['Asistencia']
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(
        summary='API para registrar asistencia por CI',
        tags=['Asistencia'],
        parameters=[
            OpenApiParameter(
                name='id_colacion',
                type=OpenApiTypes.UUID,
                location=OpenApiParameter.QUERY,
                required=True,
                description='UUID de la colación'
            ),
        ]
    )
    def create(self, request, *args, **kwargs):

        id_colacion = request.query_params.get('id_colacion')

        if not id_colacion:
            return self._wrap_error(
                'Debe proporcionar el ID de la colación',
                {'id_colacion': 'Este parámetro es obligatorio'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Extraer CI para que no se intente guardar en el modelo
        ci = serializer.validated_data.pop('ci')

        asignacion = AsignacionButaca.objects.filter(
            titulado__persona__nro_documento=ci,
            colacion_id=id_colacion,
            estado='ACTIVO'
        ).first()

        if not asignacion:
            return self._wrap_error(
                'No se encontró la asignación activa para este CI',
                {'asignacion': 'No se encontró ninguna asignación'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        if Asistencia.objects.filter(
            asignacion_butaca=asignacion
        ).exists():
            return self._wrap_error(
                'El estudiante ya registró su asistencia',
                {'asistencia': 'La asistencia ya se encontraba registrada'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer.save(
            fecha_registro=timezone.now().date(),
            asistencia='ASISTIO',
            asignacion_butaca=asignacion,
            usuario_creacion=request.user
        )

        return self._wrap(
            serializer.data,
            'Asistencia registrada exitosamente',
            status_code=status.HTTP_201_CREATED
        )
# =====================================================================================
    # EDITAR ASISTENCIA 
    @extend_schema(
    summary='API para actualizar el estado de una asistencia',
    tags=['Asistencia']
    )
    def partial_update(self, request, *args, **kwargs):
        asistencia = self.get_object()

        serializer = self.get_serializer(
            asistencia,
            data=request.data,
            partial=True
        )

        serializer.is_valid(raise_exception=True)
        serializer.save(
            usuario_modificacion=request.user,
            transaccion='MODIFICACION'
        )

        return self._wrap(
            serializer.data,
            'Asistencia actualizada correctamente',
            status_code=status.HTTP_200_OK
        )

    # =====================================================================================
    # RETIRAR ESTUDIANTE DE UNA COLACIÓN
    @extend_schema(
        summary='API para retirar a un estudiante de una colación',
        description='Actualiza el estado de asistencia a RETIRADO mediante el ID del registro.',
        tags=['Asistencia'],
        responses={
            200: AsistenciaRetrieveSerializer,
        }
    )
    @action(
        detail=True,
        methods=['patch'],
        url_path='retirar'
    )
    def retirar(self, request, pk=None):

        asistencia = self.get_object()

        if asistencia.asistencia == 'RETIRADO':
            return self._wrap_error(
                'El estudiante ya se encuentra retirado',
                {'asistencia': 'El registro ya tiene estado RETIRADO'},
                status_code=status.HTTP_400_BAD_REQUEST
            )

        asistencia.asistencia = 'RETIRADO'

        asistencia.save(
            update_fields=['asistencia']
        )

        return self._wrap(
            {
                'id': str(asistencia.id),
                'asistencia': asistencia.asistencia
            },
            'El estudiante fue retirado correctamente',
            status_code=status.HTTP_200_OK
        )
#asistencia <- asignación butaca <- titulado

class AsignacionButacaViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = AsignacionButaca.objects.all()
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = ['get', 'post', 'patch', 'head', 'options']

    def get_serializer_class(self):
        if self.action in ['list', 'retrieve']:
            return AsignacionButacaListSerializer

        if self.action == 'asignar_automaticamente':
            return AsignacionAutomaticaButacaSerializer

        if self.action in ['create', 'partial_update']:
            return AsignacionButacaCreateUpdateSerializer

        return AsignacionButacaListSerializer

    def get_queryset(self):
        queryset = AsignacionButaca.objects.select_related(
            'colacion',
            'titulado',
            'titulado__persona',
            'titulado__programa',
            'titulado__programa__grado_academico',
            'butaca',
        )

        # Filtro por colación seleccionada
        id_colacion = self.request.query_params.get('colacion')

        if id_colacion:
            queryset = queryset.filter(colacion_id=id_colacion)

        # Búsqueda global para la tabla
        buscar = self.request.query_params.get('buscar', '').strip()

        if buscar:
            filtros = (
                Q(titulado__persona__nombres__icontains=buscar) |
                Q(titulado__persona__primer_apellido__icontains=buscar) |
                Q(titulado__persona__segundo_apellido__icontains=buscar) |
                Q(butaca__codigo_butaca__icontains=buscar) |
                Q(colacion__turno__icontains=buscar) |
                Q(colacion__descripcion__icontains=buscar) |
                Q(titulado__programa__nombre_programa__icontains=buscar)
            )

            # También permitir buscar por número de fila o columna
            if buscar.isdigit():
                numero = int(buscar)

                filtros |= (
                    Q(butaca__fila=numero) |
                    Q(butaca__columna=numero)
                )

            queryset = queryset.filter(filtros)

        return queryset.distinct().order_by('id')
        
    @extend_schema(
        summary='API para obtener una asignación de butaca por ID',
        tags=['AsignacionButaca']
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)
        
    @extend_schema(
            summary='API para listar asignaciones de butaca',
            tags=['AsignacionButaca']
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

   
    @extend_schema(
        summary='API para asignar butacas automáticamente',
        tags=['AsignacionButaca']
    )
    @action(
        detail=False,
        methods=['post'],
        url_path='asignacion-automatica'
    )
    def asignar_automaticamente(self, request, *args, **kwargs):

        id_colacion = request.data.get('colacion')

        with transaction.atomic():

            # 1. Buscar la colación activa
            colacion = Colacion.objects.select_for_update().filter(
                id=id_colacion,
                estado='ACTIVO'
            ).first()

            if not colacion:
                return self._wrap_error(
                    'Colación no encontrada',
                    {'colacion': 'No existe una colación activa con ese ID'},
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            # 2. Obtener las asignaciones existentes de la colación
            asignaciones_existentes = AsignacionButaca.objects.filter(
                colacion_id=colacion.id
            )

            # Se excluyen todos los titulados ya registrados,
            # independientemente del estado de su asignación.
            titulados_asignados = asignaciones_existentes.values_list(
                'titulado_id',
                flat=True
            )

            # 3. Obtener titulados activos que todavía no tienen asignación
            titulados = list(
                Titulado.objects.filter(
                    programa_id=colacion.programa_id,
                    estado='ACTIVO'
                ).exclude(
                    id__in=titulados_asignados
                ).order_by('id')
            )

            if not titulados:
                return self._wrap_error(
                    'No hay titulados disponibles para asignar',
                    {
                        'titulados':
                        'Todos los titulados ya tienen asignación o no existen titulados activos para esta colación'
                    },
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            # 4. Obtener las butacas ya utilizadas en esta colación
            butacas_ocupadas = asignaciones_existentes.values_list(
                'butaca_id',
                flat=True
            )

            # 5. Obtener butacas disponibles de la sala
            butacas = list(
                Butaca.objects.filter(
                    nivel__sala_id=colacion.sala_id,
                    nivel__estado='ACTIVO',
                    estado='ACTIVO',
                    estado_butaca='FUNCIONANDO'
                ).exclude(
                    id__in=butacas_ocupadas
                ).order_by('id')
            )

            # 6. Comprobar capacidad
            if len(butacas) < len(titulados):
                return self._wrap_error(
                    'No hay suficientes butacas disponibles',
                    {
                        'butacas':
                        f'Se necesitan {len(titulados)} butacas, pero solamente hay {len(butacas)} disponibles'
                    },
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            # 7. Realizar las asignaciones
            for titulado, butaca in zip(titulados, butacas):

                AsignacionButaca.objects.create(
                    colacion=colacion,
                    titulado=titulado,
                    butaca=butaca,
                    usuario_creacion=request.user,
                    usuario_modificacion=request.user,
                    fecha_creacion=timezone.now(),
                    estado='ACTIVO',
                    transaccion='CREACION'
                )

                titulado.fecha_titulacion = colacion.fecha_colacion
                titulado.save(update_fields=['fecha_titulacion'])

        # 8. Respuesta
        return self._wrap(
            [],
            f'Se asignaron {len(titulados)} butacas correctamente',
            status_code=status.HTTP_201_CREATED
        )

            
    @extend_schema(
        summary='API para crear una nueva asignación de butaca',
        tags=['AsignacionButaca']
    )
    def create(self, request, *args, **kwargs):
        colacion = Colacion.objects.filter(id=request.data.get('colacion'),estado='ACTIVO').first()
        if not colacion:
            return self._wrap_error(
                'Colación no encontrada',
                {'colacion':'No se encontró colación activa con ese id'}
            )
        butaca = Butaca.objects.filter(id=request.data.get('butaca'),estado='ACTIVO').first()
        if not butaca:
            return self._wrap_error(
                'Butaca no encontrada',
                {'butaca':'No se encontró butaca activa con ese ID'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if butaca.estado_butaca != 'FUNCIONANDO':
            return self._wrap_error(
                f'La butaca no está disponible, su estado es: {butaca.estado_butaca}',
                {'butaca':'La butaca no está disponible'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if butaca.nivel.sala.id != colacion.sala.id:
            return self._wrap_error(
                'La butaca no pertenece a la sala de la colación',
                {'butaca':'el id de la sala a la cual es perteneciente la butaca no corresponde a la sala de la colación actual'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        titulado = Titulado.objects.filter(id=request.data.get('titulado')).first()
        if not titulado:
            return self._wrap_error(
                'Titulado no encontrado',
                {'titulado':'No se encontró el titulado con ese id'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if AsignacionButaca.objects.filter(titulado_id=titulado.id,colacion_id=colacion.id,estado='ACTIVO').exists():
            return self._wrap_error(
                'El titulado ya tiene una butaca asignada en esta colación',
                {'asignacion':'la asignacion titulado-colación ya existe'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if AsignacionButaca.objects.filter(butaca_id=butaca.id,colacion_id=colacion.id,estado='ACTIVO').exists():
            return self._wrap_error(
                'La butaca ya tiene una asignación activa en esta colación',
                {'asignacion':'la asignacion butaca-colacion ya existe'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        
        AsignacionButaca.objects.create(
                colacion=colacion,
                titulado=titulado,
                butaca=butaca,
                usuario_creacion=self.request.user,
                usuario_modificacion=self.request.user,
                fecha_creacion=timezone.now(),
                estado='ACTIVO',
                transaccion='CREACION'
            )
        titulado.fecha_titulacion=colacion.fecha_colacion
        titulado.save()
        
        return self._wrap(
            [],
            'Butaca asignada manualmente con éxito',
            status_code=status.HTTP_201_CREATED
        )
    
    # REVISAR MODIFICACIÓOONNNN
    @extend_schema(
        summary='API para actualizar una asignación de butaca',
        tags=['AsignacionButaca']
    )
    def partial_update(self, request, *args, **kwargs):
        
        asignacionbutaca = self.get_object()
        colacion_id = request.data.get('colacion', asignacionbutaca.colacion_id)
        colacion = Colacion.objects.filter(id=colacion_id,estado='ACTIVO').first()
        if not colacion:
            return self._wrap_error(
                'Colación no encontrada',
                {'colacion':'No se encontró colación activa con ese id'}
            )
        butaca_id = request.data.get('butaca', asignacionbutaca.butaca_id)
        butaca = Butaca.objects.filter(id=butaca_id,estado='ACTIVO').first()
        if not butaca:
            return self._wrap_error(
                'Butaca no encontrada',
                {'butaca':'No se encontró butaca activa con ese ID'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if butaca.estado_butaca != 'FUNCIONANDO':
            return self._wrap_error(
                f'La butaca no está disponible, su estado es: {butaca.estado_butaca}',
                {'butaca':'La butaca no está disponible'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if butaca.nivel.sala.id != colacion.sala.id:
            return self._wrap_error(
                'La butaca no pertenece a la sala de la colación',
                {'butaca':'el id de la sala a la cual es perteneciente la butaca no corresponde a la sala de la colación actual'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        titulado_id = request.data.get('titulado', asignacionbutaca.titulado_id)
        titulado = Titulado.objects.filter(id=titulado_id).first()
        if not titulado:
            return self._wrap_error(
                'Titulado no encontrado',
                {'titulado':'No se encontró el titulado con ese id'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if AsignacionButaca.objects.filter(titulado_id=titulado.id,colacion_id=colacion.id,estado='ACTIVO').exclude(id=asignacionbutaca.id).exists():
            return self._wrap_error(
                'El titulado ya tiene una butaca asignada en esta colación',
                {'asignacion':'la asignacion titulado-colación ya existe'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        if AsignacionButaca.objects.filter(butaca_id=butaca.id,colacion_id=colacion.id,estado='ACTIVO').exclude(id=asignacionbutaca.id).exists():
            return self._wrap_error(
                'La butaca ya tiene una asignación activa en esta colación',
                {'asignacion':'la asignacion butaca-colacion ya existe'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        
        asignacionbutaca.colacion = colacion
        asignacionbutaca.titulado = titulado
        asignacionbutaca.butaca = butaca
        asignacionbutaca.usuario_modificacion = self.request.user
        asignacionbutaca.transaccion = 'MODIFICACION'
        asignacionbutaca.fecha_modificacion = timezone.now()
        asignacionbutaca.save()

        titulado.fecha_titulacion=colacion.fecha_colacion
        titulado.save()
        
        return self._wrap(
            [],
            'Butaca actualizada con éxito',
            status_code=status.HTTP_200_OK
        )

    
class NivelViewSet(RespuestaEstandarMixin, ModelViewSet):

    queryset = Nivel.objects.all()
    serializer_class = NivelcreateUpdateSerializer
    pagination_class = PaginacionEstandar
    permission_classes = [EsAdministrador]

    http_method_names = [
        'get',
        'patch',
        'delete',
        'head',
        'options'
    ]

    def get_serializer_class(self):

        if self.action == 'list':
            return NivelLIstSerializer

        return NivelcreateUpdateSerializer

    def get_queryset(self):

        queryset = Nivel.objects.select_related('sala').all()

        buscar = self.request.query_params.get(
            'buscar',
            ''
        ).strip()

        if buscar:

            filtros = (
                Q(nombre_nivel__icontains=buscar) |
                Q(sala__nombre_sala__icontains=buscar)
            )

            # También permite buscar por número de nivel,
            # cantidad de filas o cantidad de columnas.
            if buscar.isdigit():

                numero = int(buscar)

                filtros |= (
                    Q(numero_nivel=numero) |
                    Q(filas=numero) |
                    Q(columnas=numero)
                )

            queryset = queryset.filter(filtros).distinct()

        return queryset.order_by('id')

    @extend_schema(
        summary='API para actualizar un nivel de una sala',
        tags=['Niveles']
    )
    def partial_update(self, request, *args, **kwargs):

        nivel = self.get_object()

        serializer = self.get_serializer(
            nivel,
            data=request.data,
            partial=True
        )

        serializer.is_valid(raise_exception=True)

        serializer.save(
            usuario_modificacion=request.user,
            transaccion='MODIFICACION'
        )

        return self._wrap(
            serializer.data,
            'Nivel actualizado correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='API para eliminar un nivel y sus butacas',
        tags=['Niveles']
    )
    @action(
        detail=True,
        methods=['delete'],
        url_path='eliminar-nivel'
    )
    def eliminar_nivel(self, request, *args, **kwargs):

        id_nivel = kwargs.get('pk')

        with transaction.atomic():

            Butaca.objects.filter(nivel_id=id_nivel).delete()

            nivel = self.get_object()
            nivel.delete()

        return self._wrap(
            None,
            'Nivel y butacas eliminados exitosamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='API para eliminar todas las butacas de un nivel',
        tags=['Niveles']
    )
    @action(
        detail=True,
        methods=['delete'],
        url_path='resetear'
    )
    def resetear_nivel(self, request, *args, **kwargs):

        nivel = self.get_object()

        Butaca.objects.filter(nivel_id=nivel.id).delete()

        return self._wrap(
            None,
            'Nivel reseteado, butacas eliminadas',
            status_code=status.HTTP_200_OK
        )

    

    @extend_schema(
        summary='API para actualizar un nivel de una sala',
        tags=['Niveles']
    )
    def partial_update(self, request, *args, **kwargs):
        nivel = self.get_object()

        serializer = self.get_serializer(
            nivel,
            data=request.data,
            partial=True
        )

        serializer.is_valid(raise_exception=True)
        serializer.save(
            usuario_modificacion=request.user,
            transaccion='MODIFICACION'
        )

        return self._wrap(
            serializer.data,
            'Nivel actualizado correctamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='API para eliminar un nivel y sus butacas',
        tags=['Niveles']
    )
    @action(
        detail=True,
        methods=['delete'],
        url_path='eliminar-nivel'
    )
    def eliminar_nivel(self, request, *args, **kwargs):
        id_nivel = kwargs.get('pk')

        with transaction.atomic():
            Butaca.objects.filter(nivel_id=id_nivel).delete()
            nivel = self.get_object()
            nivel.delete()

        return self._wrap(
            None,
            'Nivel y butacas eliminados exitosamente',
            status_code=status.HTTP_200_OK
        )

    @extend_schema(
        summary='API para eliminar todas las butacas de un nivel',
        tags=['Niveles']
    )
    @action(
        detail=True,
        methods=['delete'],
        url_path='resetear'
    )
    def resetear_nivel(self, request, *args, **kwargs):
        nivel = self.get_object()

        Butaca.objects.filter(nivel_id=nivel.id).delete()

        return self._wrap(
            None,
            'Nivel reseteado, butacas eliminadas',
            status_code=status.HTTP_200_OK
        )

