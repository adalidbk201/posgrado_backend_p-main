from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiParameter, OpenApiTypes
from rest_framework.viewsets import ModelViewSet, GenericViewSet
from apps.core.pagination import PaginacionEstandar
from .serializers import EnviarCodigoSerializer, VerificarCodigoSerializer, ValidarCiSerializer
from apps.core.permissions import EsAdministrador
from rest_framework.permissions import AllowAny
from rest_framework.decorators import action
from rest_framework import status
from apps.academico.models import Persona, Titulado
from apps.ceremonia.models import AsignacionButaca
from apps.mensajeria.services import enviar_email
from rest_framework.response import Response
import secrets
from django.utils import timezone

from django.http import FileResponse
from rest_framework.views import APIView

from .services import FileService
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from pathlib import Path
from django.conf import settings
import mimetypes
import logging

logger = logging.getLogger(__name__)


class ProfilePhotoUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        summary='API para subir y actualizar fotografía de perfil',
        tags=['File'],
        request={
            'multipart/form-data': inline_serializer(
                name='ProfilePhotoUploadSerializer',
                fields={
                    'imagen': serializers.ImageField()
                }
            )
        }
    )
    
    def post(self, request):
        imagen = request.FILES.get('imagen')

        if not imagen:
            return Response(
                {
                    'Status': status.HTTP_400_BAD_REQUEST,
                    'Message': 'Debe seleccionar una imagen',
                    'Data': None
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        
        
        try:
            usuario = request.user
            foto_anterior = usuario.url_foto

            # Guardar la nueva imagen físicamente
            filename = FileService.save_image(
                imagen,
                'profile-photos'
            )

        except ValueError as error:
            return Response(
                {
                    'Status': status.HTTP_400_BAD_REQUEST,
                    'Message': str(error),
                    'Data': None
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Actualizar la cuenta
        try:
            usuario.url_foto = filename
            usuario.save(update_fields=['url_foto'])

        except Exception:
            # Si falla la actualización, intentar eliminar la nueva imagen
            try:
                FileService.delete_profile_photo(filename)
            except OSError:
                logger.exception(
                    'No se pudo eliminar la nueva fotografía: %s',
                    filename
                )

            raise

        # Eliminar la fotografía anterior
        if foto_anterior and foto_anterior != filename:
            try:
                FileService.delete_profile_photo(foto_anterior)
            except OSError:
                logger.exception(
                    'No se pudo eliminar la fotografía anterior: %s',
                    foto_anterior
                )

        return Response(
            {
                'Status': status.HTTP_200_OK,
                'Message': 'Fotografía de perfil actualizada correctamente',
                'Data': {
                    'filename': filename,
                    'url': f'/api/uploads/profile-photos/{filename}'
                }
            },
            status=status.HTTP_200_OK
        )


    


class ProfilePhotoView(APIView):
    permission_classes = [AllowAny]
    @extend_schema(
        summary='API para obtener fotografía de perfil',
        tags=['File']
    )
    
    

    def get(self, request, filename):
        file_path = FileService.get_profile_photo_path(filename)

        if not file_path:
            return Response(
                {
                    'Status': status.HTTP_404_NOT_FOUND,
                    'Message': 'Imagen no encontrada',
                    'Data': None
                },
                status=status.HTTP_404_NOT_FOUND
            )

        return FileResponse(
            open(file_path, 'rb'),
            content_type='image/webp'
        )

class ComunicadoPhotoView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, filename):

        # Evitar acceso a archivos fuera del directorio permitido
        if filename in ('.', '..') or '/' in filename or '\\' in filename:
            raise Http404('Fotografía no encontrada')

        # Directorio de fotografías de comunicados
        directorio = (
            Path(settings.STORAGE_NFS_PATH)
            / 'uploads'
            / 'comunicados'
        )

        ruta_foto = directorio / filename

        # Verificar que exista el archivo
        if not ruta_foto.is_file():
            raise Http404('Fotografía no encontrada')

        # Obtener el tipo de contenido
        content_type, _ = mimetypes.guess_type(str(ruta_foto))

        # Devolver fotografía
        return FileResponse(
            open(ruta_foto, 'rb'),
            content_type=content_type or 'application/octet-stream'
        )

class RespuestaEstandarMixin:

    def _wrap(self, datos, mensaje, status_code=200):
        cuerpo = {'Status': status_code, 'Message': mensaje, 'Data': datos}
        return Response(cuerpo, status=status_code)

    def _wrap_error(self, mensaje, errores, status_code=400):
        cuerpo = {'Status': status_code, 'Message': mensaje, 'Data': None, 'Errores': errores}
        return Response(cuerpo, status=status_code)


class MensajeViewSet(RespuestaEstandarMixin, GenericViewSet):
    pagination_class = PaginacionEstandar
    http_method_names = ['post', 'head', 'options']
    permission_classes = [AllowAny]
    def get_serializer_class(self):
        if self.action == 'enviar_codigo':
            return EnviarCodigoSerializer
        if self.action == 'validar_ci':
            return ValidarCiSerializer
        if self.action == 'verificar_codigo':
            return VerificarCodigoSerializer

    @extend_schema(
        summary='API para enviar el código',
        tags=['Mensaje']
    )
    @action(
        detail = False,
        methods = ['post'],
        url_path = 'enviar-codigo'
    )
    def enviar_codigo(self, request):
        numero_documento = request.data.get('numero_documento')
        if not numero_documento:
            return self._wrap_error(
                'El número de documento es requerido',
                {'numero_documento':'No se envió el número de documento'},
                status_code=status.HTTP_412_PRECONDITION_FAILED
            )
        celular = request.data.get('celular')
        if not celular:
            return self._wrap_error(
                'El número de celular es requerido',
                {'celular':'No se envió el número de celular'},
                status_code=status.HTTP_412_PRECONDITION_FAILED
            )
        persona = Persona.objects.filter(nro_documento=numero_documento).first()
        if not persona:
            return self._wrap_error(
                'No se encontró información para el número de documento proporcionado',
                {'error':'No se encontró información de persona'},
                status_code=status.HTTP_404_NOT_FOUND
            )
        if persona.celular != celular:
            return self._wrap_error(
                'El número de celular no coincide con el registrado',
                {'celular':'El celular no coincide con el de la persona'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        codigo = str(secrets.randbelow(900000) + 100000)
        persona.codigo_verificacion=codigo
        persona.save()
        return self._wrap(
            mensaje='CODIGO GENERADO (WhatsApp deshabilitado)',
            datos={
                'codigo':codigo,
                'numero_celular':celular
            }
        )
    
    @extend_schema(
        summary='API para validar CI',
        tags=['Mensaje']
    )
    @action(
        detail = False,
        methods = ['post'],
        url_path = 'validar-ci'
    )
    def validar_ci(self, request):
        numero_documento = request.data.get('numero_documento')
        if not numero_documento:
            return self._wrap_error(
                'El CI es obligatorio',
                {'numero_documento':'No se envió el número de documento'},
                status_code=status.HTTP_412_PRECONDITION_FAILED
            )
        persona = Persona.objects.filter(nro_documento=numero_documento).first()
        if not persona:
            return self._wrap_error(
                'No existe una persona con ese CI',
                {'error':'No se encontró persona con ese CI'},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        return self._wrap(
            mensaje='',
            datos={
                'numero_documento':persona.nro_documento,
                'celular':persona.celular
            }
        )
    
    @extend_schema(
        summary='API para verificar código',
        tags=['Mensaje']
    )
    @action(
        detail = False,
        methods = ['post'],
        url_path = 'verificar-codigo'
    )
    def verificar_codigo(self, request):
        codigo_verificacion = request.data.get('codigo_verificacion')
        if not codigo_verificacion:
            return self._wrap_error(
                'El código de verificación es requerido',
                {'codigo_verificacion':'no se ingresó el código de verificación'},
                status_code=status.HTTP_412_PRECONDITION_FAILED
            )
        persona = Persona.objects.filter(codigo_verificacion=codigo_verificacion).first()
        if not persona:
            return self._wrap_error(
                'Código inválido o ya fue utilizado',
                {'codigo_verificacion':'no se encontró persona con ese codigo de verificación'},
                status_code=status.HTTP_404_NOT_FOUND
            )
        persona.codigo_verificacion=None
        persona.save()

        titulado = Titulado.objects.filter(persona_id=persona.id).first()
        if not titulado:
            return self._wrap_error(
                'La persona no tiene un título registrado',
                {'titulado': 'No se encontró un titulado asociado a la persona'},
                status_code=status.HTTP_404_NOT_FOUND
            )
        programa = titulado.programa
        asignacionbutaca = AsignacionButaca.objects.filter(
            titulado_id=titulado.id,
            estado='ACTIVO',
            titulado__fecha_titulacion__gte=timezone.now()
            ).first()
        if not asignacionbutaca:
            return self._wrap_error(
                'La persona no tiene asignación activa',
                {'error':'No se encontró una asignación de butaca para la persona'},
                status_code=status.HTTP_404_NOT_FOUND
            )

        return self._wrap(
            mensaje='Código verificado con éxito',
            datos={
                'id_persona':persona.id,
                'nombre':persona.nombres,
                'primer_apellido':persona.primer_apellido,
                'segundo_apellido':persona.segundo_apellido,
                'numero_documento':persona.nro_documento,
                'genero':persona.genero,
                'expedido':persona.expedido,
                'celular':persona.celular,
                'id_titulado':titulado.id,
                'id_programa':programa.id,
                'nombre_programa':programa.nombre_programa,
                'id_grado':programa.grado_academico.id,
                'grado_academico':programa.grado_academico.grado_academico,
                'id_asignacion':asignacionbutaca.id,
                'id_butaca':asignacionbutaca.butaca.id,
                'codigo_butaca':asignacionbutaca.butaca.codigo_butaca,
                'fila_butaca':asignacionbutaca.butaca.fila,
                'columna_butaca':asignacionbutaca.butaca.columna,
                'id_sala':asignacionbutaca.colacion.sala.id,
                'nombre_sala':asignacionbutaca.colacion.sala.nombre_sala
            }
        )