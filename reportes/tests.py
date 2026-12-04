"""Pruebas de reportes (consultas, PDF, Excel, permisos) y del flujo completo."""
from datetime import timedelta
from io import BytesIO

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from core.utilidades_pruebas import crear_admin, crear_libro, crear_usuario
from prestamos import services as prestamos_services
from prestamos.models import Prestamo

from . import services
from .generadores import GeneradorExcel, GeneradorPDF


def hace(dias):
    return timezone.localdate() - timedelta(days=dias)


def textos_excel(contenido):
    """Todos los valores de todas las hojas de un Excel, como texto."""
    libro = load_workbook(BytesIO(contenido))
    return [str(c.value) for hoja in libro.worksheets for fila in hoja.iter_rows() for c in fila
            if c.value is not None]


class DatosReporteMixin:
    def crear_datos(self):
        self.admin = crear_admin()
        self.ana = crear_usuario('ana', first_name='Ana', last_name='López')
        self.luis = crear_usuario('luis', first_name='Luis', last_name='Mora')
        self.popular = crear_libro(isbn='9780306406157', titulo='Libro Popular', ejemplares=3)
        self.otro = crear_libro(isbn='9780132350884', titulo='Libro & Otro <raro>', ejemplares=2)
        # Ana: préstamo devuelto tarde (2 días de retraso).
        p = prestamos_services.registrar_prestamo(self.ana, self.popular, fecha_prestamo=hace(30),
                                                  fecha_limite=hace(20))
        prestamos_services.registrar_devolucion(p, fecha_devolucion=hace(18))
        # Luis: préstamo vencido sin devolver.
        prestamos_services.registrar_prestamo(self.luis, self.popular, fecha_prestamo=hace(15),
                                              fecha_limite=hace(5))
        # Ana: préstamo activo a tiempo.
        prestamos_services.registrar_prestamo(self.ana, self.otro)


class ServiciosReporteTests(DatosReporteMixin, TestCase):
    def setUp(self):
        self.crear_datos()

    def test_libros_mas_prestados(self):
        filas = services.libros_mas_prestados().secciones[0].filas
        self.assertEqual(filas[0][1], 'Libro Popular')
        self.assertEqual(filas[0][4], 2)
        self.assertEqual(filas[1][4], 1)

    def test_libros_mas_prestados_por_rango(self):
        filas = services.libros_mas_prestados(desde=hace(1), hasta=timezone.localdate()).secciones[0].filas
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0][1], 'Libro & Otro <raro>')

    def test_prestamos_y_devoluciones_por_rango(self):
        reporte = services.prestamos_y_devoluciones(hace(31), hace(10))
        prestamos, devoluciones = reporte.secciones
        self.assertEqual(len(prestamos.filas), 2)
        self.assertEqual(len(devoluciones.filas), 1)
        self.assertEqual(devoluciones.filas[0][5], 2)        # días de retraso
        self.assertEqual(devoluciones.pie[6], 20.0)          # 2 días x $10

    def test_prestamos_vencidos(self):
        filas = services.prestamos_vencidos().secciones[0].filas
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0][1], 'Luis Mora')
        self.assertEqual(filas[0][5], 5)

    def test_historial_usuario(self):
        reporte = services.historial_usuario(self.ana)
        self.assertEqual(len(reporte.secciones[0].filas), 2)
        self.assertIn('Ana López', reporte.titulo)

    def test_estadisticas(self):
        datos = services.estadisticas()
        self.assertEqual(datos['prestamos_activos'], 2)
        self.assertEqual(datos['prestamos_vencidos'], 1)
        self.assertEqual(datos['top_libros'][0]['porcentaje'], 100)
        self.assertEqual(len(datos['por_mes']), 6)
        # Los 3 préstamos de prueba son de los últimos 30 días.
        self.assertEqual(sum(m['total'] for m in datos['por_mes']), 3)


class GeneradoresTests(DatosReporteMixin, TestCase):
    def setUp(self):
        self.crear_datos()
        self.reporte = services.prestamos_y_devoluciones(hace(31), timezone.localdate())

    def test_pdf_valido(self):
        contenido = GeneradorPDF().generar(self.reporte)
        self.assertTrue(contenido.startswith(b'%PDF'))
        self.assertGreater(len(contenido), 1000)

    def test_excel_valido_con_datos(self):
        contenido = GeneradorExcel().generar(self.reporte)
        libro = load_workbook(BytesIO(contenido))
        self.assertEqual(len(libro.worksheets), 2)  # una hoja por sección
        textos = textos_excel(contenido)
        self.assertIn('Libro & Otro <raro>', textos)
        self.assertIn('Ana López', textos)

    def test_reporte_vacio_no_falla(self):
        vacio = services.prestamos_vencidos(hoy=hace(100))
        self.assertTrue(GeneradorPDF().generar(vacio).startswith(b'%PDF'))
        self.assertIn('Sin registros.', textos_excel(GeneradorExcel().generar(vacio)))


