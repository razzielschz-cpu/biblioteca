"""Pruebas de las páginas de error personalizadas y la protección CSRF."""
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from . import views
from .utilidades_pruebas import CONTRASENA_PRUEBA, crear_usuario


class PaginasDeErrorTests(TestCase):
    def test_404_personalizado(self):
        respuesta = self.client.get('/esta-pagina-no-existe/')
        self.assertEqual(respuesta.status_code, 404)
        self.assertTemplateUsed(respuesta, 'errores/404.html')
        self.assertContains(respuesta, 'Página no encontrada', status_code=404)

    def test_500_personalizado(self):
        respuesta = views.error_500(RequestFactory().get('/'))
        self.assertEqual(respuesta.status_code, 500)
        self.assertIn('Error interno del servidor', respuesta.content.decode())

    def test_403_personalizado(self):
        request = RequestFactory().get('/')
        request.user = crear_usuario()
        respuesta = views.error_403(request)
        self.assertEqual(respuesta.status_code, 403)
        self.assertIn('Acceso denegado', respuesta.content.decode())


class CargarEjemploTests(TestCase):
    def test_carga_datos_y_no_duplica(self):
        from io import StringIO

        from django.core.management import call_command

        from libros.models import Libro
        from prestamos.models import Prestamo
        from usuarios.models import Usuario

        call_command('cargar_ejemplo', stdout=StringIO())
        call_command('cargar_ejemplo', stdout=StringIO())  # segunda vez: no duplica
        self.assertEqual(Usuario.objects.count(), 5)
        self.assertEqual(Libro.objects.count(), 13)
        self.assertEqual(Prestamo.objects.count(), 13)
        self.assertEqual(Prestamo.objects.vencidos().count(), 1)
        self.assertEqual(Prestamo.objects.filter(dias_retraso__gt=0).count(), 3)
        self.assertTrue(Usuario.objects.get(username='admin').es_administrador)
        self.assertTrue(Usuario.objects.get(username='ana').check_password('LectorDemo2026'))


class CSRFTests(TestCase):
    def test_formulario_sin_token_csrf_es_rechazado(self):
        crear_usuario('lector')
        cliente = Client(enforce_csrf_checks=True)
        respuesta = cliente.post(reverse('usuarios:login'),
                                 {'username': 'lector', 'password': CONTRASENA_PRUEBA})
        self.assertEqual(respuesta.status_code, 403)
