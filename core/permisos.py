"""
Permisos por rol reutilizables en todas las vistas web (principio DRY).

- Si el visitante no ha iniciado sesión -> se le manda a la página de login.
- Si inició sesión pero no es administrador -> error 403 (prohibido).
"""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


def es_administrador(usuario):
    """True si el usuario autenticado tiene rol de administrador."""
    return bool(usuario and usuario.is_authenticated and usuario.es_administrador)


class AdministradorRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Para vistas basadas en clases que solo puede usar el administrador."""

    def test_func(self):
        return es_administrador(self.request.user)

    def handle_no_permission(self):
        # Usuario con sesión pero sin permiso: 403. Sin sesión: login.
        self.raise_exception = self.request.user.is_authenticated
        return super().handle_no_permission()
