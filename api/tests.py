"""Pruebas de la API REST: autenticación, permisos por rol, libros, préstamos y devoluciones."""
from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from core.utilidades_pruebas import CONTRASENA_PRUEBA, crear_admin, crear_libro, crear_usuario
from libros.models import Libro
from prestamos import services as prestamos_services
from prestamos.models import Prestamo

URL_LIBROS = reverse('api:libro-list')
URL_PRESTAMOS = reverse('api:prestamo-list')
URL_DEVOLUCIONES = reverse('api:devolucion-list')


class AutenticacionApiTests(APITestCase):
    def test_sin_credenciales_responde_401(self):
        self.assertEqual(self.client.get(URL_LIBROS).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_obtener_token_y_usarlo(self):
        crear_usuario('lector')
        respuesta = self.client.post(reverse('api:token'),
                                     {'username': 'lector', 'password': CONTRASENA_PRUEBA})
        self.assertEqual(respuesta.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {respuesta.data["token"]}')
        self.assertEqual(self.client.get(URL_LIBROS).status_code, 200)

    def test_token_con_contrasena_incorrecta(self):
        crear_usuario('lector')
        respuesta = self.client.post(reverse('api:token'), {'username': 'lector', 'password': 'mala'})
        self.assertEqual(respuesta.status_code, 400)


class LibrosApiTests(APITestCase):
    def setUp(self):
        self.admin = crear_admin()
        self.regular = crear_usuario()
        self.libro = crear_libro(titulo='Pedro Páramo', autor='Juan Rulfo')

    def test_usuario_regular_consulta_y_busca(self):
        self.client.force_authenticate(self.regular)
        respuesta = self.client.get(URL_LIBROS, {'q': 'rulfo', 'campo': 'autor'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(respuesta.data['results'][0]['estado'], 'Disponible')

    def test_usuario_regular_no_puede_crear_editar_ni_borrar(self):
        self.client.force_authenticate(self.regular)
        url = reverse('api:libro-detail', args=[self.libro.pk])
        self.assertEqual(self.client.post(URL_LIBROS, {}).status_code, 403)
        self.assertEqual(self.client.patch(url, {'titulo': 'X'}).status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)

    def test_admin_crea_libro_con_isbn_con_guiones(self):
        self.client.force_authenticate(self.admin)
        respuesta = self.client.post(URL_LIBROS, {
            'titulo': 'Clean Code', 'autor': 'Robert C. Martin', 'isbn': '978-0-13-235088-4',
            'ejemplares_totales': 3,
        })
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        self.assertEqual(respuesta.data['isbn'], '9780132350884')
        self.assertEqual(respuesta.data['ejemplares_disponibles'], 3)

    def test_isbn_invalido_y_duplicado(self):
        self.client.force_authenticate(self.admin)
        base = {'titulo': 'T', 'autor': 'A', 'ejemplares_totales': 1}
        respuesta = self.client.post(URL_LIBROS, {**base, 'isbn': '9780132350885'})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('isbn', respuesta.data)
        respuesta = self.client.post(URL_LIBROS, {**base, 'isbn': self.libro.isbn})
        self.assertEqual(respuesta.status_code, 400)

    def test_admin_modifica_libro(self):
        self.client.force_authenticate(self.admin)
        url = reverse('api:libro-detail', args=[self.libro.pk])
        respuesta = self.client.patch(url, {'ejemplares_totales': 5})
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        self.assertEqual(respuesta.data['ejemplares_disponibles'], 5)

    def test_no_reduce_por_debajo_de_prestados(self):
        prestamos_services.registrar_prestamo(self.regular, self.libro)
        prestamos_services.registrar_prestamo(crear_usuario('otro'), self.libro)
        self.client.force_authenticate(self.admin)
        url = reverse('api:libro-detail', args=[self.libro.pk])
        respuesta = self.client.patch(url, {'ejemplares_totales': 1})
        self.assertEqual(respuesta.status_code, 400)

    def test_admin_borra_libro(self):
        self.client.force_authenticate(self.admin)
        respuesta = self.client.delete(reverse('api:libro-detail', args=[self.libro.pk]))
        self.assertEqual(respuesta.status_code, 204)
        self.assertFalse(Libro.objects.exists())

    def test_borrar_libro_prestado_responde_409(self):
        prestamos_services.registrar_prestamo(self.regular, self.libro)
        self.client.force_authenticate(self.admin)
        respuesta = self.client.delete(reverse('api:libro-detail', args=[self.libro.pk]))
        self.assertEqual(respuesta.status_code, 409)


class PrestamosApiTests(APITestCase):
    def setUp(self):
        self.admin = crear_admin()
        self.regular = crear_usuario()
        self.libro = crear_libro(ejemplares=1)

    def test_admin_registra_prestamo(self):
        self.client.force_authenticate(self.admin)
        respuesta = self.client.post(URL_PRESTAMOS, {'usuario': self.regular.pk, 'libro': self.libro.pk})
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        self.assertEqual(respuesta.data['estado'], 'activo')
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.ejemplares_disponibles, 0)

    def test_regla_de_negocio_responde_400_con_motivo(self):
        prestamos_services.registrar_prestamo(crear_usuario('otro'), self.libro)
        self.client.force_authenticate(self.admin)
        respuesta = self.client.post(URL_PRESTAMOS, {'usuario': self.regular.pk, 'libro': self.libro.pk})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('No hay ejemplares disponibles', respuesta.data['detail'])

    def test_usuario_regular_no_registra_prestamos(self):
        self.client.force_authenticate(self.regular)
        respuesta = self.client.post(URL_PRESTAMOS, {'usuario': self.regular.pk, 'libro': self.libro.pk})
        self.assertEqual(respuesta.status_code, 403)

    def test_usuario_regular_solo_ve_sus_prestamos(self):
        prestamos_services.registrar_prestamo(crear_usuario('otro'), self.libro)
        self.client.force_authenticate(self.regular)
        self.assertEqual(self.client.get(URL_PRESTAMOS).data['count'], 0)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(URL_PRESTAMOS).data['count'], 1)

    def test_filtro_vencidos(self):
        hoy = timezone.localdate()
        prestamos_services.registrar_prestamo(self.regular, self.libro, fecha_prestamo=hoy - timedelta(days=10),
                                              fecha_limite=hoy - timedelta(days=2))
        self.client.force_authenticate(self.admin)
        respuesta = self.client.get(URL_PRESTAMOS, {'estado': 'vencidos'})
        self.assertEqual(respuesta.data['count'], 1)
        self.assertTrue(respuesta.data['results'][0]['vencido'])


class DevolucionesApiTests(APITestCase):
    def setUp(self):
        self.admin = crear_admin()
        self.regular = crear_usuario()
        self.libro = crear_libro(ejemplares=1)
        hoy = timezone.localdate()
        self.prestamo = prestamos_services.registrar_prestamo(
            self.regular, self.libro, fecha_prestamo=hoy - timedelta(days=10),
            fecha_limite=hoy - timedelta(days=3))

    def test_admin_registra_devolucion_con_multa(self):
        self.client.force_authenticate(self.admin)
        respuesta = self.client.post(URL_DEVOLUCIONES, {'prestamo': self.prestamo.pk})
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        self.assertEqual(respuesta.data['dias_retraso'], 3)
        self.assertEqual(Decimal(respuesta.data['multa']), Decimal('30.00'))
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.ejemplares_disponibles, 1)

    def test_devolver_dos_veces_responde_400(self):
        self.client.force_authenticate(self.admin)
        self.client.post(URL_DEVOLUCIONES, {'prestamo': self.prestamo.pk})
        respuesta = self.client.post(URL_DEVOLUCIONES, {'prestamo': self.prestamo.pk})
        self.assertEqual(respuesta.status_code, 400)

    def test_usuario_regular_no_registra_devoluciones_pero_ve_las_suyas(self):
        self.client.force_authenticate(self.regular)
        self.assertEqual(self.client.post(URL_DEVOLUCIONES, {'prestamo': self.prestamo.pk}).status_code, 403)
        prestamos_services.registrar_devolucion(self.prestamo)
        respuesta = self.client.get(URL_DEVOLUCIONES)
        self.assertEqual(respuesta.data['count'], 1)
        self.assertEqual(Prestamo.objects.devueltos().count(), 1)

    def test_token_de_admin_funciona_en_devoluciones(self):
        token = Token.objects.create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        respuesta = self.client.post(URL_DEVOLUCIONES, {'prestamo': self.prestamo.pk}, format='json')
        self.assertEqual(respuesta.status_code, 201)
