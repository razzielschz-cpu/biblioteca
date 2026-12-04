"""Vistas web del módulo de libros."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from core.permisos import AdministradorRequeridoMixin, es_administrador

from . import services
from .forms import BusquedaLibroForm, LibroForm
from .models import Libro


class LibroListaView(LoginRequiredMixin, ListView):
    """Catálogo con búsqueda. Todos los usuarios con sesión pueden consultarlo."""
    template_name = 'libros/lista.html'
    context_object_name = 'libros'
    paginate_by = 15

    def get_queryset(self):
        self.busqueda = BusquedaLibroForm(self.request.GET or None)
        texto, campo = '', 'todos'
        if self.busqueda.is_valid():
            texto = self.busqueda.cleaned_data['q']
            campo = self.busqueda.cleaned_data['campo'] or 'todos'
        return services.buscar_libros(
            texto, campo, incluir_inactivos=es_administrador(self.request.user)
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['busqueda'] = self.busqueda
        return contexto


class LibroDetalleView(LoginRequiredMixin, DetailView):
    model = Libro
    template_name = 'libros/detalle.html'
    context_object_name = 'libro'

    def get_queryset(self):
        if es_administrador(self.request.user):
            return Libro.objects.all()
        return Libro.objects.filter(activo=True)


class LibroCrearView(AdministradorRequeridoMixin, CreateView):
    form_class = LibroForm
    template_name = 'libros/formulario.html'
    extra_context = {'titulo': 'Nuevo libro'}

    def form_valid(self, form):
        libro = services.crear_libro(form.cleaned_data)
        messages.success(self.request, f'Libro "{libro.titulo}" registrado.')
        return redirect('libros:detalle', pk=libro.pk)


class LibroEditarView(AdministradorRequeridoMixin, UpdateView):
    model = Libro
    form_class = LibroForm
    template_name = 'libros/formulario.html'
    extra_context = {'titulo': 'Editar libro'}

    def form_valid(self, form):
        try:
            libro = services.actualizar_libro(self.object.pk, form.cleaned_data)
        except services.LibroError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(self.request, f'Libro "{libro.titulo}" actualizado.')
        return redirect('libros:detalle', pk=libro.pk)


class LibroBajaView(AdministradorRequeridoMixin, DetailView):
    """GET: pide confirmación. POST: da de baja el libro."""
    model = Libro
    template_name = 'libros/confirmar_baja.html'
    context_object_name = 'libro'

    def post(self, request, pk):
        libro = get_object_or_404(Libro, pk=pk)
        try:
            resultado = services.dar_de_baja(libro.pk)
        except services.LibroError as error:
            messages.error(request, str(error))
            return redirect('libros:detalle', pk=pk)
        if resultado == 'eliminado':
            messages.success(request, f'Libro "{libro.titulo}" eliminado del catálogo.')
        else:
            messages.success(request, f'Libro "{libro.titulo}" dado de baja (se conserva su historial).')
        return redirect('libros:lista')


class LibroReactivarView(AdministradorRequeridoMixin, View):
    http_method_names = ['post']

    def post(self, request, pk):
        libro = get_object_or_404(Libro, pk=pk)
        services.reactivar(libro.pk)
        messages.success(request, f'Libro "{libro.titulo}" reactivado.')
        return redirect(reverse('libros:detalle', args=[pk]))


class InventarioView(AdministradorRequeridoMixin, TemplateView):
    template_name = 'libros/inventario.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(services.inventario())
        return contexto
