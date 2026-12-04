"""Formularios de préstamos, devoluciones y configuración."""
from datetime import timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from libros.models import Libro

from .models import ConfiguracionBiblioteca
from .services import FILTROS_ESTADO, fecha_limite_sugerida


class CampoFecha(forms.DateInput):
    """Selector de fecha nativo del navegador (formato AAAA-MM-DD)."""
    input_type = 'date'

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format='%Y-%m-%d')


class PrestamoForm(forms.Form):
    usuario = forms.ModelChoiceField(
        label='Usuario', queryset=get_user_model().objects.filter(is_active=True).order_by('first_name'),
    )
    libro = forms.ModelChoiceField(
        label='Libro',
        queryset=Libro.objects.filter(activo=True, ejemplares_disponibles__gt=0).order_by('titulo'),
        help_text='Solo aparecen libros con ejemplares disponibles.',
    )
    fecha_limite = forms.DateField(label='Fecha límite de devolución', widget=CampoFecha())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hoy = timezone.localdate()
        self.fields['fecha_limite'].initial = fecha_limite_sugerida(hoy)
        self.fields['fecha_limite'].widget.attrs['min'] = (hoy + timedelta(days=1)).isoformat()
        self.fields['usuario'].label_from_instance = lambda u: f'{u.nombre_completo} ({u.username})'
        self.fields['libro'].label_from_instance = (
            lambda libro: f'{libro.titulo} — {libro.autor} [{libro.ejemplares_disponibles} disp.]'
        )

    def clean_fecha_limite(self):
        fecha = self.cleaned_data['fecha_limite']
        if fecha <= timezone.localdate():
            raise forms.ValidationError('La fecha límite debe ser posterior a hoy.')
        return fecha


class DevolucionForm(forms.Form):
    fecha_devolucion = forms.DateField(label='Fecha de devolución', widget=CampoFecha())

    def __init__(self, *args, prestamo=None, **kwargs):
        super().__init__(*args, **kwargs)
        hoy = timezone.localdate()
        campo = self.fields['fecha_devolucion']
        campo.initial = hoy
        campo.widget.attrs['max'] = hoy.isoformat()
        if prestamo:
            campo.widget.attrs['min'] = prestamo.fecha_prestamo.isoformat()


class ConfiguracionForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionBiblioteca
        fields = ['dias_prestamo', 'max_prestamos_activos', 'multa_por_dia']
        widgets = {
            'dias_prestamo': forms.NumberInput(attrs={'min': 1, 'max': 90}),
            'max_prestamos_activos': forms.NumberInput(attrs={'min': 1, 'max': 20}),
            'multa_por_dia': forms.NumberInput(attrs={'min': 0, 'step': '0.50'}),
        }


class FiltroPrestamosForm(forms.Form):
    estado = forms.ChoiceField(required=False, choices=[('', 'Todos')] + list(FILTROS_ESTADO.items()))
    q = forms.CharField(required=False, max_length=100)
