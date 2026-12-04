"""Modelo de usuario del sistema con roles (Administrador / Usuario regular)."""
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models


class Usuario(AbstractUser):
    """
    Extiende el usuario de Django para agregar el rol, correo único y teléfono.
    Hereda: username, first_name, last_name, password, is_active, etc.
    """

    class Rol(models.TextChoices):
        ADMINISTRADOR = 'admin', 'Administrador'
        USUARIO = 'usuario', 'Usuario regular'

    email = models.EmailField('correo electrónico', unique=True)
    rol = models.CharField(
        'rol', max_length=10, choices=Rol.choices, default=Rol.USUARIO, db_index=True
    )
    telefono = models.CharField(
        'teléfono',
        max_length=10,
        blank=True,
        validators=[RegexValidator(r'^\d{10}$', 'El teléfono debe tener 10 dígitos.')],
    )

    REQUIRED_FIELDS = ['email']

    class Meta:
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'
        ordering = ['username']
        indexes = [
            # Índices para acelerar la búsqueda de usuarios por nombre.
            models.Index(fields=['first_name'], name='usuario_nombre_idx'),
            models.Index(fields=['last_name'], name='usuario_apellido_idx'),
        ]

    def __str__(self):
        return self.nombre_completo

    @property
    def nombre_completo(self):
        return self.get_full_name() or self.username

    @property
    def es_administrador(self):
        return self.is_superuser or self.rol == self.Rol.ADMINISTRADOR

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if self.is_superuser:
            self.rol = self.Rol.ADMINISTRADOR
        # Los administradores también pueden entrar al panel /admin de Django.
        self.is_staff = self.es_administrador
        super().save(*args, **kwargs)
