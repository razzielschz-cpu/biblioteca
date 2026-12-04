"""Formularios de usuarios: validan los datos en el servidor."""
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Usuario

CAMPOS_PERSONALES = ('username', 'first_name', 'last_name', 'email', 'telefono')


class CorreoUnicoMixin:
    """Valida que el correo no esté registrado (sin importar mayúsculas)."""

    def clean_email(self):
        correo = self.cleaned_data['email'].strip().lower()
        repetidos = Usuario.objects.filter(email__iexact=correo)
        if self.instance.pk:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise forms.ValidationError('Ya existe un usuario con este correo electrónico.')
        return correo


class CamposObligatoriosMixin:
    """Marca nombre, apellidos y correo como obligatorios y agrega atributos HTML."""

    obligatorios = ('first_name', 'last_name', 'email')

    def configurar_campos(self):
        for nombre in self.obligatorios:
            self.fields[nombre].required = True
        self.fields['telefono'].widget.attrs.update(
            {'pattern': r'\d{10}', 'title': '10 dígitos', 'inputmode': 'numeric'}
        )
        for nombre in ('password1', 'password2'):
            if nombre in self.fields:
                self.fields[nombre].widget.attrs.update({'minlength': 8})
        if 'password1' in self.fields:
            self.fields['password1'].widget.attrs['data-validar'] = 'contrasena'
            self.fields['password2'].widget.attrs['data-igual-a'] = 'id_password1'


class RegistroForm(CorreoUnicoMixin, CamposObligatoriosMixin, UserCreationForm):
    """Registro público: siempre crea un Usuario regular."""

    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = CAMPOS_PERSONALES

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.configurar_campos()

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.rol = Usuario.Rol.USUARIO  # nadie puede registrarse como admin
        if commit:
            usuario.save()
        return usuario


class UsuarioCreacionAdminForm(RegistroForm):
    """El administrador crea usuarios y elige el rol."""

    class Meta(RegistroForm.Meta):
        fields = CAMPOS_PERSONALES + ('rol', 'is_active')

    def save(self, commit=True):
        # Saltamos RegistroForm.save para respetar el rol elegido.
        return UserCreationForm.save(self, commit=commit)


class UsuarioEdicionForm(CorreoUnicoMixin, CamposObligatoriosMixin, forms.ModelForm):
    """Edición de datos de un usuario (sin contraseña)."""

    class Meta:
        model = Usuario
        fields = CAMPOS_PERSONALES + ('rol', 'is_active')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.configurar_campos()
