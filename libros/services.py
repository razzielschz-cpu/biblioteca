"""
Lógica de negocio de libros: alta, modificación, baja, búsqueda e inventario.
"""
from django.db import transaction
from django.db.models import Q, Sum

from .models import Libro
from .validators import normalizar_isbn


class LibroError(Exception):
    """Error de una regla de negocio del módulo de libros."""


CAMPOS_BUSQUEDA = {
    'todos': 'Todos los campos',
    'titulo': 'Título',
    'autor': 'Autor',
    'isbn': 'ISBN',
}


def calcular_disponibles(totales_anterior, disponibles_anterior, totales_nuevo):
    """
    Al cambiar el total de ejemplares, los disponibles cambian en la misma
    cantidad. No se puede bajar el total por debajo de los ejemplares que
    están prestados en este momento.
    """
    prestados = totales_anterior - disponibles_anterior
    if totales_nuevo < prestados:
        raise LibroError(
            f'No puedes dejar {totales_nuevo} ejemplar(es): hay {prestados} prestado(s) en este momento.'
        )
    return totales_nuevo - prestados


def crear_libro(datos):
    """Da de alta un libro; al inicio todos sus ejemplares están disponibles."""
    libro = Libro(**datos)
    libro.ejemplares_disponibles = libro.ejemplares_totales
    libro.full_clean()
    libro.save()
    return libro


@transaction.atomic
def actualizar_libro(libro_id, datos):
    """Modifica un libro bloqueando su fila para no chocar con un préstamo simultáneo."""
    libro = Libro.objects.select_for_update().get(pk=libro_id)
    totales_nuevo = datos.get('ejemplares_totales', libro.ejemplares_totales)
    libro.ejemplares_disponibles = calcular_disponibles(
        libro.ejemplares_totales, libro.ejemplares_disponibles, totales_nuevo
    )
    for campo, valor in datos.items():
        setattr(libro, campo, valor)
    libro.full_clean()
    libro.save()
    return libro


@transaction.atomic
def dar_de_baja(libro_id):
    """
    Baja de un libro:
    - Si tiene ejemplares prestados, no se permite.
    - Si tiene historial de préstamos, se marca como inactivo (baja lógica)
      para conservar el historial.
    - Si nunca se ha prestado, se elimina de la base de datos.
    Devuelve 'desactivado' o 'eliminado'.
    """
    libro = Libro.objects.select_for_update().get(pk=libro_id)
    if libro.ejemplares_prestados > 0:
        raise LibroError('No se puede dar de baja: tiene ejemplares prestados.')
    tiene_historial = hasattr(libro, 'prestamos') and libro.prestamos.exists()
    if tiene_historial:
        libro.activo = False
        libro.save(update_fields=['activo', 'actualizado'])
        return 'desactivado'
    libro.delete()
    return 'eliminado'


def reactivar(libro_id):
    libro = Libro.objects.get(pk=libro_id)
    libro.activo = True
    libro.save(update_fields=['activo', 'actualizado'])
    return libro


def buscar_libros(texto='', campo='todos', incluir_inactivos=False):
    """
    Busca por título, autor o ISBN.
    - Título y autor: contiene el texto (sin importar mayúsculas).
    - ISBN: empieza con el texto (sin guiones); así aprovecha el índice único.
    """
    libros = Libro.objects.all()
    if not incluir_inactivos:
        libros = libros.filter(activo=True)
    texto = (texto or '').strip()
    if not texto:
        return libros
    filtros = {
        'titulo': Q(titulo__icontains=texto),
        'autor': Q(autor__icontains=texto),
        'isbn': Q(isbn__startswith=normalizar_isbn(texto)),
    }
    if campo in filtros:
        return libros.filter(filtros[campo])
    return libros.filter(filtros['titulo'] | filtros['autor'] | filtros['isbn'])


def inventario():
    """Libros activos con totales generales de ejemplares."""
    libros = Libro.objects.filter(activo=True)
    totales = libros.aggregate(
        ejemplares=Sum('ejemplares_totales'), disponibles=Sum('ejemplares_disponibles')
    )
    ejemplares = totales['ejemplares'] or 0
    disponibles = totales['disponibles'] or 0
    return {
        'libros': libros,
        'titulos': libros.count(),
        'ejemplares': ejemplares,
        'disponibles': disponibles,
        'prestados': ejemplares - disponibles,
        'agotados': libros.filter(ejemplares_disponibles=0).count(),
    }
