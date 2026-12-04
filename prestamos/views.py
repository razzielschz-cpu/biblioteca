"""Vistas web de préstamos y devoluciones."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import FormView, ListView, UpdateView

from core.permisos import AdministradorRequeridoMixin, es_administrador

from . import services
from .forms import ConfiguracionForm, DevolucionForm, FiltroPrestamosForm, PrestamoForm
from .models import ConfiguracionBiblioteca, Prestamo


class PrestamoListaView(LoginRequiredMixin, ListView):
    """El administrador ve todos los préstamos; un usuario regular, solo los suyos."""
    template_name = 'prestamos/lista.html'
    context_object_name = 'prestamos'
    paginate_by = 20

    def get_queryset(self):
        self.filtros = FiltroPrestamosForm(self.request.GET or None)
        estado = texto = ''
        if self.filtros.is_valid():
            estado = self.filtros.cleaned_data['estado']
            texto = self.filtros.cleaned_data['q']
        usuario = None if es_administrador(self.request.user) else self.request.user
        return services.listar_prestamos(usuario=usuario, estado=estado, texto=texto)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['filtros'] = self.filtros
        contexto['titulo'] = 'Préstamos' if es_administrador(self.request.user) else 'Mis préstamos'
        return contexto


class PrestamoCrearView(AdministradorRequeridoMixin, FormView):
    form_class = PrestamoForm
    template_name = 'prestamos/formulario.html'

    def get_initial(self):
        # Permite abrir el formulario con el libro ya elegido (?libro=ID).
        inicial = super().get_initial()
        if self.request.GET.get('libro', '').isdigit():
            inicial['libro'] = self.request.GET['libro']
        return inicial

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['configuracion'] = ConfiguracionBiblioteca.obtener()
        return contexto

    def form_valid(self, form):
        try:
            prestamo = services.registrar_prestamo(
                form.cleaned_data['usuario'], form.cleaned_data['libro'],
                fecha_limite=form.cleaned_data['fecha_limite'], registrado_por=self.request.user,
            )
        except services.PrestamoError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(
            self.request,
            f'Préstamo registrado: "{prestamo.libro.titulo}" para {prestamo.usuario.nombre_completo}. '
            f'Fecha límite: {prestamo.fecha_limite:%d/%m/%Y}.',
        )
        return redirect('prestamos:lista')


class DevolucionView(AdministradorRequeridoMixin, FormView):
    form_class = DevolucionForm
    template_name = 'prestamos/devolucion.html'

    def dispatch(self, request, *args, **kwargs):
        self.prestamo = get_object_or_404(Prestamo.objects.select_related('libro', 'usuario'), pk=kwargs['pk'])
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['prestamo'] = self.prestamo
        return kwargs

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['prestamo'] = self.prestamo
        if self.prestamo.estado == Prestamo.Estado.ACTIVO:
            contexto['calculo'] = services.calcular_devolucion(self.prestamo)
        return contexto

    def form_valid(self, form):
        try:
            prestamo = services.registrar_devolucion(
                self.prestamo, fecha_devolucion=form.cleaned_data['fecha_devolucion']
            )
        except services.PrestamoError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        if prestamo.dias_retraso:
            messages.warning(
                self.request,
                f'Devolución registrada con {prestamo.dias_retraso} día(s) de retraso. '
                f'Multa: ${prestamo.multa}.',
            )
        else:
            messages.success(self.request, 'Devolución registrada a tiempo. Sin multa.')
        return redirect('prestamos:lista')


class ConfiguracionView(AdministradorRequeridoMixin, SuccessMessageMixin, UpdateView):
    form_class = ConfiguracionForm
    template_name = 'prestamos/configuracion.html'
    success_url = reverse_lazy('prestamos:configuracion')
    success_message = 'Configuración guardada.'

    def get_object(self, queryset=None):
        return ConfiguracionBiblioteca.obtener()
