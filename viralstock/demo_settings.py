"""Settings for the disposable public-data demonstration."""
import re

from .settings import *  # noqa: F403


DEMO_ROOT = Path(os.environ["VIRALSTOCK_DEMO_RUN_DIR"]).resolve(strict=True)
DEMO_DB = DEMO_ROOT / "demo.sqlite3"
if BASE_DIR in DEMO_ROOT.parents or DEMO_ROOT == BASE_DIR or DEMO_DB.is_symlink():
    raise ImproperlyConfigured("La demostración requiere una base separada del proyecto.")

DEMO_HOST = os.environ["VIRALSTOCK_DEMO_HOST"]
DEMO_LAN = os.environ.get("VIRALSTOCK_DEMO_LAN") == "1"
host_pattern = r"[0-9.]+:[0-9]+" if DEMO_LAN else r"[a-z0-9-]+\.(?:trycloudflare\.com|invalid)"
if not re.fullmatch(host_pattern, DEMO_HOST):
    raise ImproperlyConfigured("Hostname de demostración inválido.")

DEBUG = False
ALLOWED_HOSTS = [DEMO_HOST.split(":")[0]]
CSRF_TRUSTED_ORIGINS = [f"{'http' if DEMO_LAN else 'https'}://{DEMO_HOST}"]
USE_X_FORWARDED_HOST = False
SECURE_SSL_REDIRECT = not DEMO_LAN
SECURE_HSTS_SECONDS = 0 if DEMO_LAN else 300
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = not DEMO_LAN
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_NAME = "__Host-viralstock-demo"
CSRF_COOKIE_NAME = "viralstock-lan-csrf" if DEMO_LAN else "__Host-viralstock-demo-csrf"
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 7200
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.dummy.EmailBackend"}}
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DEMO_DB}}
TEMPLATES[0]["OPTIONS"]["context_processors"] += ["viralstock.demo_origin.demo_context"]