class VistasReporteTests(DatosReporteMixin, TestCase):
    def setUp(self):
        self.crear_datos()

    def test_descarga_de_todos_los_reportes_en_ambos_formatos(self):
        self.client.force_login(self.admin)
        parametros = {
            'mas-prestados': {},
            'movimientos': {'desde': hace(31).isoformat(), 'hasta': timezone.localdate().isoformat()},
            'vencidos': {},
            'historial': {'usuario': self.ana.pk},
        }
        tipos_contenido = {'pdf': 'application/pdf', 'excel': GeneradorExcel.content_type}
        for tipo, datos in parametros.items():
            for formato, content_type in tipos_contenido.items():
                with self.subTest(tipo=tipo, formato=formato):
                    respuesta = self.client.get(reverse('reportes:descargar', args=[tipo, formato]), datos)
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertEqual(respuesta['Content-Type'], content_type)
                    self.assertIn('attachment', respuesta['Content-Disposition'])

    def test_rango_invertido_muestra_error(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse('reportes:descargar', args=['movimientos', 'pdf']),
                                    {'desde': timezone.localdate().isoformat(), 'hasta': hace(5).isoformat()})
        self.assertRedirects(respuesta, reverse('reportes:index'))

    def test_tipo_inexistente_404(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse('reportes:descargar', args=['inventado', 'pdf']))
        self.assertEqual(respuesta.status_code, 404)

    def test_usuario_regular_no_accede(self):
        self.client.force_login(self.ana)
        for url in (reverse('reportes:index'), reverse('reportes:estadisticas'),
                    reverse('reportes:descargar', args=['vencidos', 'pdf'])):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_paginas_de_reportes_y_estadisticas(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('reportes:index')).status_code, 200)
        respuesta = self.client.get(reverse('reportes:estadisticas'))
        self.assertContains(respuesta, 'Libro Popular')


class FlujoCompletoTests(TestCase):
    """Registro de usuario -> préstamo -> devolución -> reporte, todo por la web."""

    def test_flujo_completo(self):
        admin = crear_admin()
        libro = crear_libro(titulo='El Principito', ejemplares=1)

        # 1. Una persona se registra sola en el sistema.
        self.client.post(reverse('usuarios:registro'), {
            'username': 'sofia', 'first_name': 'Sofía', 'last_name': 'Ramírez',
            'email': 'sofia@ejemplo.com', 'telefono': '', 'password1': 'Lectora2026x',
            'password2': 'Lectora2026x',
        })
        sofia = admin.__class__.objects.get(username='sofia')
        self.client.post(reverse('usuarios:logout'))

        # 2. El administrador registra el préstamo.
        self.client.force_login(admin)
        self.client.post(reverse('prestamos:crear'), {
            'usuario': sofia.pk, 'libro': libro.pk,
            'fecha_limite': (timezone.localdate() + timedelta(days=7)).isoformat(),
        })
        prestamo = Prestamo.objects.get(usuario=sofia)
        libro.refresh_from_db()
        self.assertEqual(libro.estado, 'Prestado')

        # 3. Sofía ve su préstamo en "Mis préstamos".
        self.client.force_login(sofia)
        self.assertContains(self.client.get(reverse('prestamos:lista')), 'El Principito')

        # 4. El administrador registra la devolución.
        self.client.force_login(admin)
        self.client.post(reverse('prestamos:devolver', args=[prestamo.pk]),
                         {'fecha_devolucion': timezone.localdate().isoformat()})
        prestamo.refresh_from_db()
        libro.refresh_from_db()
        self.assertEqual(prestamo.estado, Prestamo.Estado.DEVUELTO)
        self.assertEqual(libro.estado, 'Disponible')

        # 5. El reporte de historial (Excel) contiene el préstamo de Sofía.
        respuesta = self.client.get(reverse('reportes:descargar', args=['historial', 'excel']),
                                    {'usuario': sofia.pk})
        textos = textos_excel(respuesta.content)
        self.assertIn('El Principito', textos)
        self.assertIn('Devuelto', textos)
        respuesta = self.client.get(reverse('reportes:descargar', args=['historial', 'pdf']),
                                    {'usuario': sofia.pk})
        self.assertTrue(respuesta.content.startswith(b'%PDF'))
