"""Vistas web del módulo de usuarios."""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from core.permisos import AdministradorRequeridoMixin

from . import services
from .forms import RegistroForm, UsuarioCreacionAdminForm, UsuarioEdicionForm
from .models import Usuario


# --- Sesión ----------------------------------------------------------------------------
class IniciarSesionView(auth_views.LoginView):
    template_name = 'usuarios/login.html'
    redirect_authenticated_user = True


class CerrarSesionView(auth_views.LogoutView):
    """Cierra la sesión (Django exige que sea con POST, por seguridad)."""


class CambiarContrasenaView(SuccessMessageMixin, auth_views.PasswordChangeView):
    template_name = 'usuarios/cambiar_contrasena.html'
    success_url = reverse_lazy('core:inicio')
    success_message = 'Tu contraseña se cambió correctamente.'


class RegistroView(CreateView):
    """Registro público: cualquier persona crea su cuenta de usuario regular."""
    form_class = RegistroForm
    template_name = 'usuarios/registro.html'
    success_url = reverse_lazy('core:inicio')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('core:inicio')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        login(self.request, self.object, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(self.request, f'¡Bienvenido(a), {self.object.first_name}! Tu cuenta fue creada.')
        return respuesta


# --- Administración de usuarios (solo administrador) ---------------------------------------
class UsuarioListaView(AdministradorRequeridoMixin, ListView):
    template_name = 'usuarios/lista.html'
    context_object_name = 'usuarios'
    paginate_by = 15

    def get_queryset(self):
        return services.buscar_usuarios(self.request.GET.get('q'), self.request.GET.get('rol'))

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['roles'] = Usuario.Rol.choices
        return contexto


class UsuarioCrearView(AdministradorRequeridoMixin, SuccessMessageMixin, CreateView):
    form_class = UsuarioCreacionAdminForm
    template_name = 'usuarios/formulario.html'
    success_url = reverse_lazy('usuarios:lista')
    success_message = 'Usuario "%(username)s" creado correctamente.'
    extra_context = {'titulo': 'Nuevo usuario'}


class UsuarioEditarView(AdministradorRequeridoMixin, SuccessMessageMixin, UpdateView):
    model = Usuario
    form_class = UsuarioEdicionForm
    template_name = 'usuarios/formulario.html'
    success_url = reverse_lazy('usuarios:lista')
    success_message = 'Usuario "%(username)s" actualizado.'
    extra_context = {'titulo': 'Editar usuario'}

    def form_valid(self, form):
        # Un administrador no puede quitarse a sí mismo el acceso.
        if self.object.pk == self.request.user.pk and (
            not form.cleaned_data['is_active']
            or form.cleaned_data['rol'] != Usuario.Rol.ADMINISTRADOR
        ):
            form.add_error(None, 'No puedes desactivarte ni quitarte el rol de administrador.')
            return self.form_invalid(form)
        return super().form_valid(form)


class UsuarioCambiarEstadoView(AdministradorRequeridoMixin, View):
    """Activa/desactiva un usuario (solo POST, con protección CSRF)."""
    http_method_names = ['post']

    def post(self, request, pk):
        usuario = get_object_or_404(Usuario, pk=pk)
        try:
            services.cambiar_estado(usuario, activo=not usuario.is_active, realizado_por=request.user)
            estado = 'activado' if usuario.is_active else 'desactivado'
            messages.success(request, f'Usuario "{usuario.username}" {estado}.')
        except services.UsuarioError as error:
            messages.error(request, str(error))
        return redirect('usuarios:lista')


class UsuarioEliminarView(AdministradorRequeridoMixin, DeleteView):
    model = Usuario
    template_name = 'usuarios/confirmar_eliminar.html'
    context_object_name = 'usuario_objetivo'
    success_url = reverse_lazy('usuarios:lista')

    def form_valid(self, form):
        usuario = self.get_object()
        try:
            services.eliminar_usuario(usuario, realizado_por=self.request.user)
            messages.success(self.request, f'Usuario "{usuario.username}" eliminado.')
        except services.UsuarioError as error:
            messages.error(self.request, str(error))
        return redirect(self.success_url)
