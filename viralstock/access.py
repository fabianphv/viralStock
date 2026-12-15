from hashlib import sha256

from django.core.cache import caches
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers


AUTH_LIMITS = {
    "/cuenta/ingresar/": ("login", 10),
    "/admin/login/": ("login", 10),
    "/cuenta/recuperar/": ("recovery", 5),
    "/cuenta/registro/": ("signup", 5),
}
WINDOW = 300


class AccountProtection:
    """Limit expensive anonymous writes and keep account responses private."""

    def __init__(self, handler):
        self.handler = handler

    def __call__(self, request):
        route = AUTH_LIMITS.get(request.path_info)
        if route and request.method == "POST":
            scope, limit = route
            remote = request.META.get("REMOTE_ADDR", "unknown")
            identity = sha256(remote.encode()).hexdigest()
            key = f"{scope}:{identity}"
            store = caches["account_limits"]
            if store.add(key, 1, WINDOW):
                attempts = 1
            else:
                try:
                    attempts = store.incr(key)
                except ValueError:
                    store.add(key, 1, WINDOW)
                    attempts = 1
            if attempts > limit:
                response = HttpResponse("Demasiados intentos. Vuelve a intentarlo en unos minutos.",
                                        status=429, content_type="text/plain; charset=utf-8")
                response["Retry-After"] = str(WINDOW)
                add_never_cache_headers(response)
                return response

        response = self.handler(request)
        if (request.path_info.startswith(("/cuenta/", "/admin/", "/negocios/cotizaciones/"))
                or request.user.is_authenticated):
            add_never_cache_headers(response)
        return response
