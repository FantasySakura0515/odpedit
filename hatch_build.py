"""Build the editor page into the wheel — reproducibly, or not at all.

The frontend is built here with ``npm ci`` against the committed
``package-lock.json`` and staged into the package as ``odpedit/webui``. If the
page is not in the wheel the build fails, instead of shipping an editor that
404s.

* ``ODPEDIT_SKIP_WEB_BUILD=1`` packages an existing ``web/dist`` (it skips the
  build, never the check that the page is there).
* ``ODPEDIT_API_ONLY=1`` deliberately builds a wheel without the page.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

# Where the built assets live inside the installed package. ``importlib.resources``
# finds this at run time; see ``server.frontend_dist``.
PACKAGE_WEBUI = Path("src") / "odpedit" / "webui"
WEB_SOURCE = Path("web")


class WebUIBuildHook(BuildHookInterface):
    PLUGIN_NAME = "odpedit-webui"

    def initialize(self, version: str, build_data: dict) -> None:
        root = Path(self.root)
        target = root / PACKAGE_WEBUI
        web = root / WEB_SOURCE

        if version == "editable":
            # `pip install -e .` is a development install: the source tree's own
            # `web/dist` is already found by frontend_dist()'s second lookup, and
            # requiring Node for every editable install would make the Python
            # test job depend on a toolchain it has no other use for.
            return

        if os.environ.get("ODPEDIT_API_ONLY") == "1":
            self.app.display_waiting(
                "ODPEDIT_API_ONLY=1 — building a deliberately API-only wheel "
                "(no editor page; `GET /` will 404)."
            )
            return

        if os.environ.get("ODPEDIT_SKIP_WEB_BUILD") != "1":
            self._build_frontend(web)

        dist = web / "dist"
        if not (dist / "index.html").is_file():
            raise RuntimeError(
                f"web frontend not built: {dist / 'index.html'} is missing.\n"
                "Run `npm ci && npm run build` in web/, or set "
                "ODPEDIT_API_ONLY=1 to intentionally build an API-only wheel."
            )

        # Staged inside the package directory, so hatchling's normal selector
        # picks it up as package data. ``artifacts`` in pyproject keeps it
        # included even though it is a build product (and gitignored).
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(dist, target)

    def finalize(self, version: str, build_data: dict, artifact_path: str) -> None:
        """Remove the staged copy so a source tree is not left dirty."""
        shutil.rmtree(Path(self.root) / PACKAGE_WEBUI, ignore_errors=True)

    def _build_frontend(self, web: Path) -> None:
        if not (web / "package.json").is_file():
            raise RuntimeError(f"no frontend source at {web}")
        lockfile = web / "package-lock.json"
        if not lockfile.is_file():
            raise RuntimeError(
                f"{lockfile} is missing — a reproducible build needs the "
                "lockfile. Commit it, or set ODPEDIT_SKIP_WEB_BUILD=1 to "
                "package an already-built web/dist."
            )
        npm = shutil.which("npm") or shutil.which("npm.cmd")
        if npm is None:
            raise RuntimeError(
                "npm not found on PATH, so the editor page cannot be built. "
                "Install Node.js, or set ODPEDIT_SKIP_WEB_BUILD=1 to package an "
                "existing web/dist, or ODPEDIT_API_ONLY=1 for an API-only wheel."
            )
        for argv in (["ci"], ["run", "build"]):
            self.app.display_waiting(f"web: npm {' '.join(argv)}")
            # Pin the encoding: ``text=True`` alone decodes with the system
            # locale, and npm/vite emit UTF-8 box-drawing characters — on a
            # cp950 console that raises mid-capture and loses the real error.
            proc = subprocess.run(
                [npm, *argv],
                cwd=web,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0:
                sys.stderr.write(proc.stdout or "")
                sys.stderr.write(proc.stderr or "")
                raise RuntimeError(
                    f"`npm {' '.join(argv)}` failed with exit code "
                    f"{proc.returncode}; the wheel would ship without its UI."
                )
