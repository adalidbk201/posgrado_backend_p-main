from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

MENSAJES = {
    'list': 'Listado obtenido correctamente',
    'detail': 'Registro obtenido correctamente',
    'create': 'Registro creado correctamente',
    'update': 'Registro actualizado correctamente',
    'delete': 'Registro eliminado correctamente',
    'activate': 'Registro activado correctamente',
    'deactivate': 'Registro desactivado correctamente',
}


class RespuestaEstandarMixin:

    def _wrap(self, datos, mensaje, status_code=200):
        cuerpo = {'Status': status_code, 'Message': mensaje, 'Data': datos}
        return Response(cuerpo, status=status_code)

    def _wrap_error(self, mensaje, errores, status_code=400):
        cuerpo = {'Status': status_code, 'Message': mensaje, 'Data': None, 'Errores': errores}
        return Response(cuerpo, status=status_code)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated = self.paginator.get_paginated_response(serializer.data)
            return self._wrap(paginated.data, MENSAJES['list'])
        serializer = self.get_serializer(queryset, many=True)
        return self._wrap(serializer.data, MENSAJES['list'])

    def retrieve(self, request, *args, **kwargs):
        respuesta = super().retrieve(request, *args, **kwargs)
        return self._wrap(respuesta.data, MENSAJES['detail'])

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return self._wrap_error('Error de validación', serializer.errors)
        self.perform_create(serializer)
        return self._wrap(serializer.data, MENSAJES['create'], status_code=201)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        if not serializer.is_valid():
            return self._wrap_error('Error de validación', serializer.errors)
        self.perform_update(serializer)
        return self._wrap(serializer.data, MENSAJES['update'])

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.estado = 'INACTIVO'
        instance.usuario_modificacion = request.user
        instance.save()
        return self._wrap(None, MENSAJES['delete'], status_code=200)
    
    def perform_create(self, serializer):
        serializer.save(
            usuario_creacion=self.request.user,
            usuario_modificacion=self.request.user,
            estado='ACTIVO',
            transaccion='CREACION'
        )

    def perform_update(self, serializer):
        serializer.save(
            usuario_modificacion=self.request.user,
            transaccion='MODIFICACION'
        )