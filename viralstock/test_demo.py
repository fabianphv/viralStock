from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from wsgiref.util import setup_testing_defaults

from .demo_origin import DemoOrigin
from .demo import TunnelStartupError, find_hostname


class DemoOriginTests(TestCase):
    def setUp(self):
        self.origin = DemoOrigin()
        self.origin.hostname = "demo.trycloudflare.com"

    def request(self, path="/", method="GET", scheme="https"):
        environ = {"PATH_INFO": path, "HTTP_HOST": self.origin.hostname, "wsgi.url_scheme": scheme,
                   "REQUEST_METHOD": method}
        setup_testing_defaults(environ)
        observed = []
        result = self.origin(environ, lambda status, headers: observed.append((status, dict(headers))))
        try:
            return observed[0], b"".join(result)
        finally:
            if hasattr(result, "close"):
                result.close()

    def test_gate_and_control_plane(self):
        self.assertEqual(self.request()[0][0], "503 Service Unavailable")

        def app(_env, start):
            start("200 OK", [])
            return [b"public"]

        self.origin.application = app
        self.assertEqual(self.request(scheme="http")[0][1]["Location"], "https://demo.trycloudflare.com/")
        self.assertEqual(self.request(method="POST", scheme="http")[0][0], "403 Forbidden")
        for path in ("/admin", "/admin/login/", "/cuenta/fuentes", "/cuenta/fuentes/mercadolibre/retorno/",
                     "/cuenta/perfil/", "/static/../db.sqlite3", "/static/.env"):
            self.assertEqual(self.request(path)[0][0], "404 Not Found")
        self.assertEqual(self.request("/ahorro/precio/1/favorito/", method="POST")[0][0], "405 Method Not Allowed")
        self.assertEqual(self.request("/negocios/escenarios-de-mercado/", method="POST")[1], b"public")

    def test_admission_limit(self):
        self.origin.application = lambda *_: self.fail("Request should be rejected before Django")
        for _ in range(6):
            self.assertTrue(self.origin.slots.acquire(blocking=False))
        status, _ = self.request()
        self.assertEqual(status, ("429 Too Many Requests", {"Content-Length": "0", "Cache-Control": "no-store",
                                                           "Retry-After": "3"}))


class TunnelStartupTests(TestCase):
    def test_startup_requires_hostname_and_registered_connection(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            log, stop = path / "tunnel.log", path / "stop"
            process = Mock()
            process.poll.return_value = None
            log.write_text('| https://example.trycloudflare.com/ |\n', encoding="utf-8")
            with self.assertRaisesRegex(TunnelStartupError, "registrar la conexión"):
                find_hostname(process, log, stop, timeout=0)
            log.write_text('{"message":"│ https://example.trycloudflare.com │"}\nRegistered tunnel connection protocol=http2',
                           encoding="utf-8")
            self.assertEqual(find_hostname(process, log, stop), "example.trycloudflare.com")
            process.poll.return_value = 1
            with self.assertRaisesRegex(TunnelStartupError, "código 1"):
                find_hostname(process, log, stop)
            stop.touch()
            self.assertIsNone(find_hostname(process, log, stop))
