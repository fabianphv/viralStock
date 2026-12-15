"""Bounded loopback benchmark for a restored ViralStock working copy."""
import argparse
import ctypes
import http.client
import logging
import multiprocessing
import os
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event


ROOT = Path(__file__).resolve().parents[1]
PATHS = (
    "/", "/ahorro/?q=Tomate", "/ahorro/mayoristas/?q=Tomate",
    "/ahorro/supermercados/historico/?q=leche", "/negocios/radar/",
    "/negocios/demanda-publica/", "/negocios/escenarios-de-mercado/",
)


def serve(channel):
    from django.core.wsgi import get_wsgi_application
    from waitress import create_server

    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "viralstock.settings")
    os.environ["VIRALSTOCK_DEBUG"] = "1"
    os.environ.pop("VIRALSTOCK_SECRET_KEY", None)
    application = get_wsgi_application()
    logging.getLogger("waitress.queue").setLevel(logging.ERROR)
    server = create_server(application, host="127.0.0.1", port=0, threads=8, backlog=256,
                           connection_limit=600, expose_tracebacks=False)
    channel.send(server.effective_port)

    def stats():
        for _ in iter(channel.recv, "stop"):
            channel.send((time.process_time(), peak_memory()))

    from threading import Thread
    Thread(target=stats, daemon=True).start()
    server.run()


def peak_memory():
    if os.name != "nt":
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 ** (2 if sys.platform == "darwin" else 1))
    fields = ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
              "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")

    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("PageFaultCount", ctypes.c_uint32)] + [
            (name, ctypes.c_size_t) for name in fields
        ]

    data = Counters()
    data.cb = ctypes.sizeof(data)
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    process = ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess())
    return (data.PeakWorkingSetSize / 1024 ** 2
            if ctypes.windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(data), data.cb) else None)


def request(port, path):
    start = time.perf_counter()
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=12)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        response.read()
        result = response.status
    except (OSError, http.client.HTTPException) as error:
        result = type(error).__name__
    finally:
        connection.close()
    return (time.perf_counter() - start) * 1000, result


def wave(port, users):
    start = Event()

    def visit(index):
        start.wait()
        return [request(port, PATHS[(index + step) % len(PATHS)]) for step in range(2)]

    with ThreadPoolExecutor(max_workers=users) as executor:
        visits = [executor.submit(visit, index) for index in range(users)]
        start.set()
        return [item for visit in visits for item in visit.result()]


def summarize(label, rows, elapsed, cpu, memory):
    samples = sorted(row[0] for row in rows)
    failures = {}
    for _, status in rows:
        if status != 200:
            failures[status] = failures.get(status, 0) + 1
    p95 = samples[(95 * len(samples) - 1) // 100]
    print(f"{label}: n={len(rows)} errors={failures} p50={statistics.median(samples):.0f}ms "
          f"p95={p95:.0f}ms max={samples[-1]:.0f}ms wall={elapsed:.2f}s "
          f"server_cpu={cpu:.2f}s peak_rss={memory:.1f}MiB", flush=True)
    return not failures and p95 < 1500


def main(args):
    if not (ROOT / ".isolated-audit-db").is_file():
        raise SystemExit("Run this benchmark from an isolated restoration with an audit marker.")
    if args.orders and not args.orders.is_file():
        raise SystemExit("The official order ZIP does not exist.")
    parent, child = multiprocessing.Pipe()
    worker = multiprocessing.Process(target=serve, args=(child,))
    worker.start()
    try:
        if not parent.poll(20):
            raise SystemExit("The isolated server failed to start.")
        port = parent.recv()
        for path in PATHS:
            if request(port, path)[1] != 200:
                raise SystemExit(f"Warm-up failed: {path}")

        def measurement(label, produce):
            parent.send("measure")
            initial, _ = parent.recv()
            started = time.perf_counter()
            rows = produce()
            elapsed = time.perf_counter() - started
            parent.send("measure")
            cpu, memory = parent.recv()
            return summarize(label, rows, elapsed, cpu - initial, memory)

        suitable = True
        for users in (10, 50, 100):
            suitable = measurement(str(users), lambda: wave(port, users)) and suitable
        if args.try_500 and suitable:
            measurement("500", lambda: wave(port, 500))
        if args.orders:
            def overlap():
                env = {**os.environ, "VIRALSTOCK_DEBUG": "1"}
                reset = (
                    "from commerce.models import ProcurementArchive; "
                    "ProcurementArchive.objects.filter(kind='oc',month='2026-11-01').update(version='audit-replay')"
                )
                subprocess.run([sys.executable, "manage.py", "shell", "-c", reset], cwd=ROOT, env=env, check=True)
                command = [sys.executable, "manage.py", "import_procurement_archive", "oc", "2026-11",
                           "--file", str(args.orders.resolve())]
                with subprocess.Popen(command, cwd=ROOT, env=env) as importer:
                    results = []
                    while importer.poll() is None:
                        results.extend(wave(port, 50))
                        time.sleep(.3)
                    if importer.returncode:
                        raise SystemExit(f"Isolated import failed with exit code {importer.returncode}.")
                return results
            measurement("50 during official import", overlap)
    finally:
        worker.terminate()
        worker.join(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--orders", type=Path)
    parser.add_argument("--try-500", action="store_true")
    main(parser.parse_args())
