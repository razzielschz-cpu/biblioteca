from django.urls import path

from . import views

app_name = 'reportes'

urlpatterns = [
    path('', views.ReportesIndexView.as_view(), name='index'),
    path('estadisticas/', views.EstadisticasView.as_view(), name='estadisticas'),
    path('<slug:tipo>/<slug:formato>/', views.DescargarReporteView.as_view(), name='descargar'),
]
