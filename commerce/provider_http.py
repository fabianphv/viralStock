import json
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.views.decorators.debug import sensitive_variables
from django.utils import timezone


class ProviderError(ValueError):
    pass


class ProviderRateLimited(ProviderError):
    def __init__(self, retry_after):
        now = timezone.now()
        resume = now + timedelta(hours=1)
        if retry_after:
            try:
                if retry_after.isascii() and retry_after.isdecimal():
                    resume = now + timedelta(seconds=int(retry_after))
                else:
                    resume = parsedate_to_datetime(retry_after)
                    if timezone.is_naive(resume):
                        resume = now + timedelta(hours=1)
            except (OverflowError, TypeError, ValueError):
                pass
        self.resume_at = max(now + timedelta(minutes=1), resume)
        super().__init__("El proveedor devolvió HTTP 429. Reintento permitido desde "
                         f"{timezone.localtime(self.resume_at):%d-%m-%Y %H:%M:%S %Z}.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@sensitive_variables("url", "headers", "body", "request", "payload", "error")
def get_json(url, headers=None, body=None, *, max_bytes=1024 * 1024):
    request = Request(url, headers={"Accept": "application/json", **(headers or {})}, data=body)
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            payload = response.read(max_bytes + 1)
        if len(payload) > max_bytes:
            raise ProviderError("La respuesta superó el límite de tamaño.")
        return json.loads(payload)
    except HTTPError as error:
        if error.code == 429:
            raise ProviderRateLimited(error.headers.get("Retry-After") if error.headers else None) from None
        raise ProviderError(f"El proveedor devolvió HTTP {error.code}.") from None
    except (URLError, OSError, ValueError) as error:
        raise ProviderError("El proveedor no respondió con datos utilizables.") from None

