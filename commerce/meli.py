import base64
import hashlib
import os
import secrets
import threading
from time import time
from urllib.parse import urlencode, urlsplit

from django.views.decorators.debug import sensitive_variables

from .models import CommercialSource
from .provider_http import ProviderError, get_json

AUTHORIZE = "https://auth.mercadolibre.cl/authorization"
TOKEN = "https://api.mercadolibre.com/oauth/token"
TRENDS = "https://api.mercadolibre.com/trends/MLC"
TOKENS = {}
LOCK = threading.Lock()


def configured():
    return all(os.environ.get(name) for name in (
        "VIRALSTOCK_MELI_CLIENT_ID", "VIRALSTOCK_MELI_CLIENT_SECRET", "VIRALSTOCK_MELI_REDIRECT_URI",
    ))


@sensitive_variables("secret")
def configuration():
    client = os.environ.get("VIRALSTOCK_MELI_CLIENT_ID")
    secret = os.environ.get("VIRALSTOCK_MELI_CLIENT_SECRET")
    uri = os.environ.get("VIRALSTOCK_MELI_REDIRECT_URI", "")
    parsed = urlsplit(uri)
    if (not client or not secret or parsed.scheme != "https" or not parsed.hostname
            or parsed.username or parsed.query or parsed.fragment
            or parsed.path != "/cuenta/fuentes/mercadolibre/retorno/"):
        raise ProviderError("Configura el ID, secreto y URL HTTPS exacta de retorno de Mercado Libre.")
    source = CommercialSource.objects.filter(integration_key="meli").first()
    if not source or not source.usable:
        raise ProviderError("Documenta y aprueba los permisos aplicables de Mercado Libre.")
    return client, secret, uri


@sensitive_variables("verifier", "state")
def start(session):
    client, _, uri = configuration()
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(32)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    session["meli_oauth"] = {"state": state, "verifier": verifier, "until": time() + 600}
    return AUTHORIZE + "?" + urlencode({
        "response_type": "code", "client_id": client, "redirect_uri": uri, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256", "scope": "read offline_access",
    })


@sensitive_variables("secret", "data", "token", "payload")
def exchange(client, secret, **data):
    payload = urlencode({"client_id": client, "client_secret": secret, **data}).encode()
    token = get_json(TOKEN, {"Content-Type": "application/x-www-form-urlencoded"}, payload)
    if (not isinstance(token, dict) or not token.get("access_token")
            or type(token.get("expires_in")) is not int or token["expires_in"] <= 0):
        raise ProviderError("Mercado Libre no entregó un token utilizable.")
    return {
        "access": token["access_token"], "refresh": token.get("refresh_token"),
        "until": time() + token["expires_in"] - 30,
    }


@sensitive_variables("temporary", "code", "state", "secret")
def finish(user_id, session, state, code):
    temporary = session.pop("meli_oauth", None)
    if (not temporary or not state or not state.isascii() or not code or len(code) > 2048
            or temporary["until"] < time()
            or not secrets.compare_digest(temporary["state"], state)):
        raise ProviderError("El retorno OAuth expiró o su estado no coincide.")
    client, secret, uri = configuration()
    with LOCK:
        TOKENS[user_id] = exchange(
            client, secret, grant_type="authorization_code", code=code,
            redirect_uri=uri, code_verifier=temporary["verifier"],
        )


def connected(user_id):
    with LOCK:
        return user_id in TOKENS


@sensitive_variables("secret", "token", "access")
def trends(user_id):
    client, secret, _ = configuration()
    with LOCK:
        token = TOKENS.get(user_id)
        if not token:
            raise ProviderError("Vincula tu cuenta de Mercado Libre.")
        if token["until"] <= time():
            if not token["refresh"]:
                TOKENS.pop(user_id, None)
                raise ProviderError("La sesión expiró. Vuelve a vincularla.")
            TOKENS.pop(user_id, None)
            token = exchange(client, secret, grant_type="refresh_token", refresh_token=token["refresh"])
            TOKENS[user_id] = token
        access = token["access"]
    raw = get_json(TRENDS, {"Authorization": f"Bearer {access}"})
    if not isinstance(raw, list):
        raise ProviderError("Mercado Libre devolvió un formato inesperado.")
    results = []
    for row in raw[:50]:
        if not isinstance(row, dict) or not isinstance(row.get("keyword"), str):
            continue
        url = row.get("url")
        parsed = urlsplit(url) if isinstance(url, str) else None
        if (parsed and parsed.scheme == "https" and not parsed.username
                and (parsed.hostname == "mercadolibre.cl" or (parsed.hostname or "").endswith(".mercadolibre.cl"))):
            results.append({"keyword": row["keyword"][:180], "url": url})
    return results

