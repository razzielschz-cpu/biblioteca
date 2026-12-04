"""Pruebas del módulo de libros: ISBN, alta/baja/modificación, búsqueda y permisos."""
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.utilidades_pruebas import crear_admin, crear_libro, crear_usuario

from . import services
from .forms import LibroForm
from .models import Libro
from .validators import es_isbn10_valido, es_isbn13_valido, normalizar_isbn, validar_isbn


class ValidacionIsbnTests(SimpleTestCase):
    def test_normalizar_quita_guiones_y_espacios(self):
        self.assertEqual(normalizar_isbn(' 0-201-61622-x '), '020161622X')

    def test_isbn10_validos(self):
        for isbn in ('0306406152', '020161622X', '0201633612'):
            with self.subTest(isbn=isbn):
                self.assertTrue(es_isbn10_valido(isbn))

    def test_isbn10_con_verificador_incorrecto(self):
        self.assertFalse(es_isbn10_valido('0306406153'))

    def test_isbn10_con_x_en_medio_es_invalido(self):
        self.assertFalse(es_isbn10_valido('03064X6152'))

    def test_isbn13_validos(self):
        for isbn in ('9780306406157', '9780132350884', '9780262033848'):
            with self.subTest(isbn=isbn):
                self.assertTrue(es_isbn13_valido(isbn))

    def test_isbn13_con_verificador_incorrecto(self):
        self.assertFalse(es_isbn13_valido('9780306406158'))

    def test_isbn13_debe_empezar_con_978_o_979(self):
        # 1234567890128 tiene suma correcta pero un prefijo no válido.
        self.assertFalse(es_isbn13_valido('1234567890128'))

    def test_validar_isbn_acepta_guiones(self):
        validar_isbn('978-0-306-40615-7')
        validar_isbn('0-306-40615-2')

    def test_validar_isbn_mensajes(self):
        casos = {
            '12345': 'isbn_longitud',
            '97803064061AB': 'isbn_formato',
            '9780306406158': 'isbn_verificador',
            '0306406153': 'isbn_verificador',
        }
        for isbn, codigo in casos.items():
            with self.subTest(isbn=isbn):
                with self.assertRaises(ValidationError) as contexto:
                    validar_isbn(isbn)
                self.assertEqual(contexto.exception.code, codigo)


class LibroFormTests(TestCase):
    datos = {'titulo': 'Cien años de soledad', 'autor': 'Gabriel García Márquez',
             'isbn': '978-0-306-40615-7', 'editorial': 'Sudamericana',
             'anio_publicacion': 1967, 'ejemplares_totales': 3}

    def test_formulario_valido_normaliza_isbn(self):
        form = LibroForm(data=self.datos)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['isbn'], '9780306406157')

    def test_isbn_invalido(self):
        form = LibroForm(data={**self.datos, 'isbn': '978-0-306-40615-8'})
        self.assertFalse(form.is_valid())
        self.assertIn('isbn', form.errors)

    def test_isbn_duplicado(self):
        crear_libro(isbn='9780306406157')
        form = LibroForm(data=self.datos)
        self.assertFalse(form.is_valid())
        self.assertIn('isbn', form.errors)

    def test_anio_futuro(self):
        form = LibroForm(data={**self.datos, 'anio_publicacion': 2099})
        self.assertFalse(form.is_valid())

    def test_ejemplares_minimo_uno(self):
        form = LibroForm(data={**self.datos, 'ejemplares_totales': 0})
        self.assertFalse(form.is_valid())

    def test_titulo_y_autor_obligatorios(self):
        form = LibroForm(data={**self.datos, 'titulo': '', 'autor': ''})
        self.assertFalse(form.is_valid())
        self.assertIn('titulo', form.errors)
        self.assertIn('autor', form.errors)


