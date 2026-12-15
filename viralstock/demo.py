"""Start or validate a temporary, loopback-only Waitress demonstration."""
import argparse
import http.client
import ipaddress
import os
import re
import shutil
import subprocess
import time
from contextlib import contextmanager
from http.cookies import SimpleCookie
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlencode


HOSTNAME = re.compile(r'''https://([a-z0-9-]{1,63}\.trycloudflare\.com)(?=$|[\s/|"'])''')
REGISTERED = "Registered tunnel connection"
LOCAL_HOST = "viralstock.invalid"
PRIVATE_LAN = tuple(ipaddress.IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


class TunnelStartupError(RuntimeError):
    pass


@contextmanager
def one_demo(root):
    import msvcrt

    with (root / "demo.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise SystemExit("Ya hay una demostración activa.") from error
        active = root / "active.txt"
        stop = root / "stop.txt"
        stop.unlink(missing_ok=True)
        active.touch()
        try:
            yield stop
        finally:
            active.unlink(missing_ok=True)
            stop.unlink(missing_ok=True)


def configure(directory, lan_host=None):
    for key in list(os.environ):
        if key.startswith("VIRALSTOCK_"):
            del os.environ[key]
    os.environ.update(
        DJANGO_SETTINGS_MODULE="viralstock.demo_settings",
        VIRALSTOCK_SECRET_KEY=token_urlsafe(48),
        VIRALSTOCK_DEMO_HOST=lan_host or LOCAL_HOST,
        VIRALSTOCK_DEMO_RUN_DIR=str(directory),
    )
    if lan_host:
        os.environ["VIRALSTOCK_DEMO_LAN"] = "1"


def find_hostname(process, log, stop, timeout=90):
    deadline = time.monotonic() + timeout
    while not stop.exists():
        exit_code = process.poll()
        output = log.read_text(encoding="utf-8", errors="replace")
        match = HOSTNAME.search(output)
        if exit_code is None and match and REGISTERED in output:
            return match[1]
        if exit_code is not None or time.monotonic() >= deadline:
            phase = "registrar la conexión con Cloudflare" if match else "recibir el hostname de Quick Tunnel"
            reason = f"cloudflared terminó con código {exit_code}" if exit_code is not None else f"se agotaron {timeout} s"
            raise TunnelStartupError(f"No se pudo {phase}: {reason}.")
        time.sleep(.25)
    return None


def request(port, host, path, *, https=True, method="GET", headers=None, fields=None, override_host=None,
            address="127.0.0.1"):
    connection = http.client.HTTPConnection(address, port, timeout=15)
    values = {"Host": override_host or host, **(headers or {})}
    if https:
        values["X-Forwarded-Proto"] = "https"
    if fields is not None:
        values["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        connection.request(method, path, urlencode(fields) if fields is not None else None, values)
        result = connection.getresponse()
        return result.status, result.getheaders(), result.read()
    finally:
        connection.close()


def smoke(port, host, credentials):
    from commerce.active_procurement import active_notices

    def send(path, **kwargs):
        return request(port, host, path, **kwargs)

    assert send("/", https=False)[0] == 308
    assert send("/", override_host="other.invalid", headers={"X-Forwarded-Host": host})[0] == 400
    for path in (
        "/admin/", "/cuenta/fuentes/", "/cuenta/fuentes/mercadolibre/retorno/",
        "/cuenta/registro/", "/cuenta/recuperar/", "/db.sqlite3", "/.env",
        "/backups/viralstock.sqlite3", "/static/db.sqlite3", "/static/admin/css/base.css",
        "/static/../demo.sqlite3", "/viralstock/settings.py",
    ):
        assert send(path)[0] == 404, path
    for path in ("/", "/ahorro/", "/negocios/", "/negocios/radar/", "/negocios/demanda-publica/",
                 "/manifest.webmanifest", "/service-worker.js", "/pwa/datos-publicos.json",
                 "/static/pwa-192.png", "/static/pwa-512.png", "/static/offline.html",
                 "/static/viralstock.css", "/static/discovery.css", "/static/navigation.svg",
                 "/static/viralstock.js", "/static/visual-market.svg"):
        assert send(path)[0] == 200, path
    path = "/negocios/escenarios-de-mercado/?region=6&commune=06101"
    status, _, body = send(path)
    regional = list(active_notices(6, agile=True))
    assert status == 200 and b"Rancagua" in body and b"mobile-tabs" in body
    if regional:
        assert "Compra Ágil · Región compradora".encode() in body
        assert all(row.source_url.encode() in body for row in regional)

    login = "/cuenta/ingresar/"
    csrf_name = "__Host-viralstock-demo-csrf"
    session_name = "__Host-viralstock-demo"
    for username, password in credentials.items():
        status, headers, _ = send(login)
        assert status == 200
        cookies = SimpleCookie()
        for key, value in headers:
            if key.lower() == "set-cookie":
                cookies.load(value)
        assert cookies[csrf_name]["secure"]
        assert any(key.lower() == "strict-transport-security" for key, _ in headers)
        cookie = f"{csrf_name}={cookies[csrf_name].value}"
        data = {"username": username, "password": password, "csrfmiddlewaretoken": cookies[csrf_name].value}
        assert send(login, method="POST", fields=data, headers={"Cookie": cookie, "Origin": "https://other.invalid"})[0] == 403
        status, headers, _ = send(login, method="POST", headers={"Cookie": cookie, "Origin": f"https://{host}"}, fields=data)
        assert status == 302
        for key, value in headers:
            if key.lower() == "set-cookie":
                cookies.load(value)
        assert cookies[session_name]["secure"] and cookies[session_name]["httponly"]
        assert cookies[session_name]["samesite"] == "Lax"
        cookie = "; ".join(f"{name}={value.value}" for name, value in cookies.items())
        status, headers, body = send("/negocios/demanda-publica/?plan=full", headers={"Cookie": cookie})
        plan_label = b"Negocios Premium" if username == "demo-negocios" else b"Gratuito"
        assert status == 200 and plan_label in body
        assert "no-store" in dict((k.lower(), v) for k, v in headers)["cache-control"]
        status, _, body = send(
            "/negocios/escenarios-de-mercado/", method="POST",
            headers={"Cookie": cookie, "Origin": f"https://{host}"},
            fields={
                "csrfmiddlewaretoken": cookies[csrf_name].value, "region": 6, "commune": "06101",
                "q": "insumos", "budget": 100000,
                "lots": 1, "transport": 1000, "extra": 0, "commission": 5, "loss": 10,
            },
        )
        assert status == 200 and plan_label in body and b"escenarios con excedente estimado" in body
        assert b"Rancagua" in body and b'name="budget" value="100000"' in body
        assert send("/admin/", headers={"Cookie": cookie})[0] == 404
        assert send("/cuenta/fuentes/", headers={"Cookie": cookie})[0] == 404
        assert send(
            "/cuenta/salir/", method="POST", headers={"Cookie": cookie, "Origin": f"https://{host}"},
            fields={"csrfmiddlewaretoken": cookies[csrf_name].value},
        )[0] == 302
    print("Pruebas locales de Waitress, HTTPS del proxy, CSRF, PWA y cuentas superadas.", flush=True)


def smoke_lan(address, port, host):
    def send(path, **kwargs):
        return request(port, host, path, address=address, https=False, **kwargs)

    for path in ("/", "/ahorro/", "/negocios/radar/", "/static/viralstock.css"):
        assert send(path)[0] == 200, path
    for path in ("/admin/", "/cuenta/ingresar/", "/cuenta/fuentes/", "/db.sqlite3", "/.env"):
        assert send(path)[0] == 404, path
    assert send("/", override_host="other.invalid")[0] == 400
    scenario = "/negocios/escenarios-de-mercado/"
    query = scenario + "?region=6&commune=06101"
    status, headers, body = send(query)
    assert status == 200 and b"Rancagua" in body
    assert b'href="/cuenta/ingresar/"' not in body
    assert send(scenario, method="POST")[0] == 403
    cookies = SimpleCookie()
    for name, value in headers:
        if name.lower() == "set-cookie":
            cookies.load(value)
    token = cookies["viralstock-lan-csrf"].value
    fields = {"csrfmiddlewaretoken": token, "region": 6, "commune": "06101", "budget": 100000,
              "lots": 1, "transport": 0, "extra": 0, "commission": 0, "loss": 0}
    cookie = {"Cookie": f"viralstock-lan-csrf={token}"}
    assert send(scenario, method="POST", fields=fields, headers=cookie | {"Origin": "http://wrong.invalid"})[0] == 403
    status, _, body = send(scenario, method="POST", fields=fields, headers=cookie | {"Origin": f"http://{host}"})
    assert status == 200 and b"escenarios con excedente estimado" in body
    budget = {"csrfmiddlewaretoken": token, "a-budget": 100000, "a-purchase": 3000,
              "a-sale": 5000, "a-units": 10, "a-transport": 0, "a-commission": 0, "a-extra": 0}
    status, _, body = send("/negocios/", method="POST", fields=budget, headers=cookie | {"Origin": f"http://{host}"})
    assert status == 200 and b"Resultados estimados" in body
    print(f"Dirección WiFi verificada desde este equipo: http://{host}/", flush=True)
    print("Pruebas WiFi superadas: escucha IPv4, origen exacto, acceso bloqueado a cuentas y CSRF.", flush=True)


def run(root, executable, duration, publish, protocol, lan=None, port=0, verify_only=False):
    from waitress import create_server

    with one_demo(root) as stop, TemporaryDirectory(prefix="sesion-", dir=root) as workspace:
        directory = Path(workspace)
        address = str(lan.ip) if lan else "127.0.0.1"
        lan_host = f"{address}:{port}" if lan else None
        configure(directory, lan_host)
        from django import setup
        from django.core.cache import caches
        from django.conf import settings
        from django.core.wsgi import get_wsgi_application
        from django.db import connections

        setup()
        from .demo_data import prepare_demo
        from .demo_origin import DemoOrigin

        try:
            credentials = prepare_demo(stop, anonymous=bool(lan))
        finally:
            connections.close_all()
        if credentials is None or stop.exists():
            print("Demostración detenida antes de servir solicitudes.", flush=True)
            return
        origin = DemoOrigin(lan.network if lan else None)
        proxy = {} if lan else {"trusted_proxy": "127.0.0.1", "trusted_proxy_count": 1,
                                "trusted_proxy_headers": {"x-forwarded-proto"}}
        server = create_server(
            origin, host=address, port=port, threads=8, connection_limit=40, backlog=20,
            channel_timeout=20, max_request_body_size=64 * 1024, max_request_header_size=16 * 1024,
            clear_untrusted_proxy_headers=True, **proxy,
        )
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        tunnel = None
        log = None
        last_log = root / "cloudflared-ultimo.log"
        try:
            hostname = lan_host or LOCAL_HOST
            if publish:
                if stop.exists():
                    return
                log = directory / "tunnel.log"
                profile = {
                    key: value for key, value in os.environ.items()
                    if key.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}
                }
                profile.update(USERPROFILE=workspace, HOME=workspace)
                with log.open("wb") as output:
                    tunnel = subprocess.Popen(
                        [str(executable), "tunnel", "--no-autoupdate", "--protocol", protocol, "--url",
                         f"http://127.0.0.1:{server.effective_port}"],
                        cwd=workspace, env=profile, stdin=subprocess.DEVNULL, stdout=output,
                        stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                hostname = find_hostname(tunnel, log, stop)
                if hostname is None:
                    print("Demostración detenida durante la conexión del túnel.", flush=True)
                    return
            settings.ALLOWED_HOSTS = [address if lan else hostname]
            settings.CSRF_TRUSTED_ORIGINS = [f"{'http' if lan else 'https'}://{hostname}"]
            origin.hostname = hostname
            origin.application = get_wsgi_application()
            if lan:
                def capture_status(status, headers):
                    assert status == "403 Forbidden"

                origin({"HTTP_HOST": hostname, "REMOTE_ADDR": "203.0.113.10",
                        "HTTP_X_FORWARDED_FOR": address}, capture_status)
                smoke_lan(address, port, hostname)
            else:
                smoke(server.effective_port, hostname, credentials)
            caches["account_limits"].clear()
            if lan and not verify_only:
                print(f"URL WiFi: http://{hostname}/", flush=True)
                deadline = time.monotonic() + duration * 60
                while not stop.exists() and time.monotonic() < deadline:
                    time.sleep(.5)
            elif publish:
                print(f"URL de demostración: https://{hostname}/", flush=True)
                print("Comparte contraseñas de prueba solo con las personas invitadas.", flush=True)
                for username, password in credentials.items():
                    print(f"{username}  {password}", flush=True)
                deadline = time.monotonic() + duration * 60
                while not stop.exists() and tunnel.poll() is None and time.monotonic() < deadline:
                    time.sleep(.5)
                print("Demostración detenida.", flush=True)
        except TunnelStartupError as error:
            raise SystemExit(f"{error} Registro de cloudflared: {last_log}") from None
        finally:
            origin.application = None
            try:
                if tunnel and tunnel.poll() is None:
                    tunnel.terminate()
                    try:
                        tunnel.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        tunnel.kill()
                        tunnel.wait(timeout=5)
                if log is not None and log.is_file():
                    shutil.copyfile(log, last_log)
            finally:
                server.close()
                thread.join(2)
                connections.close_all()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--cloudflared", type=Path)
    parser.add_argument("--minutes", type=int, default=45, choices=range(5, 121))
    parser.add_argument("--protocol", choices=("auto", "http2", "quic"), default="auto")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish-authorized", action="store_true")
    mode.add_argument("--lan", type=ipaddress.IPv4Interface)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.lan and (not any(args.lan.network.subnet_of(network) for network in PRIVATE_LAN)
                     or not 1024 <= args.port <= 65535):
        parser.error("WiFi requiere una subred IPv4 privada y un puerto entre 1024 y 65535.")
    if args.publish_authorized and not (args.cloudflared and args.cloudflared.is_file()):
        parser.error("Indica un ejecutable aprobado de cloudflared.")
    root = args.runtime.resolve()
    project = Path(__file__).resolve().parents[1]
    if root == project or project in root.parents:
        parser.error("La carpeta de demostración debe estar fuera del proyecto.")
    root.mkdir(parents=True, exist_ok=True)
    run(root, args.cloudflared.resolve() if args.cloudflared else None, args.minutes, args.publish_authorized,
        args.protocol, args.lan, args.port if args.lan else 0, args.verify_only)


if __name__ == "__main__":
    main()
