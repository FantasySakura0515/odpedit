"""Read an .odp as a scene, edit it in place, and serve a browser editor for it."""

from .document import Document, EditError
from .outline import outline_text
from .scene import build_scene, scene_of

__version__ = "0.1.0"

__all__ = ["Document", "EditError", "build_scene", "outline_text", "scene_of"]
