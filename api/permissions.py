"""Permisos por rol para la API (reutilizan la misma regla que las vistas web)."""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.permisos import es_administrador


class EsAdministrador(BasePermission):
    message = 'Solo el administrador puede realizar esta acción.'

    def has_permission(self, request, view):
        return es_administrador(request.user)


class EsAdministradorOSoloLectura(BasePermission):
    """Cualquier usuario autenticado puede consultar; solo el admin modifica."""
    message = 'Solo el administrador puede modificar libros.'

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return es_administrador(request.user)
