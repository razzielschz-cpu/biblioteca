"""Filtros de los reportes."""
from django import forms
from django.contrib.auth import get_user_model

from prestamos.forms import CampoFecha


class RangoFechasForm(forms.Form):
    desde = forms.DateField(label='Desde', widget=CampoFecha())
    hasta = forms.DateField(label='Hasta', widget=CampoFecha())

    def clean(self):
        datos = super().clean()
        if datos.get('desde') and datos.get('hasta') and datos['desde'] > datos['hasta']:
            raise forms.ValidationError('La fecha "desde" no puede ser posterior a "hasta".')
        return datos


class RangoFechasOpcionalForm(RangoFechasForm):
    """Igual, pero sin fechas obligatorias (sin fechas = todo el historial)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.required = False


class HistorialUsuarioForm(forms.Form):
    usuario = forms.ModelChoiceField(
        label='Usuario', queryset=get_user_model().objects.order_by('first_name', 'last_name'),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['usuario'].label_from_instance = lambda u: f'{u.nombre_completo} ({u.username})'


class SinFiltrosForm(forms.Form):
    """Para reportes que no necesitan parámetros."""
