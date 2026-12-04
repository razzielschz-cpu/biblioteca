"""
Lógica de negocio de préstamos y devoluciones.

Reglas para prestar:
  1. El usuario debe estar activo y el libro también.
  2. Debe haber al menos un ejemplar disponible.
  3. El usuario no puede tener préstamos vencidos.
  4. El usuario no puede superar el máximo de préstamos activos.
  5. La fecha límite debe ser posterior a la fecha del préstamo.

El préstamo y el cambio de disponibilidad del libro se guardan dentro de
UNA transacción: o se guardan los dos, o ninguno.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from libros.models import Libro

from .models import ConfiguracionBiblioteca, Prestamo


class PrestamoError(Exception):
    """Una regla de préstamo/devolución no se cumple."""


# --- Cálculos puros (fáciles de probar) -------------------------------------------------
def calcular_dias_retraso(fecha_limite, fecha_devolucion):
    """Días entre la fecha límite y la devolución; 0 si se devolvió a tiempo."""
    return max(0, (fecha_devolucion - fecha_limite).days)


def calcular_multa(dias_retraso, multa_por_dia):
    return (Decimal(dias_retraso) * Decimal(multa_por_dia)).quantize(Decimal('0.01'))


def fecha_limite_sugerida(fecha_prestamo=None, configuracion=None):
    fecha_prestamo = fecha_prestamo or timezone.localdate()
    configuracion = configuracion or ConfiguracionBiblioteca.obtener()
    return fecha_prestamo + timedelta(days=configuracion.dias_prestamo)


# --- Reglas -----------------------------------------------------------------------------------
def validar_reglas_prestamo(usuario, libro, fecha_prestamo, fecha_limite, configuracion):
    """Lanza PrestamoError con el motivo si alguna regla no se cumple."""
    if not usuario.is_active:
        raise PrestamoError('El usuario está desactivado y no puede recibir préstamos.')
    if not libro.activo:
        raise PrestamoError('El libro está dado de baja.')
    if libro.ejemplares_disponibles <= 0:
        raise PrestamoError(f'No hay ejemplares disponibles de "{libro.titulo}".')
    prestamos_usuario = Prestamo.objects.filter(usuario=usuario)
    vencidos = prestamos_usuario.vencidos(hoy=fecha_prestamo).count()
    if vencidos:
        raise PrestamoError(
            f'El usuario tiene {vencidos} préstamo(s) vencido(s). Debe devolverlos antes de pedir otro.'
        )
    activos = prestamos_usuario.activos().count()
    if activos >= configuracion.max_prestamos_activos:
        raise PrestamoError(
            f'El usuario ya tiene {activos} préstamo(s) activo(s); el máximo permitido es '
            f'{configuracion.max_prestamos_activos}.'
        )
    if fecha_limite <= fecha_prestamo:
        raise PrestamoError('La fecha límite debe ser posterior a la fecha del préstamo.')


# --- Operaciones -----------------------------------------------------------------------------
@transaction.atomic
def registrar_prestamo(usuario, libro, *, fecha_limite=None, registrado_por=None, fecha_prestamo=None):
    """
    Registra un préstamo. `fecha_prestamo` es hoy por defecto (otro valor solo se
    usa para cargar datos históricos de ejemplo).
    """
    fecha_prestamo = fecha_prestamo or timezone.localdate()
    configuracion = ConfiguracionBiblioteca.obtener()
    fecha_limite = fecha_limite or fecha_limite_sugerida(fecha_prestamo, configuracion)

    # select_for_update bloquea las filas hasta terminar la transacción: si dos
    # personas prestan el último ejemplar al mismo tiempo, la segunda espera y
    # luego ve que ya no hay disponibles.
    usuario = get_user_model().objects.select_for_update().get(pk=usuario.pk)
    libro = Libro.objects.select_for_update().get(pk=libro.pk)

    validar_reglas_prestamo(usuario, libro, fecha_prestamo, fecha_limite, configuracion)

    libro.ejemplares_disponibles -= 1
    libro.save(update_fields=['ejemplares_disponibles', 'actualizado'])
    return Prestamo.objects.create(
        usuario=usuario, libro=libro, fecha_prestamo=fecha_prestamo,
        fecha_limite=fecha_limite, registrado_por=registrado_por,
    )


def calcular_devolucion(prestamo, fecha_devolucion=None, configuracion=None):
    """Vista previa: días de retraso y multa si se devolviera en esa fecha."""
    fecha_devolucion = fecha_devolucion or timezone.localdate()
    configuracion = configuracion or ConfiguracionBiblioteca.obtener()
    dias = calcular_dias_retraso(prestamo.fecha_limite, fecha_devolucion)
    return {'dias_retraso': dias, 'multa': calcular_multa(dias, configuracion.multa_por_dia),
            'multa_por_dia': configuracion.multa_por_dia}


@transaction.atomic
def registrar_devolucion(prestamo, *, fecha_devolucion=None):
    """Marca el préstamo como devuelto, calcula retraso y multa y libera el ejemplar."""
    hoy = timezone.localdate()
    fecha_devolucion = fecha_devolucion or hoy
    prestamo = Prestamo.objects.select_for_update().get(pk=prestamo.pk)

    if prestamo.estado == Prestamo.Estado.DEVUELTO:
        raise PrestamoError('Este préstamo ya fue devuelto.')
    if fecha_devolucion < prestamo.fecha_prestamo:
        raise PrestamoError('La fecha de devolución no puede ser anterior a la del préstamo.')
    if fecha_devolucion > hoy:
        raise PrestamoError('La fecha de devolución no puede ser futura.')

    calculo = calcular_devolucion(prestamo, fecha_devolucion)
    prestamo.fecha_devolucion = fecha_devolucion
    prestamo.dias_retraso = calculo['dias_retraso']
    prestamo.multa = calculo['multa']
    prestamo.estado = Prestamo.Estado.DEVUELTO
    prestamo.save(update_fields=['fecha_devolucion', 'dias_retraso', 'multa', 'estado'])

    libro = Libro.objects.select_for_update().get(pk=prestamo.libro_id)
    libro.ejemplares_disponibles = min(libro.ejemplares_totales, libro.ejemplares_disponibles + 1)
    libro.save(update_fields=['ejemplares_disponibles', 'actualizado'])
    return prestamo


# --- Consultas ------------------------------------------------------------------------------
FILTROS_ESTADO = {
    'activos': 'Activos',
    'vencidos': 'Vencidos',
    'devueltos': 'Devueltos',
}


def listar_prestamos(*, usuario=None, estado='', texto=''):
    """
    Préstamos con filtros. Si se pasa `usuario`, solo los de ese usuario
    (así un usuario regular solo ve los suyos).
    """
    prestamos = Prestamo.objects.select_related('usuario', 'libro')
    if usuario is not None:
        prestamos = prestamos.filter(usuario=usuario)
    if estado == 'activos':
        prestamos = prestamos.activos()
    elif estado == 'vencidos':
        prestamos = prestamos.vencidos()
    elif estado == 'devueltos':
        prestamos = prestamos.devueltos()
    texto = (texto or '').strip()
    if texto:
        prestamos = prestamos.filter(
            Q(libro__titulo__icontains=texto) | Q(usuario__username__icontains=texto)
            | Q(usuario__first_name__icontains=texto) | Q(usuario__last_name__icontains=texto)
        )
    return prestamos
