import os
from datetime import datetime

from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from drf_spectacular.utils import extend_schema


class EstadoView(APIView):

    permission_classes = [AllowAny]

    # Información mostrada en swagger
    @extend_schema(
            summary='API para obtener el estado de la aplicación',
            tags=['Estado'],
            )

    def get(self, request):
        now = datetime.now()

        return Response({
            'servicio': 'posgrado_backend',
            'version': '0.0.0',
            'entorno': os.getenv('DJANGO_ENV', 'development'),
            'estado': 'Servicio funcionando correctamente',
            'commit_sha': os.getenv('CI_COMMIT_SHORT_SHA'),
            'mensaje': os.getenv('CI_COMMIT_MESSAGE'),
            'branch': os.getenv('CI_COMMIT_REF_NAME'),
            'fecha': now.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3],
            'hora': int(now.timestamp() * 1000),
        })