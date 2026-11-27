from rest_framework.routers import DefaultRouter
from .views import ProgramaViewSet, GradoAcademicoViewSet, PersonaViewSet, MencionViewSet

router = DefaultRouter()
router.register('programas', ProgramaViewSet, basename='programa')
router.register('persona', PersonaViewSet, basename='persona')
router.register('grados', GradoAcademicoViewSet, basename='grado')
router.register('menciones', MencionViewSet, basename='mencion')

urlpatterns = router.urls