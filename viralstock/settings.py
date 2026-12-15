import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("VIRALSTOCK_DEBUG") == "1"
TESTING = sys.argv[1:2] == ["test"]
SECRET_KEY = os.environ.get("VIRALSTOCK_SECRET_KEY", "")
if not SECRET_KEY:
    if not (DEBUG or TESTING):
        raise ImproperlyConfigured(
            "Falta VIRALSTOCK_SECRET_KEY en esta terminal. "
            "Para crear un administrador local, sigue el bloque de PowerShell del README."
        )
    SECRET_KEY = get_random_secret_key()

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("VIRALSTOCK_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    if host.strip()
]

if not (DEBUG or TESTING):
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv("VIRALSTOCK_HSTS_SECONDS", "0"))

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "viralstock-public"},
    "account_limits": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "viralstock-account-limits",
        "OPTIONS": {"MAX_ENTRIES": 5000},
    },
}


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'marketdata',
    'experience',
    'commerce',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'viralstock.access.AccountProtection',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'viralstock.urls'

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

WSGI_APPLICATION = 'viralstock.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

if os.getenv("VIRALSTOCK_SQLITE_WAL") == "1" and not TESTING:
    DATABASES["default"]["OPTIONS"] = {
        "init_command": "PRAGMA journal_mode=WAL", "timeout": 8, "transaction_mode": "IMMEDIATE",
    }


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'es-cl'

TIME_ZONE = 'America/Santiago'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'ahorro'
LOGOUT_REDIRECT_URL = 'home'

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"oauth_return": {"()": "commerce.logging_filters.RedactOAuthReturn"}},
    "formatters": {"viralstock_server": {
        "()": "django.utils.log.ServerFormatter", "format": "[{server_time}] {message}", "style": "{",
    }},
    "handlers": {"viralstock_server": {
        "class": "logging.StreamHandler", "formatter": "viralstock_server", "filters": ["oauth_return"],
    }},
    "loggers": {
        "django.server": {"handlers": ["viralstock_server"], "level": "INFO", "propagate": False},
        "django.request": {"handlers": ["viralstock_server"], "level": "WARNING", "propagate": False},
        "django.security": {"handlers": ["viralstock_server"], "level": "WARNING", "propagate": False},
    },
}


# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration

MAILERS = {
    'default': {
        'BACKEND': (
            'django.core.mail.backends.console.EmailBackend' if DEBUG
            else 'django.core.mail.backends.dummy.EmailBackend'
        ),
    },
}

if os.getenv("VIRALSTOCK_SMTP_HOST") and not TESTING:
    MAILERS["default"] = {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": os.environ["VIRALSTOCK_SMTP_HOST"],
            "port": int(os.getenv("VIRALSTOCK_SMTP_PORT", "587")),
            "username": os.getenv("VIRALSTOCK_SMTP_USER", ""),
            "password": os.getenv("VIRALSTOCK_SMTP_PASSWORD", ""),
            "use_tls": True,
            "timeout": 10,
        },
    }
    DEFAULT_FROM_EMAIL = os.getenv("VIRALSTOCK_FROM_EMAIL") or os.getenv("VIRALSTOCK_SMTP_USER") or "webmaster@localhost"
