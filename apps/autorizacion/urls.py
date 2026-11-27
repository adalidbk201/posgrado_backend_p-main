from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import RolViewSet, ModuloViewSet, CambiarRolView

router = DefaultRouter()
router.register('roles', RolViewSet, 'rol')
router.register('modulos', ModuloViewSet, 'modulo')

urlpatterns = router.urls + [
    path('cambiarRol/', CambiarRolView.as_view(), name='cambiar-rol'),
]