from pathlib import Path
from ipaddress import ip_address
from threading import BoundedSemaphore
from wsgiref.util import FileWrapper

from django.conf import settings


ASSETS = {
    "viralstock.css": "text/css; charset=utf-8",
    "discovery.css": "text/css; charset=utf-8",
    "viralstock.js": "application/javascript",
    "theme.js": "application/javascript",
    "pwa.js": "application/javascript",
    "offline.js": "application/javascript",
    "offline.html": "text/html; charset=utf-8",
    "brand.svg": "image/svg+xml",
    "navigation.svg": "image/svg+xml",
    "pwa-192.png": "image/png",
    "pwa-512.png": "image/png",
}
ASSETS.update({f"visual-{name}.svg": "image/svg+xml" for name in (
    "food", "tech", "phones", "perfume", "pets", "home", "care", "market", "gaming", "fashion",
)})
RESTRICTED = (
    "/admin", "/cuenta/fuentes", "/cuenta/registro", "/cuenta/recuperar", "/cuenta/cambiar-clave",
    "/cuenta/clave-actualizada", "/cuenta/perfil", "/negocios/cotizaciones",
    "/negocios/oportunidades", "/cuenta/alertas", "/ahorro/mis-listas", "/ahorro/cotizaciones-privadas",
)
ALLOWED_POST = {
    "/cuenta/ingresar/", "/cuenta/salir/", "/negocios/", "/negocios/escenarios-de-mercado/",
}


def demo_context(request):
    return {"demo_mode": True, "demo_lan": settings.DEMO_LAN}


def reject(start_response, status, *, retry=False):
    headers = [("Content-Length", "0"), ("Cache-Control", "no-store")]
    if retry:
        headers.append(("Retry-After", "3"))
    start_response(status, headers)
    return []


class DemoOrigin:
    """Loopback origin with a closed gate until the exact host is known."""

    def __init__(self, lan_network=None):
        self.application = None
        self.hostname = None
        self.slots = BoundedSemaphore(6)
        self.lan_network = lan_network

    def __call__(self, environ, start_response):
        if self.application is None:
            return reject(start_response, "503 Service Unavailable", retry=True)
        if environ.get("HTTP_HOST", "").lower() != self.hostname:
            return reject(start_response, "400 Bad Request")
        if self.lan_network is not None:
            try:
                if ip_address(environ.get("REMOTE_ADDR", "")) not in self.lan_network:
                    return reject(start_response, "403 Forbidden")
            except ValueError:
                return reject(start_response, "403 Forbidden")
        scheme = environ["wsgi.url_scheme"]
        path = environ.get("PATH_INFO", "")
        method = environ["REQUEST_METHOD"]
        if self.lan_network is None and scheme != "https":
            if method not in {"GET", "HEAD"}:
                return reject(start_response, "403 Forbidden")
            start_response("308 Permanent Redirect", [
                ("Location", f"https://{self.hostname}/"), ("Cache-Control", "no-store"), ("Content-Length", "0"),
            ])
            return []
        if any(path == prefix or path.startswith(prefix + "/") for prefix in RESTRICTED):
            return reject(start_response, "404 Not Found")
        if self.lan_network is not None and path.rstrip("/") in {
            "/cuenta/ingresar", "/cuenta/salir", "/service-worker.js",
        }:
            return reject(start_response, "404 Not Found")
        if method not in {"GET", "HEAD"} and (method != "POST" or path not in ALLOWED_POST):
            return reject(start_response, "405 Method Not Allowed")
        if path.startswith("/static/"):
            asset = path.removeprefix("/static/")
            if asset not in ASSETS:
                return reject(start_response, "404 Not Found")
            file = Path(settings.BASE_DIR) / "static" / asset
            start_response("200 OK", [
                ("Content-Type", ASSETS[asset]), ("Content-Length", str(file.stat().st_size)),
                ("Cache-Control", "public, max-age=300"), ("X-Content-Type-Options", "nosniff"),
            ])
            return [] if method == "HEAD" else FileWrapper(file.open("rb"))
        if not self.slots.acquire(blocking=False):
            return reject(start_response, "429 Too Many Requests", retry=True)
        try:
            if self.lan_network is not None:
                def no_store(status, headers, exc_info=None):
                    safe_headers = [(name, value) for name, value in headers if name.lower() != "cache-control"]
                    return start_response(status, safe_headers + [("Cache-Control", "no-store")], exc_info)

                return self.application(environ, no_store)
            return self.application(environ, start_response)
        finally:
            self.slots.release()
