"""Vistas generales: página de inicio y páginas de error personalizadas."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.views.generic import TemplateView


class InicioView(LoginRequiredMixin, TemplateView):
    template_name = 'core/inicio.html'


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
