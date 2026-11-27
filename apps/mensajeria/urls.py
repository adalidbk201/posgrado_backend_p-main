from rest_framework.routers import DefaultRouter
from .views import MensajeViewSet, ProfilePhotoView
from django.urls import path, include
from .views import (
    MensajeViewSet,
    ProfilePhotoView,
    ProfilePhotoUploadView
)
from .views import ComunicadoPhotoView

router = DefaultRouter()

router.register(r'mensajes', MensajeViewSet, basename='mensajes')
urlpatterns = [
    path('', include(router.urls)),

    # Subir fotografía
    path(
        'uploads/profile-photos/',
        ProfilePhotoUploadView.as_view(),
        name='profile-photo-upload'
    ),

    # Obtener fotografía
    path(
        'uploads/profile-photos/<str:filename>',
        ProfilePhotoView.as_view(),
        name='profile-photo'
    ),
    # Obtener fotografía de comunicado
    path(
        'uploads/comunicados/<str:filename>',
        ComunicadoPhotoView.as_view(),
        name='comunicado-photo'
    ),
]