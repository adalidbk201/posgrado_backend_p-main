# Ver si mantenerlo
from rest_framework.permissions import BasePermission


class EsAdministrador(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.tiene_rol('ADMINISTRADOR'))

class EsAdministradorOPropiaCuenta(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.user.tiene_rol('ADMINISTRADOR'):
            return True
        return obj.id == request.user.id
    