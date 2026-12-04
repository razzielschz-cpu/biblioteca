"""Pruebas de páginas de error, CSRF, datos de ejemplo y modo de configuración."""
import importlib.util
import os
import subprocess
import sys

from django.conf import settings
from django.test import Client, RequestFactory, SimpleTestCase, TestCase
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


class ModoConfiguracionTests(SimpleTestCase):
    """
    Carga config/settings.py en otro proceso de Python con distintas variables de
    entorno, para comprobar qué base de datos elige.
    """

    CODIGO = (
        'import django; django.setup(); from django.conf import settings; '
        "print('MOTOR=' + settings.DATABASES['default']['ENGINE']); "
        "print('NOMBRE=' + str(settings.DATABASES['default']['NAME']))"
    )

    def ejecutar(self, codigo=None, **variables):
        entorno = {k: v for k, v in os.environ.items()
                   if k not in ('BIBLIOTECA_SIN_AVISO', 'RUN_MAIN')}
        entorno.update(DJANGO_SETTINGS_MODULE='config.settings', PYTHONIOENCODING='utf-8',
                       **variables)
        return subprocess.run([sys.executable, '-c', codigo or self.CODIGO],
                              cwd=settings.BASE_DIR, env=entorno, capture_output=True,
                              text=True, encoding='utf-8', timeout=120)

    def test_sin_db_name_usa_sqlite_y_muestra_aviso(self):
        resultado = self.ejecutar(DB_NAME='')
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn('MOTOR=django.db.backends.sqlite3', resultado.stdout)
        self.assertTrue(resultado.stdout.strip().endswith('db.sqlite3'))
        self.assertIn('AVISO', resultado.stderr)
        self.assertIn('SQLite', resultado.stderr)

    def test_con_db_name_usa_mariadb_sin_aviso(self):
        if importlib.util.find_spec('MySQLdb') is None:
            self.skipTest('mysqlclient no está instalado en este entorno')
        resultado = self.ejecutar(DB_NAME='biblioteca', DB_USER='usuario', DB_PASSWORD='x',
                                  SECRET_KEY='clave-falsa-para-la-prueba')
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn('MOTOR=django.db.backends.mysql', resultado.stdout)
        self.assertNotIn('AVISO', resultado.stderr)

    def test_modo_mariadb_sin_driver_explica_que_instalar(self):
        # sys.modules['MySQLdb'] = None hace que "import MySQLdb" falle, como en
        # una PC donde no se instaló mysqlclient.
        codigo = "import sys; sys.modules['MySQLdb'] = None; " + self.CODIGO
        resultado = self.ejecutar(codigo, DB_NAME='biblioteca', DB_USER='usuario',
                                  DB_PASSWORD='x', SECRET_KEY='clave-falsa-para-la-prueba')
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn('requirements-mariadb.txt', resultado.stderr)


class CSRFTests(TestCase):
    def test_formulario_sin_token_csrf_es_rechazado(self):
        crear_usuario('lector')
        cliente = Client(enforce_csrf_checks=True)
        respuesta = cliente.post(reverse('usuarios:login'),
                                 {'username': 'lector', 'password': CONTRASENA_PRUEBA})
        self.assertEqual(respuesta.status_code, 403)
