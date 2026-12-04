"""Modelos de préstamos y de la configuración de la biblioteca."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from libros.models import Libro


class ConfiguracionBiblioteca(models.Model):
    """
    Parámetros configurables por el administrador (solo existe un registro).
    """
    dias_prestamo = models.PositiveSmallIntegerField(
        'días de préstamo', default=14, validators=[MinValueValidator(1), MaxValueValidator(90)],
        help_text='Días que se sugieren como plazo al registrar un préstamo.',
    )
    max_prestamos_activos = models.PositiveSmallIntegerField(
        'máximo de préstamos activos por usuario', default=3,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
    )
    multa_por_dia = models.DecimalField(
        'multa por día de retraso (MXN)', max_digits=8, decimal_places=2, default=Decimal('10.00'),
        validators=[MinValueValidator(Decimal('0'))],
    )
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'configuración'
        verbose_name_plural = 'configuración'

    def __str__(self):
        return 'Configuración de la biblioteca'

    def save(self, *args, **kwargs):
        self.pk = 1  # siempre el mismo registro
        super().save(*args, **kwargs)

    @classmethod
    def obtener(cls):
        configuracion, _ = cls.objects.get_or_create(pk=1)
        return configuracion


class PrestamoQuerySet(models.QuerySet):
    def activos(self):
        return self.filter(estado=Prestamo.Estado.ACTIVO)

    def devueltos(self):
        return self.filter(estado=Prestamo.Estado.DEVUELTO)

    def vencidos(self, hoy=None):
        hoy = hoy or timezone.localdate()
        return self.activos().filter(fecha_limite__lt=hoy)


class Prestamo(models.Model):
    class Estado(models.TextChoices):
        ACTIVO = 'activo', 'Activo'
        DEVUELTO = 'devuelto', 'Devuelto'

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='prestamos',
        verbose_name='usuario',
    )
    libro = models.ForeignKey(Libro, on_delete=models.PROTECT, related_name='prestamos',
                              verbose_name='libro')
    fecha_prestamo = models.DateField('fecha de préstamo', db_index=True)
    fecha_limite = models.DateField('fecha límite', db_index=True)
    fecha_devolucion = models.DateField('fecha de devolución', null=True, blank=True, db_index=True)
    estado = models.CharField('estado', max_length=10, choices=Estado.choices,
                              default=Estado.ACTIVO, db_index=True)
    dias_retraso = models.PositiveIntegerField('días de retraso', default=0)
    multa = models.DecimalField('multa (MXN)', max_digits=8, decimal_places=2, default=Decimal('0'))
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='prestamos_registrados', verbose_name='registrado por',
    )
    creado = models.DateTimeField(auto_now_add=True)

    objects = PrestamoQuerySet.as_manager()

    class Meta:
        verbose_name = 'préstamo'
        verbose_name_plural = 'préstamos'
        ordering = ['-fecha_prestamo', '-id']
        indexes = [
            # Consultas frecuentes: préstamos activos de un usuario y vencidos.
            models.Index(fields=['usuario', 'estado'], name='prestamo_usuario_estado_idx'),
            models.Index(fields=['estado', 'fecha_limite'], name='prestamo_estado_limite_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_limite__gte=F('fecha_prestamo')),
                name='prestamo_limite_despues_de_inicio',
            ),
        ]

    def __str__(self):
        return f'{self.libro.titulo} → {self.usuario} ({self.fecha_prestamo:%d/%m/%Y})'

    def esta_vencido(self, hoy=None):
        hoy = hoy or timezone.localdate()
        return self.estado == self.Estado.ACTIVO and self.fecha_limite < hoy

    @property
    def vencido(self):
        return self.esta_vencido()

    @property
    def estado_mostrar(self):
        return 'Vencido' if self.vencido else self.get_estado_display()
