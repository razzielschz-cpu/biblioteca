"""Pruebas del módulo de usuarios: registro, validaciones, roles y sesión."""
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from core.utilidades_pruebas import CONTRASENA_PRUEBA, crear_admin, crear_usuario

from . import services
from .forms import RegistroForm
from .models import Usuario
from .validators import ComplejidadContrasenaValidator


def datos_registro(**cambios):
    datos = {
        'username': 'nuevo',
        'first_name': 'Nora',
        'last_name': 'Pérez',
        'email': 'nora@ejemplo.com',
        'telefono': '5512345678',
        'password1': 'Segura2026x',
        'password2': 'Segura2026x',
    }
    datos.update(cambios)
    return datos


class ValidadorContrasenaTests(TestCase):
    def setUp(self):
        self.validador = ComplejidadContrasenaValidator()

    def test_contrasena_segura_es_aceptada(self):
        self.validador.validate('Segura2026x')  # no debe lanzar error

    def test_contrasena_sin_mayuscula_es_rechazada(self):
        with self.assertRaises(ValidationError):
            self.validador.validate('segura2026x')

    def test_contrasena_sin_numero_es_rechazada(self):
        with self.assertRaises(ValidationError):
            self.validador.validate('SeguraSinNumero')

    def test_contrasena_sin_minuscula_es_rechazada(self):
        with self.assertRaises(ValidationError):
            self.validador.validate('SEGURA2026')


class RegistroFormTests(TestCase):
    def test_registro_valido(self):
        form = RegistroForm(data=datos_registro())
        self.assertTrue(form.is_valid(), form.errors)

    def test_correo_invalido(self):
        form = RegistroForm(data=datos_registro(email='no-es-correo'))
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_correo_duplicado_sin_importar_mayusculas(self):
        crear_usuario('existente', email='nora@ejemplo.com')
        form = RegistroForm(data=datos_registro(email='NORA@Ejemplo.com'))
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_campos_obligatorios(self):
        form = RegistroForm(data=datos_registro(first_name='', last_name='', email=''))
        self.assertFalse(form.is_valid())
        for campo in ('first_name', 'last_name', 'email'):
            self.assertIn(campo, form.errors)

    def test_contrasena_debil(self):
        form = RegistroForm(data=datos_registro(password1='abc', password2='abc'))
        self.assertFalse(form.is_valid())
        self.assertIn('password2', form.errors)

    def test_contrasenas_distintas(self):
        form = RegistroForm(data=datos_registro(password2='Otra2026xx'))
        self.assertFalse(form.is_valid())

    def test_telefono_invalido(self):
        form = RegistroForm(data=datos_registro(telefono='12ab'))
        self.assertFalse(form.is_valid())
        self.assertIn('telefono', form.errors)


