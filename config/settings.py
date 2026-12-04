"""
Configuración principal del Sistema de Gestión de Biblioteca.

Los datos sensibles (clave secreta y conexión a la base de datos) NO se
escriben aquí: se leen del archivo .env con python-decouple.
Revisa .env.example para saber qué variables existen.

Hay dos modos de funcionamiento:

- Modo MariaDB (normal): el .env tiene DB_NAME. Se usa MariaDB y la
  SECRET_KEY del .env es obligatoria.
- Modo revisión (arranque fácil): no hay .env o no tiene DB_NAME. Se usa
  SQLite (archivo db.sqlite3, ignorado por git), una clave de desarrollo y
  DEBUG=True, y se muestra un aviso en la terminal. Sirve para que alguien
  clone el repositorio y lo pruebe sin instalar MariaDB.
"""
import os
import sys
from pathlib import Path

from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# --- ¿MariaDB o SQLite? ------------------------------------------------------------
DB_NAME = config('DB_NAME', default='').strip()
USAR_SQLITE = not DB_NAME

# Clave SOLO para el modo revisión. No es secreta a propósito: nunca se usa
# con MariaDB, porque en ese modo la SECRET_KEY del .env es obligatoria.
CLAVE_DESARROLLO = 'clave-de-desarrollo-solo-para-revisar-el-proyecto-no-usar-en-produccion'

# --- Seguridad --------------------------------------------------------------
if USAR_SQLITE:
    SECRET_KEY = config('SECRET_KEY', default=CLAVE_DESARROLLO)
    DEBUG = config('DEBUG', default=True, cast=bool)
else:
    SECRET_KEY = config('SECRET_KEY')
    DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='127.0.0.1,localhost', cast=Csv())

# --- Aplicaciones -------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # API REST
    'rest_framework',
    'rest_framework.authtoken',
    # Aplicaciones del proyecto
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
    'django.middleware.csrf.CsrfViewMiddleware',  # Protección CSRF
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

# --- Base de datos ----------------------------------------------------------------------
if USAR_SQLITE:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
    # Aviso en la terminal. Con "runserver" Django carga esta configuración en dos
    # procesos; RUN_MAIN evita que el aviso salga repetido. settings_test.py
    # define BIBLIOTECA_SIN_AVISO para que no ensucie la salida de las pruebas.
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
    # El driver de MariaDB es opcional (requirements-mariadb.txt) para que el
    # proyecto se pueda instalar en una PC sin MariaDB. Si falta, lo explicamos.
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

# --- Usuarios y contraseñas ---------------------------------------------------------
AUTH_USER_MODEL = 'usuarios.Usuario'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
    # Validador propio: exige mayúscula, minúscula y número.
    {'NAME': 'usuarios.validators.ComplejidadContrasenaValidator'},
]

LOGIN_URL = 'usuarios:login'
LOGIN_REDIRECT_URL = 'core:inicio'
LOGOUT_REDIRECT_URL = 'usuarios:login'

# --- Idioma y zona horaria ------------------------------------------------------------
LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Mexico_City'
USE_I18N = True
USE_TZ = True

# --- Archivos estáticos (CSS, JavaScript) -------------------------------------------
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
# Permite que whitenoise sirva los estáticos aunque DEBUG=False (útil para
# ver las páginas de error 404/500 con estilos en tu computadora).
WHITENOISE_USE_FINDERS = True
# En desarrollo la carpeta staticfiles/ no existe hasta correr "collectstatic";
# ocultamos ese aviso porque los archivos se sirven desde static/.
import warnings  # noqa: E402

warnings.filterwarnings('ignore', message='No directory at', category=UserWarning)

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# --- Mensajes (alertas de éxito/error en pantalla) ----------------------------------
from django.contrib.messages import constants as mensajes  # noqa: E402

MESSAGE_TAGS = {mensajes.ERROR: 'error'}

# --- API REST (Django REST Framework) ----------------------------------------------------
REST_FRAMEWORK = {
    # Token primero: así una petición sin credenciales recibe 401 (no autenticado).
    # La sesión permite usar la API navegable estando logueado en la web (con CSRF).
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

# --- Cabeceras de seguridad ------------------------------------------------------------
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'

# --- Registro de errores (se muestran en la consola) -------------------------------
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'consola': {'class': 'logging.StreamHandler'}},
    'loggers': {
        'django': {'handlers': ['consola'], 'level': 'WARNING'},
        'biblioteca': {'handlers': ['consola'], 'level': 'INFO'},
    },
}
