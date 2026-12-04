"""Vistas de reportes (descarga en PDF/Excel) y estadísticas."""
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from core.permisos import AdministradorRequeridoMixin

from . import services
from .forms import HistorialUsuarioForm, RangoFechasForm, RangoFechasOpcionalForm, SinFiltrosForm
from .generadores import GENERADORES

# Registro de reportes: tipo -> (formulario de filtros, función que arma el reporte).
# Para agregar un reporte nuevo basta con agregar una línea aquí.
REPORTES = {
    'mas-prestados': (RangoFechasOpcionalForm,
                      lambda d: services.libros_mas_prestados(d.get('desde'), d.get('hasta'))),
    'movimientos': (RangoFechasForm,
                    lambda d: services.prestamos_y_devoluciones(d['desde'], d['hasta'])),
    'vencidos': (SinFiltrosForm, lambda d: services.prestamos_vencidos()),
    'historial': (HistorialUsuarioForm, lambda d: services.historial_usuario(d['usuario'])),
}


class ReportesIndexView(AdministradorRequeridoMixin, TemplateView):
    template_name = 'reportes/index.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        hoy = timezone.localdate()
        contexto['form_mas_prestados'] = RangoFechasOpcionalForm()
        contexto['form_movimientos'] = RangoFechasForm(initial={'desde': hoy.replace(day=1), 'hasta': hoy})
        contexto['form_historial'] = HistorialUsuarioForm()
        return contexto


class DescargarReporteView(AdministradorRequeridoMixin, View):
    """GET /reportes/<tipo>/<formato>/?filtros  ->  archivo PDF o Excel."""

    def get(self, request, tipo, formato):
        if tipo not in REPORTES or formato not in GENERADORES:
            raise Http404('Reporte o formato no existe.')
        clase_formulario, construir = REPORTES[tipo]
        formulario = clase_formulario(request.GET)
        if not formulario.is_valid():
            errores = '; '.join(e for lista in formulario.errors.values() for e in lista)
            messages.error(request, f'No se pudo generar el reporte: {errores}')
            return redirect('reportes:index')

        reporte = construir(formulario.cleaned_data)
        generador = GENERADORES[formato]
        respuesta = HttpResponse(generador.generar(reporte), content_type=generador.content_type)
        nombre = f'{reporte.nombre_archivo}.{generador.extension}'
        respuesta['Content-Disposition'] = f'attachment; filename="{nombre}"'
        return respuesta


class EstadisticasView(AdministradorRequeridoMixin, TemplateView):
    template_name = 'reportes/estadisticas.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(services.estadisticas())
        return contexto
