"""Configuración: con DB_NAME en el .env usa MariaDB; sin él, modo revisión con SQLite."""
import os
import sys
from pathlib import Path

from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

DB_NAME = config('DB_NAME', default='').strip()
USAR_SQLITE = not DB_NAME

# No es secreta a propósito: solo se usa en modo revisión; con MariaDB la SECRET_KEY del .env es obligatoria.
CLAVE_DESARROLLO = 'clave-de-desarrollo-solo-para-revisar-el-proyecto-no-usar-en-produccion'

if USAR_SQLITE:
    SECRET_KEY = config('SECRET_KEY', default=CLAVE_DESARROLLO)
    DEBUG = config('DEBUG', default=True, cast=bool)
else:
    SECRET_KEY = config('SECRET_KEY')
    DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='127.0.0.1,localhost', cast=Csv())

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'core',
    'usuarios',
    'libros',
    'prestamos',
    'reportes',
    'api',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

if USAR_SQLITE:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
    # RUN_MAIN evita el aviso doble de runserver; las pruebas lo apagan con BIBLIOTECA_SIN_AVISO.
    if os.environ.get('RUN_MAIN') != 'true' and not os.environ.get('BIBLIOTECA_SIN_AVISO'):
        print(
            '\n' + '=' * 72 + '\n'
            ' AVISO: no se encontró DB_NAME (falta el archivo .env o esa variable).\n'
            ' Se usa SQLite (db.sqlite3) con una clave de desarrollo y '
            f'DEBUG={DEBUG}.\n'
            ' Este modo es solo para revisar el proyecto. Para usar MariaDB crea\n'
            ' el archivo .env a partir de .env.example (docs/manual_instalacion.md).\n'
            + '=' * 72 + '\n',
            file=sys.stderr,
        )
else:
    # mysqlclient es opcional (requirements-mariadb.txt) para instalar sin MariaDB.
    try:
        import MySQLdb  # noqa: F401  (paquete mysqlclient)
    except ImportError as error:
        raise ImproperlyConfigured(
            'El archivo .env tiene DB_NAME (modo MariaDB), pero no está instalado '
            'el driver mysqlclient. Instálalo con:  pip install -r requirements-mariadb.txt'
        ) from error
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',  # sirve para MySQL y MariaDB
            'NAME': DB_NAME,
            'USER': config('DB_USER'),
            'PASSWORD': config('DB_PASSWORD'),
            'HOST': config('DB_HOST', default='127.0.0.1'),
            'PORT': config('DB_PORT', default='3306'),
            'OPTIONS': {
                'charset': 'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'usuarios.Usuario'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
    {'NAME': 'usuarios.validators.ComplejidadContrasenaValidator'},
]

LOGIN_URL = 'usuarios:login'
LOGIN_REDIRECT_URL = 'core:inicio'
LOGOUT_REDIRECT_URL = 'usuarios:login'

LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Mexico_City'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
# Sirve los estáticos con DEBUG=False para ver las páginas de error con estilos en local.
WHITENOISE_USE_FINDERS = True
# Sin collectstatic no existe staticfiles/; se oculta el aviso porque se sirve desde static/.
import warnings  # noqa: E402

warnings.filterwarnings('ignore', message='No directory at', category=UserWarning)

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

from django.contrib.messages import constants as mensajes  # noqa: E402

MESSAGE_TAGS = {mensajes.ERROR: 'error'}

REST_FRAMEWORK = {
    # Token primero para que una petición sin credenciales reciba 401 y no 403.
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'consola': {'class': 'logging.StreamHandler'}},
    'loggers': {
        'django': {'handlers': ['consola'], 'level': 'WARNING'},
        'biblioteca': {'handlers': ['consola'], 'level': 'INFO'},
    },
}
