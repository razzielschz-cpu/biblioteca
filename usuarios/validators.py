"""Validador de contraseña segura (se registra en AUTH_PASSWORD_VALIDATORS)."""
import re

from django.core.exceptions import ValidationError


class ComplejidadContrasenaValidator:
    """Exige al menos una mayúscula, una minúscula y un número."""

    reglas = [
        (r'[A-Z]', 'La contraseña debe tener al menos una letra mayúscula.'),
        (r'[a-z]', 'La contraseña debe tener al menos una letra minúscula.'),
        (r'[0-9]', 'La contraseña debe tener al menos un número.'),
    ]

    def validate(self, password, user=None):
        errores = [
            ValidationError(mensaje, code='contrasena_debil')
            for patron, mensaje in self.reglas
            if not re.search(patron, password or '')
        ]
        if errores:
            raise ValidationError(errores)

    def get_help_text(self):
        return 'Tu contraseña debe tener al menos una mayúscula, una minúscula y un número.'
