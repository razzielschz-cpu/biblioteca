"""Pruebas de préstamos y devoluciones: reglas, transacciones, retraso y multa."""
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from core.utilidades_pruebas import crear_admin, crear_libro, crear_usuario
from libros import services as libros_services
from libros.models import Libro
from usuarios import services as usuarios_services

from . import services
from .models import ConfiguracionBiblioteca, Prestamo


def hace(dias):
    return timezone.localdate() - timedelta(days=dias)


class CalculosTests(SimpleTestCase):
    def test_sin_retraso_si_devuelve_antes_o_el_mismo_dia(self):
        limite = date(2026, 3, 10)
        self.assertEqual(services.calcular_dias_retraso(limite, date(2026, 3, 8)), 0)
        self.assertEqual(services.calcular_dias_retraso(limite, limite), 0)

    def test_dias_de_retraso(self):
        self.assertEqual(services.calcular_dias_retraso(date(2026, 3, 10), date(2026, 3, 15)), 5)

    def test_retraso_cruzando_meses(self):
        self.assertEqual(services.calcular_dias_retraso(date(2026, 1, 30), date(2026, 2, 2)), 3)

    def test_multa(self):
        self.assertEqual(services.calcular_multa(5, Decimal('10.00')), Decimal('50.00'))
        self.assertEqual(services.calcular_multa(3, Decimal('7.50')), Decimal('22.50'))
        self.assertEqual(services.calcular_multa(0, Decimal('10.00')), Decimal('0.00'))


class ReglasPrestamoTests(TestCase):
    def setUp(self):
        self.usuario = crear_usuario()
        self.libro = crear_libro(ejemplares=2)

    def test_prestamo_exitoso_descuenta_disponible(self):
        prestamo = services.registrar_prestamo(self.usuario, self.libro)
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.ejemplares_disponibles, 1)
        self.assertEqual(prestamo.estado, Prestamo.Estado.ACTIVO)
        self.assertEqual(prestamo.fecha_prestamo, timezone.localdate())
        self.assertEqual(prestamo.fecha_limite, timezone.localdate() + timedelta(days=14))

    def test_libro_queda_prestado_al_agotar_ejemplares(self):
        otro = crear_usuario('otro')
        services.registrar_prestamo(self.usuario, self.libro)
        services.registrar_prestamo(otro, self.libro)
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.estado, 'Prestado')

    def test_no_presta_sin_ejemplares(self):
        Libro.objects.filter(pk=self.libro.pk).update(ejemplares_disponibles=0)
        with self.assertRaisesMessage(services.PrestamoError, 'No hay ejemplares disponibles'):
            services.registrar_prestamo(self.usuario, self.libro)
        self.assertEqual(Prestamo.objects.count(), 0)

    def test_no_presta_si_tiene_prestamos_vencidos(self):
        services.registrar_prestamo(self.usuario, self.libro, fecha_prestamo=hace(20),
                                    fecha_limite=hace(6))
        otro_libro = crear_libro(isbn='9780132350884')
        with self.assertRaisesMessage(services.PrestamoError, 'vencido'):
            services.registrar_prestamo(self.usuario, otro_libro)

    def test_no_presta_si_llego_al_maximo(self):
        ConfiguracionBiblioteca.objects.create(max_prestamos_activos=2)
        isbns = ['9780132350884', '9780262033848', '0201633612']
        for isbn in isbns[:2]:
            services.registrar_prestamo(self.usuario, crear_libro(isbn=isbn))
        with self.assertRaisesMessage(services.PrestamoError, 'máximo'):
            services.registrar_prestamo(self.usuario, crear_libro(isbn=isbns[2]))

    def test_no_presta_a_usuario_inactivo(self):
        self.usuario.is_active = False
        self.usuario.save()
        with self.assertRaises(services.PrestamoError):
            services.registrar_prestamo(self.usuario, self.libro)

    def test_no_presta_libro_dado_de_baja(self):
        Libro.objects.filter(pk=self.libro.pk).update(activo=False)
        with self.assertRaises(services.PrestamoError):
            services.registrar_prestamo(self.usuario, self.libro)

    def test_fecha_limite_debe_ser_posterior(self):
        with self.assertRaises(services.PrestamoError):
            services.registrar_prestamo(self.usuario, self.libro, fecha_limite=timezone.localdate())

    def test_transaccion_revierte_disponibilidad_si_falla_el_registro(self):
        """Si falla al guardar el préstamo, el libro NO debe quedar descontado."""
        with mock.patch.object(Prestamo.objects, 'create', side_effect=RuntimeError('falla simulada')):
            with self.assertRaises(RuntimeError):
                services.registrar_prestamo(self.usuario, self.libro)
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.ejemplares_disponibles, 2)
        self.assertEqual(Prestamo.objects.count(), 0)


