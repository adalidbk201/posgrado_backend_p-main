from django.urls import path
from .views import LoginView, RefreshTokenView, ActivarCuentaView, CsrfTokenView, LogoutView

urlpatterns = [
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('refresh/', RefreshTokenView.as_view(), name='refresh'),
    path('activar-cuenta/', ActivarCuentaView.as_view(), name='activar-cuenta'),
    path('csrf/', CsrfTokenView.as_view(), name='csrf'),
]