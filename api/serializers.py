"""
Serializadores: convierten modelos a JSON y validan el JSON recibido.
La lógica de negocio NO está aquí: se llama a los mismos services que usa la web.
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from libros import services as libros_services
from libros.models import Libro
from libros.validators import normalizar_isbn, validar_isbn
from prestamos.models import Prestamo


class LibroSerializer(serializers.ModelSerializer):
    isbn = serializers.CharField(max_length=17)  # acepta guiones; se normaliza
    ejemplares_prestados = serializers.IntegerField(read_only=True)
    estado = serializers.CharField(read_only=True)

    class Meta:
        model = Libro
        fields = ['id', 'titulo', 'autor', 'isbn', 'editorial', 'anio_publicacion',
                  'ejemplares_totales', 'ejemplares_disponibles', 'ejemplares_prestados',
                  'estado', 'activo']
        read_only_fields = ['ejemplares_disponibles', 'activo']

    def validate_isbn(self, valor):
        isbn = normalizar_isbn(valor)
        try:
            validar_isbn(isbn)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        repetidos = Libro.objects.filter(isbn=isbn)
        if self.instance:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise serializers.ValidationError('Ya existe un libro con este ISBN.')
        return isbn

    def _con_errores_de_modelo(self, funcion, *args):
        try:
            return funcion(*args)
        except libros_services.LibroError as error:
            raise serializers.ValidationError({'ejemplares_totales': [str(error)]}) from error
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error

    def create(self, validated_data):
        return self._con_errores_de_modelo(libros_services.crear_libro, validated_data)

    def update(self, instance, validated_data):
        return self._con_errores_de_modelo(libros_services.actualizar_libro, instance.pk, validated_data)


class PrestamoSerializer(serializers.ModelSerializer):
    """Lectura de préstamos (y devoluciones)."""
    usuario_nombre = serializers.CharField(source='usuario.nombre_completo', read_only=True)
    libro_titulo = serializers.CharField(source='libro.titulo', read_only=True)
    vencido = serializers.BooleanField(read_only=True)

    class Meta:
        model = Prestamo
        fields = ['id', 'usuario', 'usuario_nombre', 'libro', 'libro_titulo', 'fecha_prestamo',
                  'fecha_limite', 'fecha_devolucion', 'estado', 'vencido', 'dias_retraso', 'multa']
        read_only_fields = fields


class NuevoPrestamoSerializer(serializers.Serializer):
    usuario = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    libro = serializers.PrimaryKeyRelatedField(queryset=Libro.objects.all())
    fecha_limite = serializers.DateField(required=False,
                                         help_text='Opcional. Si no se envía, se usa el plazo configurado.')


class NuevaDevolucionSerializer(serializers.Serializer):
    prestamo = serializers.PrimaryKeyRelatedField(queryset=Prestamo.objects.all())
    fecha_devolucion = serializers.DateField(required=False, help_text='Opcional. Por defecto, hoy.')
