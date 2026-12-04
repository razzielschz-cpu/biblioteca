"""
Lógica de negocio del módulo de usuarios.

Las vistas (web o API) solo llaman a estas funciones; así las reglas viven
en un solo lugar y se pueden probar sin pasar por HTTP.
"""
from django.db import transaction
from django.db.models import ProtectedError, Q

from .models import Usuario


class UsuarioError(Exception):
    """Error de una regla de negocio del módulo de usuarios."""


def crear_usuario(*, username, email, password, first_name, last_name,
                  rol=Usuario.Rol.USUARIO, telefono=''):
    """Crea un usuario con la contraseña cifrada."""
    return Usuario.objects.create_user(
        username=username, email=email, password=password,
        first_name=first_name, last_name=last_name, rol=rol, telefono=telefono,
    )


def buscar_usuarios(texto='', rol=''):
    """Filtra por nombre, apellido, usuario o correo, y opcionalmente por rol."""
    usuarios = Usuario.objects.all()
    texto = (texto or '').strip()
    if texto:
        usuarios = usuarios.filter(
            Q(username__icontains=texto) | Q(first_name__icontains=texto)
            | Q(last_name__icontains=texto) | Q(email__icontains=texto)
        )
    if rol in Usuario.Rol.values:
        usuarios = usuarios.filter(rol=rol)
    return usuarios


def cambiar_estado(usuario, *, activo, realizado_por):
    """Activa o desactiva un usuario. Nadie puede desactivarse a sí mismo."""
    if usuario.pk == realizado_por.pk and not activo:
        raise UsuarioError('No puedes desactivar tu propia cuenta.')
    usuario.is_active = activo
    usuario.save(update_fields=['is_active'])
    return usuario


@transaction.atomic
def eliminar_usuario(usuario, *, realizado_por):
    """
    Elimina un usuario. Si ya tiene préstamos registrados no se puede borrar
    (se perdería el historial); en ese caso se debe desactivar.
    """
    if usuario.pk == realizado_por.pk:
        raise UsuarioError('No puedes eliminar tu propia cuenta.')
    try:
        usuario.delete()
    except ProtectedError as error:
        raise UsuarioError(
            'El usuario tiene préstamos en su historial y no se puede eliminar. '
            'Mejor desactívalo.'
        ) from error
