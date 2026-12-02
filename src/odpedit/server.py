"""``odpedit edit deck.odp``: one process, one file, the editor page.

The routes themselves live in :mod:`odpedit.routes`, so another FastAPI app can
mount the same editor API for its own documents.
"""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .document import Document
from .routes import add_editor_routes


def frontend_dist() -> Optional[Path]:
    """Where the built editor page lives, or ``None`` if this install has none.

    1. ``odpedit/webui`` inside the installed package — put there by the wheel's
       build hook (``hatch_build.py``).
    2. ``<repo>/web/dist`` — a checkout's own ``npm run build`` output.
    """
    try:
        packaged = resources.files("odpedit") / "webui"
        if isinstance(packaged, Path) and (packaged / "index.html").is_file():
            return packaged
    except (ModuleNotFoundError, FileNotFoundError, TypeError, OSError):
        pass
    source_tree = Path(__file__).resolve().parents[2] / "web" / "dist"
    return source_tree if (source_tree / "index.html").is_file() else None


def create_editor_app(path: Path) -> FastAPI:
    document = Document(Path(path))
    app = FastAPI(title="odpedit")
    app.state.document = document
    add_editor_routes(app, "/api/doc", lambda _doc_id: document)

    dist = frontend_dist()
    if dist is not None:
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app
