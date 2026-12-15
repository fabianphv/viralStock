"""Build a source-only copy for review before the first public commit."""
import argparse
import re
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOP_FILES = {".env.example", ".gitignore", "README.md", "ROADMAP.md", "manage.py",
             "requirements.txt", "requirements-production.txt"}
TREES = {"commerce", "docs", "experience", "marketdata", "scripts", "static", "templates", "viralstock"}
TEXT_TYPES = {".css", ".html", ".js", ".json", ".md", ".ps1", ".py", ".svg", ".txt"}
EXCLUDED = {"__pycache__", "backups", "secrets", "credentials", "node_modules", "staticfiles"}
PATTERNS = {
    "clave privada PEM": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    "token reconocido": r"\b(?:gh[pousr]_[\w]{30,}|github_pat_[\w]{40,}|AKIA[A-Z0-9]{16}|xox[baprs]-[\w-]{16,})\b",
    "ruta de perfil personal": r"(?:[A-Za-z]:[\\/]+Users[\\/]+|/home/)[\w.-]+[\\/]",
    "dirección de correo personal": r"(?i)\b[\w.+-]+@(?:gmail|hotmail|outlook|live|yahoo|icloud)\.[a-z.]+\b",
    "secreto literal": r"(?im)^[ \t]*(?:VIRALSTOCK_(?:SECRET_KEY|CHILECOMPRA_TICKET(?:_DPAPI)?|MELI_CLIENT_SECRET|PRICTO_API_KEY|SMTP_PASSWORD)|SECRET_KEY)[ \t]*=[ \t]*(?:['\"][^\r\n'\"]{16,}['\"]|[A-Za-z0-9_-]{24,}[ \t]*$)",
}


def candidates():
    for name in sorted(TOP_FILES):
        yield ROOT / name
    for tree in sorted(TREES):
        for path in sorted((ROOT / tree).rglob("*")):
            relative = path.relative_to(ROOT)
            if not path.is_file() or any(part.startswith(".") or part in EXCLUDED for part in relative.parts):
                continue
            if path.suffix in TEXT_TYPES or (path.suffix == ".png" and tree in {"docs", "static"}):
                yield path


def main(destination):
    destination = destination.resolve()
    if destination == ROOT or ROOT in destination.parents or destination.exists():
        raise SystemExit("Indica una carpeta nueva fuera del proyecto y sus respaldos.")
    files = list(candidates())
    for path in files:
        relative = path.relative_to(ROOT)
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise SystemExit(f"Enlace fuera del árbol permitido en {relative}.")
        if path.stat().st_size > 8 * 1024 * 1024:
            raise SystemExit(f"Archivo de más de 8 MiB en {relative}.")
        if path.suffix != ".png":
            content = path.read_text(encoding="utf-8-sig")
            for label, pattern in PATTERNS.items():
                # Las expresiones de detección son parte del propio código.
                if path.resolve() != Path(__file__).resolve() and re.search(pattern, content):
                    raise SystemExit(f"Revisar {label} en {relative}.")
    for path in files:
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    print(f"Copia revisable: {len(files)} archivos, {sum(path.stat().st_size for path in files):,} bytes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    main(parser.parse_args().destination)