class RegistroVistaTests(TestCase):
    def test_registro_crea_usuario_regular_e_inicia_sesion(self):
        # Aunque alguien intente mandar rol=admin, el registro público lo ignora.
        respuesta = self.client.post(reverse('usuarios:registro'), datos_registro(rol='admin'))
        self.assertRedirects(respuesta, reverse('core:inicio'))
        usuario = Usuario.objects.get(username='nuevo')
        self.assertEqual(usuario.rol, Usuario.Rol.USUARIO)
        self.assertFalse(usuario.es_administrador)
        self.assertTrue(usuario.check_password('Segura2026x'))
        self.assertEqual(int(self.client.session['_auth_user_id']), usuario.pk)

    def test_registro_invalido_no_crea_usuario(self):
        respuesta = self.client.post(reverse('usuarios:registro'), datos_registro(email='malo'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Usuario.objects.filter(username='nuevo').exists())


class ModeloUsuarioTests(TestCase):
    def test_superusuario_es_administrador(self):
        su = Usuario.objects.create_superuser('root', 'root@ejemplo.com', CONTRASENA_PRUEBA)
        self.assertTrue(su.es_administrador)
        self.assertEqual(su.rol, Usuario.Rol.ADMINISTRADOR)

    def test_rol_administrador_da_acceso_al_panel(self):
        admin = crear_admin()
        self.assertTrue(admin.is_staff)
        regular = crear_usuario()
        self.assertFalse(regular.is_staff)

    def test_correo_se_guarda_en_minusculas(self):
        usuario = crear_usuario('mayus', email='MAYUS@Ejemplo.COM')
        self.assertEqual(usuario.email, 'mayus@ejemplo.com')


class SesionTests(TestCase):
    def test_login_y_logout(self):
        crear_usuario('lector')
        respuesta = self.client.post(reverse('usuarios:login'),
                                     {'username': 'lector', 'password': CONTRASENA_PRUEBA})
        self.assertRedirects(respuesta, reverse('core:inicio'))
        respuesta = self.client.post(reverse('usuarios:logout'))
        self.assertRedirects(respuesta, reverse('usuarios:login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_usuario_inactivo_no_puede_entrar(self):
        crear_usuario('inactivo', is_active=False)
        respuesta = self.client.post(reverse('usuarios:login'),
                                     {'username': 'inactivo', 'password': CONTRASENA_PRUEBA})
        self.assertEqual(respuesta.status_code, 200)  # se queda en el login con error
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_inicio_requiere_sesion(self):
        respuesta = self.client.get(reverse('core:inicio'))
        self.assertRedirects(respuesta, reverse('usuarios:login') + '?next=/')


class PermisosPorRolTests(TestCase):
    def setUp(self):
        self.admin = crear_admin()
        self.regular = crear_usuario()

    def test_anonimo_es_enviado_al_login(self):
        respuesta = self.client.get(reverse('usuarios:lista'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('usuarios:login'), respuesta.url)

    def test_usuario_regular_recibe_403(self):
        self.client.force_login(self.regular)
        for nombre in ('usuarios:lista', 'usuarios:crear'):
            respuesta = self.client.get(reverse(nombre))
            self.assertEqual(respuesta.status_code, 403)
            self.assertTemplateUsed(respuesta, 'errores/403.html')
        respuesta = self.client.post(reverse('usuarios:cambiar_estado', args=[self.admin.pk]))
        self.assertEqual(respuesta.status_code, 403)

    def test_administrador_puede_ver_usuarios(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse('usuarios:lista'), {'q': 'lector'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'lector@ejemplo.com')


class GestionUsuariosTests(TestCase):
    def setUp(self):
        self.admin = crear_admin()
        self.client.force_login(self.admin)

    def test_admin_crea_usuario_con_rol(self):
        datos = datos_registro(username='bibliotecario', email='b@ejemplo.com',
                               rol=Usuario.Rol.ADMINISTRADOR, is_active='on')
        respuesta = self.client.post(reverse('usuarios:crear'), datos)
        self.assertRedirects(respuesta, reverse('usuarios:lista'))
        self.assertTrue(Usuario.objects.get(username='bibliotecario').es_administrador)

    def test_admin_edita_usuario(self):
        regular = crear_usuario()
        datos = {'username': 'lector', 'first_name': 'Nuevo', 'last_name': 'Nombre',
                 'email': 'otro@ejemplo.com', 'telefono': '', 'rol': 'usuario', 'is_active': 'on'}
        respuesta = self.client.post(reverse('usuarios:editar', args=[regular.pk]), datos)
        self.assertRedirects(respuesta, reverse('usuarios:lista'))
        regular.refresh_from_db()
        self.assertEqual(regular.first_name, 'Nuevo')
        self.assertEqual(regular.email, 'otro@ejemplo.com')

    def test_admin_no_puede_quitarse_el_rol(self):
        datos = {'username': 'admin', 'first_name': 'A', 'last_name': 'B',
                 'email': 'admin@ejemplo.com', 'telefono': '', 'rol': 'usuario', 'is_active': 'on'}
        respuesta = self.client.post(reverse('usuarios:editar', args=[self.admin.pk]), datos)
        self.assertEqual(respuesta.status_code, 200)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.es_administrador)

    def test_desactivar_y_activar(self):
        regular = crear_usuario()
        self.client.post(reverse('usuarios:cambiar_estado', args=[regular.pk]))
        regular.refresh_from_db()
        self.assertFalse(regular.is_active)
        self.client.post(reverse('usuarios:cambiar_estado', args=[regular.pk]))
        regular.refresh_from_db()
        self.assertTrue(regular.is_active)

    def test_no_puede_desactivarse_a_si_mismo(self):
        with self.assertRaises(services.UsuarioError):
            services.cambiar_estado(self.admin, activo=False, realizado_por=self.admin)

    def test_eliminar_usuario(self):
        regular = crear_usuario()
        respuesta = self.client.post(reverse('usuarios:eliminar', args=[regular.pk]))
        self.assertRedirects(respuesta, reverse('usuarios:lista'))
        self.assertFalse(Usuario.objects.filter(pk=regular.pk).exists())

    def test_no_puede_eliminarse_a_si_mismo(self):
        with self.assertRaises(services.UsuarioError):
            services.eliminar_usuario(self.admin, realizado_por=self.admin)

    def test_cambio_de_estado_solo_por_post(self):
        regular = crear_usuario()
        respuesta = self.client.get(reverse('usuarios:cambiar_estado', args=[regular.pk]))
        self.assertEqual(respuesta.status_code, 405)
