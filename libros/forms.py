"""Formularios del módulo de libros."""
from django import forms
from django.utils import timezone

from .models import Libro
from .services import CAMPOS_BUSQUEDA, LibroError, calcular_disponibles
from .validators import normalizar_isbn, validar_isbn


class LibroForm(forms.ModelForm):
    # Se acepta con guiones (hasta 17 caracteres) y luego se normaliza a 10 o 13.
    isbn = forms.CharField(
        label='ISBN', max_length=17,
        help_text='ISBN-10 o ISBN-13; puedes escribirlo con guiones.',
        widget=forms.TextInput(attrs={'data-validar': 'isbn', 'placeholder': '978-607-07-1234-5'}),
    )

    class Meta:
        model = Libro
        fields = ['titulo', 'autor', 'isbn', 'editorial', 'anio_publicacion', 'ejemplares_totales']
        widgets = {
            'anio_publicacion': forms.NumberInput(attrs={'min': 1450}),
            'ejemplares_totales': forms.NumberInput(attrs={'min': 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['anio_publicacion'].widget.attrs['max'] = timezone.localdate().year

    def clean_isbn(self):
        isbn = normalizar_isbn(self.cleaned_data['isbn'])
        validar_isbn(isbn)
        return isbn

    def clean_anio_publicacion(self):
        anio = self.cleaned_data.get('anio_publicacion')
        if anio and anio > timezone.localdate().year:
            raise forms.ValidationError('El año de publicación no puede ser futuro.')
        return anio

    def clean(self):
        datos = super().clean()
        totales = datos.get('ejemplares_totales')
        if totales is None:
            return datos
        if self.instance.pk:
            # Revisión previa para mostrar el error en el formulario; el servicio
            # vuelve a revisar dentro de la transacción.
            try:
                self.instance.ejemplares_disponibles = calcular_disponibles(
                    self.instance.ejemplares_totales, self.instance.ejemplares_disponibles, totales
                )
            except LibroError as error:
                self.add_error('ejemplares_totales', str(error))
        else:
            self.instance.ejemplares_disponibles = totales
        return datos


class BusquedaLibroForm(forms.Form):
    q = forms.CharField(label='Buscar', required=False, max_length=200)
    campo = forms.ChoiceField(label='Buscar en', required=False, choices=list(CAMPOS_BUSQUEDA.items()))
