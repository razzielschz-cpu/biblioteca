"""Permisos por rol de las vistas web."""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


def es_administrador(usuario):
    return bool(usuario and usuario.is_authenticated and usuario.es_administrador)


class AdministradorRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return es_administrador(self.request.user)

    def handle_no_permission(self):
        # Usuario con sesión pero sin permiso: 403. Sin sesión: login.
        self.raise_exception = self.request.user.is_authenticated
        return super().handle_no_permission()
