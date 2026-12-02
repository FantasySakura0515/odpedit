"""``odpedit``: open the browser editor for a deck, or read and change it from a shell.

* ``odpedit edit deck.odp`` — serve the editor on this machine and open it.
* ``odpedit outline deck.odp`` — list every element with its id, box and text.
* ``odpedit apply deck.odp ops.json`` — apply a batch of operations (``-`` reads stdin).
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import socket
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .document import Document, EditError
from .outline import outline_text


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def _is_loopback_host(host: str) -> bool:
    candidate = host.strip().strip("[]")
    if candidate.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(candidate).is_loopback
    except ValueError:
        return False


def _free_port(host: str, preferred: int) -> Optional[int]:
    """``preferred`` when it is free, otherwise any free port the OS hands out."""
    for candidate in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, candidate))
            except OSError:
                continue
            return sock.getsockname()[1]
    return None


def _deck(path: Path) -> Optional[str]:
    if path.suffix.lower() != ".odp" or not path.is_file():
        return f"找不到簡報檔 {path}(需要 .odp)"
    return None


def _edit(args: argparse.Namespace) -> int:
    if not _is_loopback_host(args.host):
        return _fail("編輯器只能綁定本機位址")
    if problem := _deck(args.file):
        return _fail(problem)
    try:
        import uvicorn

        from .localguard import add_local_guard, local_hosts
        from .server import create_editor_app, frontend_dist
    except ImportError as exc:
        return _fail(f'缺少網頁編輯器的相依,請先安裝:pip install "odpedit[web]"({exc})')
    if frontend_dist() is None:
        return _fail("找不到建置好的前端。請執行 npm --prefix web ci && npm --prefix web run build。")
    try:
        app = create_editor_app(args.file)
    except (EditError, OSError, ValueError) as exc:
        return _fail(f"無法開啟:{exc}")

    port = _free_port(args.host, args.port)
    if port is None:
        return _fail("找不到可用的連接埠")
    add_local_guard(app, local_hosts(port))
    url = f"http://{args.host}:{port}/"
    print(f"odpedit 編輯器 {url}")
    print(f"編輯 {args.file.resolve()};每一步自動存檔。Ctrl+C 結束。")
    if args.open:
        import threading
        import webbrowser

        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(app, host=args.host, port=port, log_level="warning")
    return 0


def _outline(args: argparse.Namespace) -> int:
    if problem := _deck(args.file):
        return _fail(problem)
    try:
        print(outline_text(args.file))
    except Exception as exc:
        return _fail(f"{type(exc).__name__}: {exc}")
    return 0


def _apply(args: argparse.Namespace) -> int:
    if problem := _deck(args.file):
        return _fail(problem)
    try:
        raw = sys.stdin.read() if args.ops == "-" else Path(args.ops).read_text(encoding="utf-8")
        ops = json.loads(raw)
    except (OSError, ValueError) as exc:
        return _fail(f"讀不到操作清單:{exc}")
    if isinstance(ops, dict):
        ops = ops.get("ops", [ops])
    if not isinstance(ops, list) or not ops:
        return _fail("操作清單必須是非空的 JSON 陣列")
    try:
        state = Document(args.file).apply(ops)
    except EditError as exc:
        return _fail(str(exc))
    created = state.get("created") or []
    print(f"ok: 套用了 {len(ops)} 個操作" + (f";新增:{', '.join(created)}" if created else ""))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="odpedit", description="在瀏覽器或命令列裡編輯 .odp 簡報。")
    parser.add_argument("--version", action="version", version=f"odpedit {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    edit = commands.add_parser("edit", help="在瀏覽器裡編輯:拖動、改字、增刪頁面,每一步自動存檔")
    edit.add_argument("file", type=Path)
    edit.add_argument("--host", default="127.0.0.1", help="綁定位址(只接受本機)")
    edit.add_argument("--port", type=int, default=8790, help="連接埠;被佔用時自動換一個")
    edit.add_argument("--no-open", dest="open", action="store_false", help="不要自動打開瀏覽器")
    edit.set_defaults(run=_edit)

    outline = commands.add_parser("outline", help="列出每個元素的代號、位置與文字")
    outline.add_argument("file", type=Path)
    outline.set_defaults(run=_outline)

    apply = commands.add_parser("apply", help="套用一批操作(JSON 陣列;- 表示從標準輸入讀)")
    apply.add_argument("file", type=Path)
    apply.add_argument("ops")
    apply.set_defaults(run=_apply)

    args = parser.parse_args(argv)
    return args.run(args)
