from django.urls import path

from . import views

app_name = 'usuarios'

urlpatterns = [
    path('cuentas/login/', views.IniciarSesionView.as_view(), name='login'),
    path('cuentas/logout/', views.CerrarSesionView.as_view(), name='logout'),
    path('cuentas/registro/', views.RegistroView.as_view(), name='registro'),
    path('cuentas/contrasena/', views.CambiarContrasenaView.as_view(), name='cambiar_contrasena'),
    path('usuarios/', views.UsuarioListaView.as_view(), name='lista'),
    path('usuarios/nuevo/', views.UsuarioCrearView.as_view(), name='crear'),
    path('usuarios/<int:pk>/editar/', views.UsuarioEditarView.as_view(), name='editar'),
    path('usuarios/<int:pk>/estado/', views.UsuarioCambiarEstadoView.as_view(), name='cambiar_estado'),
    path('usuarios/<int:pk>/eliminar/', views.UsuarioEliminarView.as_view(), name='eliminar'),
]
