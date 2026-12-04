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


class CSRFTests(TestCase):
    def test_formulario_sin_token_csrf_es_rechazado(self):
        crear_usuario('lector')
        cliente = Client(enforce_csrf_checks=True)
        respuesta = cliente.post(reverse('usuarios:login'),
                                 {'username': 'lector', 'password': CONTRASENA_PRUEBA})
        self.assertEqual(respuesta.status_code, 403)