class DevolucionTests(TestCase):
    def setUp(self):
        self.usuario = crear_usuario()
        self.libro = crear_libro(ejemplares=1)

    def test_devolucion_a_tiempo_sin_multa(self):
        prestamo = services.registrar_prestamo(self.usuario, self.libro)
        prestamo = services.registrar_devolucion(prestamo)
        self.libro.refresh_from_db()
        self.assertEqual(prestamo.estado, Prestamo.Estado.DEVUELTO)
        self.assertEqual(prestamo.dias_retraso, 0)
        self.assertEqual(prestamo.multa, Decimal('0'))
        self.assertEqual(self.libro.ejemplares_disponibles, 1)
        self.assertEqual(self.libro.estado, 'Disponible')

    def test_devolucion_tardia_calcula_retraso_y_multa_configurable(self):
        ConfiguracionBiblioteca.objects.create(multa_por_dia=Decimal('12.50'))
        prestamo = services.registrar_prestamo(self.usuario, self.libro, fecha_prestamo=hace(20),
                                               fecha_limite=hace(10))
        prestamo = services.registrar_devolucion(prestamo, fecha_devolucion=hace(6))
        self.assertEqual(prestamo.dias_retraso, 4)
        self.assertEqual(prestamo.multa, Decimal('50.00'))

    def test_no_se_devuelve_dos_veces(self):
        prestamo = services.registrar_prestamo(self.usuario, self.libro)
        services.registrar_devolucion(prestamo)
        with self.assertRaisesMessage(services.PrestamoError, 'ya fue devuelto'):
            services.registrar_devolucion(prestamo)
        self.libro.refresh_from_db()
        self.assertEqual(self.libro.ejemplares_disponibles, 1)  # no se duplica

    def test_fecha_devolucion_invalida(self):
        prestamo = services.registrar_prestamo(self.usuario, self.libro)
        with self.assertRaises(services.PrestamoError):
            services.registrar_devolucion(prestamo, fecha_devolucion=hace(5))  # antes del préstamo
        with self.assertRaises(services.PrestamoError):
            services.registrar_devolucion(prestamo, fecha_devolucion=hace(-1))  # futura

    def test_vencidos_y_estado_mostrar(self):
        prestamo = services.registrar_prestamo(self.usuario, self.libro, fecha_prestamo=hace(20),
                                               fecha_limite=hace(1))
        self.assertTrue(prestamo.vencido)
        self.assertEqual(prestamo.estado_mostrar, 'Vencido')
        self.assertEqual(Prestamo.objects.vencidos().count(), 1)


class IntegracionConOtrosModulosTests(TestCase):
    """Reglas que dependen de que existan préstamos."""

    def test_baja_de_libro_con_historial_es_logica(self):
        usuario, libro = crear_usuario(), crear_libro()
        services.registrar_devolucion(services.registrar_prestamo(usuario, libro))
        self.assertEqual(libros_services.dar_de_baja(libro.pk), 'desactivado')
        libro.refresh_from_db()
        self.assertFalse(libro.activo)

    def test_no_se_elimina_usuario_con_historial(self):
        admin, usuario, libro = crear_admin(), crear_usuario(), crear_libro()
        services.registrar_prestamo(usuario, libro)
        with self.assertRaisesMessage(usuarios_services.UsuarioError, 'desactívalo'):
            usuarios_services.eliminar_usuario(usuario, realizado_por=admin)


class VistasPrestamoTests(TestCase):
    def setUp(self):
        self.admin = crear_admin()
        self.usuario = crear_usuario()
        self.libro = crear_libro(ejemplares=1)

    def test_admin_registra_prestamo_y_devolucion_por_web(self):
        self.client.force_login(self.admin)
        limite = (timezone.localdate() + timedelta(days=7)).isoformat()
        respuesta = self.client.post(reverse('prestamos:crear'), {
            'usuario': self.usuario.pk, 'libro': self.libro.pk, 'fecha_limite': limite,
        })
        self.assertRedirects(respuesta, reverse('prestamos:lista'))
        prestamo = Prestamo.objects.get()
        self.assertEqual(prestamo.registrado_por, self.admin)

        respuesta = self.client.post(reverse('prestamos:devolver', args=[prestamo.pk]),
                                     {'fecha_devolucion': timezone.localdate().isoformat()})
        self.assertRedirects(respuesta, reverse('prestamos:lista'))
        prestamo.refresh_from_db()
        self.assertEqual(prestamo.estado, Prestamo.Estado.DEVUELTO)

    def test_error_de_regla_se_muestra_en_formulario(self):
        otro = crear_usuario('otro')
        services.registrar_prestamo(otro, self.libro)
        # El libro ya no aparece entre las opciones (sin ejemplares): el form lo rechaza.
        self.client.force_login(self.admin)
        respuesta = self.client.post(reverse('prestamos:crear'), {
            'usuario': self.usuario.pk, 'libro': self.libro.pk,
            'fecha_limite': (timezone.localdate() + timedelta(days=7)).isoformat(),
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Prestamo.objects.count(), 1)

    def test_usuario_regular_solo_ve_sus_prestamos(self):
        otro = crear_usuario('otro')
        services.registrar_prestamo(otro, self.libro)
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse('prestamos:lista'))
        self.assertContains(respuesta, 'Mis préstamos')
        self.assertEqual(len(respuesta.context['prestamos']), 0)

    def test_usuario_regular_no_puede_prestar_ni_devolver(self):
        prestamo = services.registrar_prestamo(self.usuario, self.libro)
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('prestamos:crear')).status_code, 403)
        self.assertEqual(self.client.post(reverse('prestamos:devolver', args=[prestamo.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('prestamos:configuracion')).status_code, 403)

    def test_admin_cambia_configuracion(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('prestamos:configuracion'),
                         {'dias_prestamo': 7, 'max_prestamos_activos': 5, 'multa_por_dia': '15.00'})
        configuracion = ConfiguracionBiblioteca.obtener()
        self.assertEqual(configuracion.multa_por_dia, Decimal('15.00'))
        self.assertEqual(configuracion.max_prestamos_activos, 5)

    def test_inicio_muestra_resumen(self):
        services.registrar_prestamo(self.usuario, self.libro)
        self.client.force_login(self.usuario)
        self.assertContains(self.client.get(reverse('core:inicio')), 'Libro de prueba')
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('core:inicio')).context['prestamos_activos'], 1)
