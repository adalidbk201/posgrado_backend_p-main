from rest_framework.routers import DefaultRouter
from .views import SalaViewSet, NivelViewSet, ButacaViewSet, ColacionViewSet, AsignacionButacaViewSet, AsistenciaViewSet, ComunicadoViewSet

router = DefaultRouter()
router.register('salas', SalaViewSet, 'sala')
router.register('niveles', NivelViewSet, 'nivel')
router.register('butacas', ButacaViewSet, 'butaca')
router.register('colaciones', ColacionViewSet, 'colacion')
router.register('asignacion-butaca', AsignacionButacaViewSet, 'asignacion_butaca')
router.register('asistencias', AsistenciaViewSet, 'asistencia')
router.register('comunicados', ComunicadoViewSet, 'comunicado')

urlpatterns = router.urls