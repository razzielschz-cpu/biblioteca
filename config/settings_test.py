"""
Configuración para correr las pruebas automatizadas SIN tocar MariaDB.

Usa SQLite (viene con Python), así las pruebas funcionan aunque no exista
el archivo .env y sin pedir permisos extra al usuario de MariaDB.

Uso:  python manage.py test --settings=config.settings_test
"""
import os

# Valores falsos solo para pruebas (no son secretos reales).
# setdefault: si ya existen en el entorno no se reemplazan.
for variable, valor in {
    'SECRET_KEY': 'clave-solo-para-pruebas-no-usar-en-produccion',
    'DB_NAME': 'prueba',
    'DB_USER': 'prueba',
    'DB_PASSWORD': 'prueba',
}.items():
    os.environ.setdefault(variable, valor)

from .settings import *  # noqa: E402,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        # Al correr "test" Django usa una base en memoria; este archivo solo
        # se usa si corres el servidor con esta configuración.
        'NAME': os.environ.get('SQLITE_PATH', str(BASE_DIR / 'db_pruebas.sqlite3')),  # noqa: F405
    }
}

# Hashear contraseñas rápido para que las pruebas no tarden.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

# Las pruebas provocan errores 403/404 a propósito; no los mostramos en consola.
LOGGING['loggers']['django']['level'] = 'CRITICAL'  # noqa: F405
