"""Vistas generales: página de inicio y páginas de error personalizadas."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.views.generic import TemplateView

from prestamos.models import Prestamo

from .permisos import es_administrador


class InicioView(LoginRequiredMixin, TemplateView):
    template_name = 'core/inicio.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        if es_administrador(self.request.user):
            contexto['prestamos_activos'] = Prestamo.objects.activos().count()
            contexto['prestamos_vencidos'] = Prestamo.objects.vencidos().count()
        else:
            contexto['mis_prestamos'] = (
                Prestamo.objects.activos().filter(usuario=self.request.user).select_related('libro')
            )
        return contexto


# --- Páginas de error ----------------------------------------------------------------
# Django las usa automáticamente cuando DEBUG=False (ver handler403/404/500
# en config/urls.py).

def error_403(request, exception=None):
    return render(request, 'errores/403.html', status=403)


def error_404(request, exception=None):
    return render(request, 'errores/404.html', status=404)


def error_500(request):
    # Sin contexto extra: si la base de datos falló, no debemos consultarla.
    return render(request, 'errores/500.html', status=500)
