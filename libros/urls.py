from django.urls import path

from . import views

app_name = 'libros'

urlpatterns = [
    path('', views.LibroListaView.as_view(), name='lista'),
    path('nuevo/', views.LibroCrearView.as_view(), name='crear'),
    path('inventario/', views.InventarioView.as_view(), name='inventario'),
    path('<int:pk>/', views.LibroDetalleView.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.LibroEditarView.as_view(), name='editar'),
    path('<int:pk>/baja/', views.LibroBajaView.as_view(), name='baja'),
    path('<int:pk>/reactivar/', views.LibroReactivarView.as_view(), name='reactivar'),
]