class ServiciosLibroTests(TestCase):
    def test_crear_libro_todos_disponibles(self):
        libro = services.crear_libro({'titulo': 'T', 'autor': 'A', 'isbn': '0306406152',
                                      'ejemplares_totales': 4})
        self.assertEqual(libro.ejemplares_disponibles, 4)
        self.assertEqual(libro.estado, 'Disponible')

    def test_aumentar_ejemplares_aumenta_disponibles(self):
        libro = crear_libro(ejemplares=3)
        Libro.objects.filter(pk=libro.pk).update(ejemplares_disponibles=1)  # 2 prestados
        libro = services.actualizar_libro(libro.pk, {'ejemplares_totales': 5})
        self.assertEqual(libro.ejemplares_disponibles, 3)
        self.assertEqual(libro.ejemplares_prestados, 2)

    def test_no_se_puede_bajar_total_por_debajo_de_prestados(self):
        libro = crear_libro(ejemplares=3)
        Libro.objects.filter(pk=libro.pk).update(ejemplares_disponibles=0)  # 3 prestados
        with self.assertRaises(services.LibroError):
            services.actualizar_libro(libro.pk, {'ejemplares_totales': 2})

    def test_estado_prestado_cuando_no_hay_disponibles(self):
        libro = crear_libro(ejemplares=1)
        libro.ejemplares_disponibles = 0
        self.assertEqual(libro.estado, 'Prestado')

    def test_baja_sin_historial_elimina(self):
        libro = crear_libro()
        self.assertEqual(services.dar_de_baja(libro.pk), 'eliminado')
        self.assertFalse(Libro.objects.filter(pk=libro.pk).exists())

    def test_baja_con_ejemplares_prestados_no_se_permite(self):
        libro = crear_libro(ejemplares=2)
        Libro.objects.filter(pk=libro.pk).update(ejemplares_disponibles=1)
        with self.assertRaises(services.LibroError):
            services.dar_de_baja(libro.pk)

    def test_busqueda_por_titulo_autor_e_isbn(self):
        crear_libro(isbn='9780306406157', titulo='Pedro Páramo', autor='Juan Rulfo')
        crear_libro(isbn='9780132350884', titulo='Clean Code', autor='Robert C. Martin')
        self.assertEqual(services.buscar_libros('páramo', 'titulo').count(), 1)
        self.assertEqual(services.buscar_libros('martin', 'autor').count(), 1)
        self.assertEqual(services.buscar_libros('978-0-13', 'isbn').count(), 1)
        self.assertEqual(services.buscar_libros('rulfo').count(), 1)
        self.assertEqual(services.buscar_libros('').count(), 2)

    def test_busqueda_excluye_inactivos_para_usuarios(self):
        crear_libro(activo=False)
        self.assertEqual(services.buscar_libros('').count(), 0)
        self.assertEqual(services.buscar_libros('', incluir_inactivos=True).count(), 1)

    def test_inventario_totales(self):
        crear_libro(isbn='9780306406157', ejemplares=3)
        crear_libro(isbn='9780132350884', ejemplares=2)
        Libro.objects.filter(isbn='9780132350884').update(ejemplares_disponibles=0)
        datos = services.inventario()
        self.assertEqual(datos['ejemplares'], 5)
        self.assertEqual(datos['disponibles'], 3)
        self.assertEqual(datos['prestados'], 2)
        self.assertEqual(datos['agotados'], 1)


class VistasLibroTests(TestCase):
    def setUp(self):
        self.admin = crear_admin()
        self.regular = crear_usuario()
        self.libro = crear_libro()

    def test_usuario_regular_puede_consultar_y_buscar(self):
        self.client.force_login(self.regular)
        respuesta = self.client.get(reverse('libros:lista'), {'q': 'prueba', 'campo': 'titulo'})
        self.assertContains(respuesta, 'Libro de prueba')
        respuesta = self.client.get(reverse('libros:detalle', args=[self.libro.pk]))
        self.assertEqual(respuesta.status_code, 200)

    def test_usuario_regular_no_gestiona_libros(self):
        self.client.force_login(self.regular)
        for url in (reverse('libros:crear'), reverse('libros:editar', args=[self.libro.pk]),
                    reverse('libros:baja', args=[self.libro.pk]), reverse('libros:inventario')):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(reverse('libros:baja', args=[self.libro.pk])).status_code, 403)

    def test_admin_da_de_alta_libro(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post(reverse('libros:crear'), {
            'titulo': 'Rayuela', 'autor': 'Julio Cortázar', 'isbn': '0-201-61622-X',
            'editorial': '', 'anio_publicacion': '', 'ejemplares_totales': 2,
        })
        libro = Libro.objects.get(isbn='020161622X')
        self.assertRedirects(respuesta, reverse('libros:detalle', args=[libro.pk]))
        self.assertEqual(libro.ejemplares_disponibles, 2)

    def test_admin_modifica_libro(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('libros:editar', args=[self.libro.pk]), {
            'titulo': 'Título nuevo', 'autor': 'Autora Prueba', 'isbn': self.libro.isbn,
            'editorial': '', 'anio_publicacion': '', 'ejemplares_totales': 5,
        })
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.titulo, 'Título nuevo')
        self.assertEqual(self.libro.ejemplares_disponibles, 5)

    def test_admin_da_de_baja(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post(reverse('libros:baja', args=[self.libro.pk]))
        self.assertRedirects(respuesta, reverse('libros:lista'))
        self.assertFalse(Libro.objects.filter(pk=self.libro.pk).exists())

    def test_inventario_para_admin(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse('libros:inventario'))
        self.assertContains(respuesta, 'Libro de prueba')
