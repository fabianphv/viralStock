"""Copy the project and a consistent SQLite snapshot into a private directory."""
import argparse
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = ("commerce", "docs", "experience", "marketdata", "scripts", "static", "templates", "viralstock")
IGNORED = {"__pycache__", ".git", ".env", ".venv"}
SOURCE_TYPES = {".css", ".html", ".js", ".json", ".md", ".png", ".ps1", ".py", ".svg", ".txt"}


def main(directory):
    directory = directory.resolve(strict=True)
    if ROOT == directory or ROOT in directory.parents:
        raise ValueError("Choose a private directory outside the working copy.")
    name = f"viralstock-completo-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    with TemporaryDirectory(dir=directory) as temporary:
        staging = Path(temporary)
        snapshot = staging / "db.sqlite3"
        original = (ROOT / "db.sqlite3").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(original, uri=True)) as source, closing(sqlite3.connect(snapshot)) as target:
            source.backup(target, pages=512)
            if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("SQLite integrity check failed.")
        with ZipFile(staging / name, "w", ZIP_DEFLATED) as archive:
            archive.write(snapshot, snapshot.name)
            for entry in ROOT.iterdir():
                if entry.is_file() and (entry.suffix in {".md", ".txt"}
                                        or entry.name in {".env.example", ".gitignore", "manage.py"}):
                    archive.write(entry, entry.name)
            for folder in SOURCE_DIRS:
                for entry in (ROOT / folder).rglob("*"):
                    relative = entry.relative_to(ROOT)
                    if (entry.is_file() and not entry.is_symlink() and entry.suffix in SOURCE_TYPES
                            and not IGNORED.intersection(relative.parts)):
                        archive.write(entry, relative)
        with ZipFile(staging / name) as archive:
            if archive.testzip():
                raise ValueError("ZIP integrity check failed.")
        (staging / name).replace(directory / name)
    print(directory / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("private_directory", type=Path)
    main(parser.parse_args().private_directory)
