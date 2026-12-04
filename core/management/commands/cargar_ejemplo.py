"""
Carga datos de ejemplo: usuarios, libros y préstamos.

Uso:  python manage.py cargar_ejemplo

Se puede correr varias veces: lo que ya existe no se duplica.
Las contraseñas son SOLO de demostración; cámbialas si usas el sistema en serio.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from libros import services as libros_services
from libros.models import Libro
from prestamos import services as prestamos_services
from prestamos.models import ConfiguracionBiblioteca, Prestamo
from usuarios import services as usuarios_services
from usuarios.models import Usuario

ADMIN = Usuario.Rol.ADMINISTRADOR
REGULAR = Usuario.Rol.USUARIO

# (usuario, nombre, apellidos, rol, contraseña de ejemplo)
USUARIOS = [
    ('admin', 'Laura', 'Bibliotecaria', ADMIN, 'AdminDemo2026'),
    ('ana', 'Ana', 'López García', REGULAR, 'LectorDemo2026'),
    ('luis', 'Luis', 'Mora Pérez', REGULAR, 'LectorDemo2026'),
    ('maria', 'María', 'Hernández Ruiz', REGULAR, 'LectorDemo2026'),
    ('jorge', 'Jorge', 'Ramírez Soto', REGULAR, 'LectorDemo2026'),
]

# (título, autor, ISBN, editorial, año, ejemplares)
LIBROS = [
    ('Cien años de soledad', 'Gabriel García Márquez', '9780307474728', 'Vintage Español', 1967, 3),
    ('Pedro Páramo', 'Juan Rulfo', '9788437604183', 'Cátedra', 1955, 2),
    ('El laberinto de la soledad', 'Octavio Paz', '9786071603319', 'FCE', 1950, 2),
    ('Don Quijote de la Mancha', 'Miguel de Cervantes', '9788420412146', 'Alfaguara', 1605, 2),
    ('La casa de los espíritus', 'Isabel Allende', '9780525433477', 'Vintage Español', 1982, 1),
    ('Rayuela', 'Julio Cortázar', '9788437604572', 'Cátedra', 1963, 1),
    ('Ficciones', 'Jorge Luis Borges', '9780307950925', 'Vintage Español', 1944, 2),
    ('Como agua para chocolate', 'Laura Esquivel', '9780385721233', 'Anchor', 1989, 2),
    ('Clean Code', 'Robert C. Martin', '9780132350884', 'Prentice Hall', 2008, 2),
    ('Design Patterns', 'Erich Gamma y otros', '0201633612', 'Addison-Wesley', 1994, 1),
    ('The Pragmatic Programmer', 'Andrew Hunt y David Thomas', '020161622X', 'Addison-Wesley', 1999, 1),
    ('Introduction to Algorithms', 'Thomas H. Cormen y otros', '9780262033848', 'MIT Press', 2009, 2),
    ('El principito', 'Antoine de Saint-Exupéry', '9788478887194', 'Salamandra', 1943, 3),
]

# (usuario, ISBN, días atrás del préstamo, días de plazo, días atrás de devolución o None)
# Ordenados del más antiguo al más reciente para que las reglas se cumplan.
PRESTAMOS = [
    ('maria', '9788437604183', 150, 14, 140),   # devuelto a tiempo
    ('ana', '9780307474728', 120, 14, 100),     # devuelto con 6 días de retraso
    ('jorge', '9780307474728', 95, 14, 85),
    ('luis', '9780132350884', 80, 14, 60),      # devuelto con 6 días de retraso
    ('maria', '9780307474728', 70, 14, 58),
    ('ana', '9788478887194', 60, 14, 50),
    ('jorge', '9780132350884', 45, 14, 33),
    ('maria', '9788478887194', 40, 14, 30),
    ('luis', '9788437604572', 30, 14, None),    # VENCIDO (no se ha devuelto)
    ('ana', '9780307474728', 20, 14, 2),        # devuelto con 4 días de retraso
    ('jorge', '9786071603319', 10, 14, None),   # activo a tiempo
    ('ana', '9780132350884', 5, 14, None),      # activo a tiempo
    ('maria', '9788420412146', 3, 14, None),    # activo a tiempo
]


class Command(BaseCommand):
    help = 'Carga usuarios, libros y préstamos de ejemplo (contraseñas solo de demostración).'

    @transaction.atomic
    def handle(self, *args, **opciones):
        ConfiguracionBiblioteca.obtener()
        self._usuarios()
        self._libros()
        self._prestamos()
        self.stdout.write(self.style.SUCCESS('\nDatos de ejemplo listos.'))
        self.stdout.write('Administrador:  admin / AdminDemo2026')
        self.stdout.write('Usuarios:       ana, luis, maria, jorge / LectorDemo2026')

    def _usuarios(self):
        for username, nombre, apellidos, rol, contrasena in USUARIOS:
            if Usuario.objects.filter(username=username).exists():
                continue
            usuarios_services.crear_usuario(
                username=username, email=f'{username}@biblioteca.ejemplo', password=contrasena,
                first_name=nombre, last_name=apellidos, rol=rol,
            )
            self.stdout.write(f'  Usuario creado: {username}')

    def _libros(self):
        for titulo, autor, isbn, editorial, anio, ejemplares in LIBROS:
            if Libro.objects.filter(isbn=isbn).exists():
                continue
            libros_services.crear_libro({
                'titulo': titulo, 'autor': autor, 'isbn': isbn, 'editorial': editorial,
                'anio_publicacion': anio, 'ejemplares_totales': ejemplares,
            })
            self.stdout.write(f'  Libro creado: {titulo}')

    def _prestamos(self):
        if Prestamo.objects.exists():
            self.stdout.write('  Ya hay préstamos registrados; no se agregan préstamos de ejemplo.')
            return
        hoy = timezone.localdate()
        admin = Usuario.objects.get(username='admin')
        for username, isbn, dias_atras, plazo, devuelto_hace in PRESTAMOS:
            fecha = hoy - timedelta(days=dias_atras)
            prestamo = prestamos_services.registrar_prestamo(
                Usuario.objects.get(username=username), Libro.objects.get(isbn=isbn),
                fecha_prestamo=fecha, fecha_limite=fecha + timedelta(days=plazo), registrado_por=admin,
            )
            if devuelto_hace is not None:
                prestamos_services.registrar_devolucion(
                    prestamo, fecha_devolucion=hoy - timedelta(days=devuelto_hace))
        self.stdout.write(f'  Préstamos creados: {len(PRESTAMOS)}')
