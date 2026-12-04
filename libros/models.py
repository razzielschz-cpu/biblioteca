"""Modelo Libro: catálogo e inventario de ejemplares."""
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from .validators import normalizar_isbn, validar_isbn


class Libro(models.Model):
    titulo = models.CharField('título', max_length=200, db_index=True)
    autor = models.CharField('autor', max_length=150, db_index=True)
    isbn = models.CharField('ISBN', max_length=13, unique=True, validators=[validar_isbn],
                            help_text='ISBN-10 o ISBN-13; puedes escribirlo con guiones.')
    editorial = models.CharField('editorial', max_length=120, blank=True)
    anio_publicacion = models.PositiveSmallIntegerField(
        'año de publicación', null=True, blank=True,
        validators=[MinValueValidator(1450), MaxValueValidator(2100)],
    )
    ejemplares_totales = models.PositiveIntegerField(
        'ejemplares totales', default=1, validators=[MinValueValidator(1)]
    )
    ejemplares_disponibles = models.PositiveIntegerField('ejemplares disponibles', default=1)
    activo = models.BooleanField('activo', default=True, db_index=True,
                                 help_text='Un libro dado de baja ya no se puede prestar.')
    creado = models.DateTimeField('creado', auto_now_add=True)
    actualizado = models.DateTimeField('actualizado', auto_now=True)

    class Meta:
        verbose_name = 'libro'
        verbose_name_plural = 'libros'
        ordering = ['titulo']
        constraints = [
            # La base de datos tampoco permite más disponibles que totales.
            models.CheckConstraint(
                condition=Q(ejemplares_disponibles__lte=F('ejemplares_totales')),
                name='libro_disponibles_lte_totales',
            ),
        ]

    def __str__(self):
        return f'{self.titulo} — {self.autor}'

    def clean(self):
        self.isbn = normalizar_isbn(self.isbn)
        if (self.ejemplares_totales is not None and self.ejemplares_disponibles is not None
                and self.ejemplares_disponibles > self.ejemplares_totales):
            raise ValidationError(
                {'ejemplares_disponibles': 'No puede haber más ejemplares disponibles que totales.'}
            )

    def save(self, *args, **kwargs):
        self.isbn = normalizar_isbn(self.isbn)
        super().save(*args, **kwargs)

    @property
    def ejemplares_prestados(self):
        return self.ejemplares_totales - self.ejemplares_disponibles

    @property
    def estado(self):
        """Estado del libro para mostrar: Disponible / Prestado / Dado de baja."""
        if not self.activo:
            return 'Dado de baja'
        return 'Disponible' if self.ejemplares_disponibles > 0 else 'Prestado'
