"""
Consultas de los reportes.

Cada función devuelve un objeto `Reporte` independiente del formato. Los
generadores (generadores.py) lo convierten a PDF o Excel. Así, agregar un
formato nuevo no obliga a tocar las consultas (principio abierto/cerrado).
"""
from dataclasses import dataclass, field
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.utils import timezone

from libros.models import Libro
from prestamos.models import Prestamo


@dataclass
class Seccion:
    titulo: str
    encabezados: list
    filas: list
    pie: list | None = None  # fila de totales (opcional)


@dataclass
class Reporte:
    titulo: str
    descripcion: str
    nombre_archivo: str
    secciones: list = field(default_factory=list)
    generado: object = field(default_factory=timezone.localtime)


def _fecha(valor):
    return valor.strftime('%d/%m/%Y') if valor else '—'


def _rango_texto(desde, hasta):
    return f'del {_fecha(desde)} al {_fecha(hasta)}'


def _filas_prestamos(prestamos, con_usuario=True, con_devolucion=True):
    filas = []
    for p in prestamos:
        fila = [p.libro.titulo]
        if con_usuario:
            fila.append(p.usuario.nombre_completo)
        fila += [_fecha(p.fecha_prestamo), _fecha(p.fecha_limite)]
        if con_devolucion:
            fila += [_fecha(p.fecha_devolucion), p.dias_retraso, float(p.multa)]
        fila.append(p.estado_mostrar)
        filas.append(fila)
    return filas


# --- Reportes ---------------------------------------------------------------------------------
def libros_mas_prestados(desde=None, hasta=None, limite=10):
    filtro = Q()
    if desde:
        filtro &= Q(prestamos__fecha_prestamo__gte=desde)
    if hasta:
        filtro &= Q(prestamos__fecha_prestamo__lte=hasta)
    libros = (
        Libro.objects.annotate(total=Count('prestamos', filter=filtro))
        .filter(total__gt=0).order_by('-total', 'titulo')[:limite]
    )
    filas = [[i, l.titulo, l.autor, l.isbn, l.total] for i, l in enumerate(libros, start=1)]
    periodo = _rango_texto(desde, hasta) if desde or hasta else 'de todo el historial'
    return Reporte(
        titulo='Libros más prestados',
        descripcion=f'Los {limite} libros con más préstamos {periodo}.',
        nombre_archivo='libros_mas_prestados',
        secciones=[Seccion('Ranking', ['#', 'Título', 'Autor', 'ISBN', 'Préstamos'], filas)],
    )


def prestamos_y_devoluciones(desde, hasta):
    base = Prestamo.objects.select_related('libro', 'usuario')
    prestamos = base.filter(fecha_prestamo__range=(desde, hasta)).order_by('fecha_prestamo', 'id')
    devoluciones = base.filter(fecha_devolucion__range=(desde, hasta)).order_by('fecha_devolucion', 'id')
    multas = devoluciones.aggregate(total=Sum('multa'))['total'] or 0
    return Reporte(
        titulo='Préstamos y devoluciones',
        descripcion=f'Movimientos {_rango_texto(desde, hasta)}.',
        nombre_archivo=f'movimientos_{desde:%Y%m%d}_{hasta:%Y%m%d}',
        secciones=[
            Seccion(f'Préstamos realizados ({prestamos.count()})',
                    ['Libro', 'Usuario', 'Préstamo', 'Fecha límite', 'Estado'],
                    _filas_prestamos(prestamos, con_devolucion=False)),
            Seccion(f'Devoluciones registradas ({devoluciones.count()})',
                    ['Libro', 'Usuario', 'Préstamo', 'Fecha límite', 'Devolución',
                     'Días de retraso', 'Multa', 'Estado'],
                    _filas_prestamos(devoluciones),
                    pie=['Total de multas', '', '', '', '', '', float(multas), '']),
        ],
    )


