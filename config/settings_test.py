"""
Configuración para correr las pruebas automatizadas SIN tocar MariaDB.

Usa SQLite (viene con Python), así las pruebas funcionan aunque no exista
el archivo .env y sin pedir permisos extra al usuario de MariaDB.

Uso:  python manage.py test --settings=config.settings_test
"""
import os

# Forzamos el modo SQLite de settings.py aunque el .env tenga datos de MariaDB
# (las variables de entorno tienen prioridad sobre el .env). Así las pruebas no
# necesitan el driver mysqlclient ni un servidor MariaDB.
os.environ['DB_NAME'] = ''
os.environ['BIBLIOTECA_SIN_AVISO'] = '1'  # no imprimir el aviso del modo revisión
# Clave falsa solo para pruebas (no es un secreto real).
os.environ.setdefault('SECRET_KEY', 'clave-solo-para-pruebas-no-usar-en-produccion')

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
