"""Funciones de apoyo que comparten las pruebas de todos los módulos."""
from usuarios.models import Usuario

CONTRASENA_PRUEBA = 'Prueba2026x'


def crear_usuario(username='lector', rol=Usuario.Rol.USUARIO, **extra):
    datos = {
        'email': f'{username}@ejemplo.com',
        'first_name': username.capitalize(),
        'last_name': 'Prueba',
    }
    datos.update(extra)
    return Usuario.objects.create_user(
        username=username, password=CONTRASENA_PRUEBA, rol=rol, **datos
    )


def crear_admin(username='admin', **extra):
    return crear_usuario(username, rol=Usuario.Rol.ADMINISTRADOR, **extra)


def crear_libro(isbn='9780306406157', ejemplares=2, **extra):
    from libros.models import Libro  # import local: libros se agregó en la etapa 2
    datos = {'titulo': 'Libro de prueba', 'autor': 'Autora Prueba'}
    datos.update(extra)
    return Libro.objects.create(
        isbn=isbn, ejemplares_totales=ejemplares, ejemplares_disponibles=ejemplares, **datos
    )
