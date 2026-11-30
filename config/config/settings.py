"""
Django settings para UniMarket (proyecto config).

La misma configuración funciona en local y en Render gracias a las
variables de entorno. Los valores sensibles nunca se guardan en el
repositorio: en local se usan valores de desarrollo y en producción se
leen de las variables configuradas en el panel de Render.

Para más información:
https://docs.djangoproject.com/en/6.1/topics/settings/
"""

import os
from pathlib import Path

import dj_database_url

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Carga opcional de un archivo .env local. El archivo .env está ignorado
# por Git y en Render no existe: allí se usan las variables del panel.
try:
    from dotenv import load_dotenv
except ImportError:
    pass
else:
    load_dotenv(BASE_DIR.parent / ".env")
    load_dotenv(BASE_DIR / ".env")


def env_bool(nombre, por_defecto=False):
    """Lee una variable de entorno booleana (true/1/si/yes/on)."""
    valor = os.environ.get(nombre)
    if valor is None:
        return por_defecto
    return valor.strip().lower() in ("1", "true", "yes", "on", "si", "sí")


# SECURITY WARNING: no dejes DEBUG activo en producción.
# En local se activa por defecto; en Render define DEBUG=False.
DEBUG = env_bool("DEBUG", True)


# SECURITY WARNING: la SECRET_KEY de producción debe ser privada.
# Localmente se usa una clave de desarrollo; en Render es obligatorio
# definir SECRET_KEY y nunca se sube al repositorio.
SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "django-insecure-solo-desarrollo-local-no-usar-en-produccion"
    else:
        raise RuntimeError(
            "Falta la variable de entorno SECRET_KEY. "
            "Configúrala en Render antes de iniciar el servicio."
        )


# Render expone el dominio público en RENDER_EXTERNAL_HOSTNAME.
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

ALLOWED_HOSTS += [
    host.strip()
    for host in os.environ.get("ALLOWED_HOSTS", "").split(",")
    if host.strip()
]

# Elimina duplicados conservando el orden.
ALLOWED_HOSTS = list(dict.fromkeys(ALLOWED_HOSTS))


# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "principal.apps.PrincipalConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise sirve los archivos estáticos en producción.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "principal.context_processors.resumen",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases
#
# En Render se define DATABASE_URL y se usa dj-database-url.
# En local, si no existe DATABASE_URL, se usa PostgreSQL con las
# variables DATABASE_* (o UM_DB_* por compatibilidad con run.bat).

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


def _config_local_db():
    """Lee config/db_config.bat (local, ignorado por Git) si existe.

    Permite que `python manage.py runserver` funcione en la computadora
    de desarrollo sin guardar credenciales en el repositorio. En Render
    el archivo no existe y se usan las variables de entorno.
    """
    archivo = BASE_DIR / "db_config.bat"
    if not archivo.is_file():
        return {}

    valores = {}
    for linea in archivo.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if not linea.lower().startswith("set "):
            continue
        linea = linea[4:].strip()
        if linea.startswith('"') and linea.endswith('"'):
            linea = linea[1:-1]
        if "=" in linea:
            clave, valor = linea.split("=", 1)
            valores[clave.strip().upper()] = valor.strip().strip('"')
    return valores


LOCAL_DB = _config_local_db()


def db_value(nombre_estandar, nombre_um, por_defecto=""):
    return (
        os.environ.get(nombre_estandar)
        or os.environ.get(nombre_um)
        or LOCAL_DB.get(nombre_estandar)
        or LOCAL_DB.get(nombre_um)
        or por_defecto
    )


if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            conn_health_checks=True,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": db_value("DATABASE_NAME", "UM_DB_NAME", "unimarket_v2"),
            "USER": db_value("DATABASE_USER", "UM_DB_USER", "postgres"),
            "PASSWORD": db_value("DATABASE_PASSWORD", "UM_DB_PASSWORD", ""),
            "HOST": db_value("DATABASE_HOST", "UM_DB_HOST", "127.0.0.1"),
            "PORT": db_value("DATABASE_PORT", "UM_DB_PORT", "5432"),
        }
    }


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = "es-mx"

TIME_ZONE = "America/Mexico_City"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# WhiteNoise comprime y versiona los estáticos en producción.
# En desarrollo se mantiene el storage normal para no exigir
# collectstatic antes de levantar runserver.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

if not DEBUG:
    STORAGES["staticfiles"] = {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    }


# Media files (credenciales, portadas subidas por usuarios)
# https://docs.djangoproject.com/en/6.1/topics/files/

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Detrás del proxy HTTPS de Render.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Dominios de confianza para formularios (CSRF) en Render.
CSRF_TRUSTED_ORIGINS = [
    origen.strip()
    for origen in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origen.strip()
]

if RENDER_EXTERNAL_HOSTNAME:
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_EXTERNAL_HOSTNAME}")

CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(CSRF_TRUSTED_ORIGINS))

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True


# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration
#
# En local los correos se imprimen en consola. En producción se usa
# SMTP, configurable por variables de entorno (opcional: el formulario
# de contacto también guarda el mensaje en la base de datos).

if DEBUG:
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.console.EmailBackend",
        },
    }
else:
    MAILERS = {
        "default": {
            "BACKEND": os.environ.get(
                "EMAIL_BACKEND",
                "django.core.mail.backends.smtp.EmailBackend",
            ),
            "OPTIONS": {
                "host": os.environ.get("EMAIL_HOST", "localhost"),
                "port": int(os.environ.get("EMAIL_PORT", "587")),
                "username": os.environ.get("EMAIL_HOST_USER", ""),
                "password": os.environ.get("EMAIL_HOST_PASSWORD", ""),
                "use_tls": env_bool("EMAIL_USE_TLS", True),
                "timeout": int(os.environ.get("EMAIL_TIMEOUT", "10")),
            },
        },
    }

CONTACTO_EMAIL = os.environ.get("CONTACTO_EMAIL", "admin@itp.edu.mx")
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL",
    "UniMarket <no-reply@unimarket.local>",
)
