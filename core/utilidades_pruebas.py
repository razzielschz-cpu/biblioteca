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
