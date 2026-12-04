from django.urls import path

from . import views

app_name = 'prestamos'

urlpatterns = [
    path('', views.PrestamoListaView.as_view(), name='lista'),
    path('nuevo/', views.PrestamoCrearView.as_view(), name='crear'),
    path('<int:pk>/devolver/', views.DevolucionView.as_view(), name='devolver'),
    path('configuracion/', views.ConfiguracionView.as_view(), name='configuracion'),
]
