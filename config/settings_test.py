"""Pruebas con SQLite, sin .env ni MariaDB: python manage.py test --settings=config.settings_test"""
import os

# Las variables de entorno tienen prioridad sobre el .env: fuerzan el modo SQLite.
os.environ['DB_NAME'] = ''
os.environ['BIBLIOTECA_SIN_AVISO'] = '1'
# Clave falsa solo para pruebas (no es un secreto real).
os.environ.setdefault('SECRET_KEY', 'clave-solo-para-pruebas-no-usar-en-produccion')

from .settings import *  # noqa: E402,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        # "test" usa una base en memoria; este archivo solo se usa con runserver.
        'NAME': os.environ.get('SQLITE_PATH', str(BASE_DIR / 'db_pruebas.sqlite3')),  # noqa: F405
    }
}

# Hashear contraseñas rápido para que las pruebas no tarden.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

# Las pruebas provocan errores 403/404 a propósito; no los mostramos en consola.
LOGGING['loggers']['django']['level'] = 'CRITICAL'  # noqa: F405
