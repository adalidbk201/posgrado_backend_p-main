from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import UsuarioViewSet, PerfilView

router = DefaultRouter()
router.register('usuarios', UsuarioViewSet, 'usuario')

urlpatterns = [
    path('usuarios/perfil/', PerfilView.as_view(), name='perfil')
] + router.urls