def prestamos_vencidos(hoy=None):
    hoy = hoy or timezone.localdate()
    vencidos = (Prestamo.objects.vencidos(hoy).select_related('libro', 'usuario')
                .order_by('fecha_limite'))
    filas = [[p.libro.titulo, p.usuario.nombre_completo, p.usuario.email,
              _fecha(p.fecha_prestamo), _fecha(p.fecha_limite), (hoy - p.fecha_limite).days]
             for p in vencidos]
    return Reporte(
        titulo='Préstamos vencidos',
        descripcion=f'Préstamos activos cuya fecha límite ya pasó (al {_fecha(hoy)}).',
        nombre_archivo=f'prestamos_vencidos_{hoy:%Y%m%d}',
        secciones=[Seccion(f'Vencidos ({len(filas)})',
                           ['Libro', 'Usuario', 'Correo', 'Préstamo', 'Fecha límite', 'Días de atraso'],
                           filas)],
    )


def historial_usuario(usuario):
    prestamos = usuario.prestamos.select_related('libro', 'usuario').order_by('-fecha_prestamo', '-id')
    multas = prestamos.aggregate(total=Sum('multa'))['total'] or 0
    return Reporte(
        titulo=f'Historial de préstamos — {usuario.nombre_completo}',
        descripcion=f'Usuario: {usuario.username} · Correo: {usuario.email}',
        nombre_archivo=f'historial_{usuario.username}',
        secciones=[Seccion(
            f'Préstamos ({prestamos.count()})',
            ['Libro', 'Préstamo', 'Fecha límite', 'Devolución', 'Días de retraso', 'Multa', 'Estado'],
            _filas_prestamos(prestamos, con_usuario=False),
            pie=['Total de multas', '', '', '', '', float(multas), ''],
        )],
    )


# --- Estadísticas (página web) --------------------------------------------------------------
def _inicio_de_mes(fecha, meses_atras):
    anio, mes = fecha.year, fecha.month - meses_atras
    while mes <= 0:
        mes += 12
        anio -= 1
    return date(anio, mes, 1)


def prestamos_por_mes(hoy=None, meses=6):
    """Cantidad de préstamos de cada uno de los últimos `meses` meses."""
    hoy = hoy or timezone.localdate()
    nombres = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
    resultado = []
    for atras in range(meses - 1, -1, -1):
        inicio = _inicio_de_mes(hoy, atras)
        fin = _inicio_de_mes(hoy, atras - 1) - timedelta(days=1) if atras else hoy
        total = Prestamo.objects.filter(fecha_prestamo__range=(inicio, fin)).count()
        resultado.append({'etiqueta': f'{nombres[inicio.month - 1]} {inicio.year}', 'total': total})
    return resultado


def _con_porcentaje(datos, clave='total'):
    """Agrega el % respecto al mayor valor (para dibujar barras con CSS)."""
    maximo = max((d[clave] for d in datos), default=0) or 1
    for d in datos:
        d['porcentaje'] = round(d[clave] * 100 / maximo)
    return datos


def estadisticas(hoy=None):
    hoy = hoy or timezone.localdate()
    libros = Libro.objects.filter(activo=True).aggregate(
        ejemplares=Sum('ejemplares_totales'), disponibles=Sum('ejemplares_disponibles'))
    inicio_mes = hoy.replace(day=1)
    top = [{'etiqueta': fila[1], 'total': fila[4]} for fila in libros_mas_prestados(limite=5).secciones[0].filas]
    return {
        'titulos': Libro.objects.filter(activo=True).count(),
        'ejemplares': libros['ejemplares'] or 0,
        'disponibles': libros['disponibles'] or 0,
        'usuarios_activos': get_user_model().objects.filter(is_active=True).count(),
        'prestamos_activos': Prestamo.objects.activos().count(),
        'prestamos_vencidos': Prestamo.objects.vencidos(hoy).count(),
        'prestamos_mes': Prestamo.objects.filter(fecha_prestamo__gte=inicio_mes).count(),
        'multas_mes': Prestamo.objects.filter(fecha_devolucion__gte=inicio_mes)
                                       .aggregate(t=Sum('multa'))['t'] or 0,
        'top_libros': _con_porcentaje(top),
        'por_mes': _con_porcentaje(prestamos_por_mes(hoy)),
    }
