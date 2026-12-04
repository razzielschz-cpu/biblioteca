"""Rutas principales del proyecto: cada módulo agrega las suyas."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    path('', include('usuarios.urls')),
    path('libros/', include('libros.urls')),
    path('prestamos/', include('prestamos.urls')),
    path('reportes/', include('reportes.urls')),
    path('api/', include('api.urls')),
]

# Páginas de error personalizadas (se usan cuando DEBUG=False).
handler403 = 'core.views.error_403'
handler404 = 'core.views.error_404'
handler500 = 'core.views.error_500'
