"""MCP server: let an assistant read, edit and co-edit an ``.odp`` with its user.

Four tools. ``outline_odp`` and ``edit_odp`` read and change the file directly;
``open_editor`` puts the deck in the user's browser, and ``wait_for_feedback``
waits there for the comments they hand over. Every tool returns a string that
starts with ``ok:`` / ``error:`` (or ``feedback:`` / ``waiting:`` / ``done:``)
and none of them raises.
"""

from __future__ import annotations

from pathlib import Path

try:  # mcp >= 2.0 renamed FastMCP to MCPServer and moved it.
    from mcp.server.mcpserver import MCPServer as _Server
except ModuleNotFoundError:  # pragma: no cover - depends on the installed mcp
    from mcp.server.fastmcp import FastMCP as _Server

from .document import Document, EditError
from .feedback import wait_for_feedback as _wait
from .launch import ensure_editor
from .outline import outline_text

mcp = _Server(
    "odpedit",
    instructions=(
        "odpedit 讀寫既有的 .odp 簡報。先 outline_odp 看元素代號,再用 edit_odp 修改。"
        "使用者在旁邊時:open_editor 在他的瀏覽器打開簡報,接著反覆呼叫 wait_for_feedback,"
        "照留言用 edit_odp 修改,回 done 才結束。不要叫使用者打開 LibreOffice。"
    ),
)


def _concise(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


@mcp.tool()
def outline_odp(path: str) -> str:
    """List every element of an existing ``.odp``: its id, kind, box and text.

    Use this before ``edit_odp``: the ids it prints (``"page/index"``, e.g.
    ``"7/2"``) are what ``edit_odp`` operations refer to. Coordinates are in cm
    from the slide's top-left corner. Works on any .odp.
    Returns ``"error: ..."`` on failure; never raises.
    """
    try:
        target = Path(path)
        if not target.is_file():
            return f"error: file not found: {path}"
        return outline_text(target)
    except Exception as exc:
        return f"error: {type(exc).__name__}: {_concise(str(exc))}"


@mcp.tool()
def edit_odp(path: str, ops: list) -> str:
    """Edit an existing ``.odp`` in place — the same operations the web editor uses.

    Prefer this over re-forging a whole deck when the user has already edited the
    file by hand (``odpedit edit``): it changes only what you name, so their edits
    survive. If the user has the editor open, they see your change within a second.

    ``ops`` is a list applied atomically (all or nothing); element ids come from
    ``outline_odp`` and refer to elements *before* this batch, whatever earlier ops
    in it delete or add. Ids of elements created in the batch are returned after it
    — style new elements in a second call:

    * ``{"op": "text", "id": "7/2", "paragraphs": ["第一段", "第二段\n段內換行"]}``
      — replace text, keeping each paragraph's style. A paragraph may instead be
      ``{"runs": [{"text": "...", "weight": 700, "italic": true, "underline": true,
      "color": "#C62828", "size": 20, "family": "Noto Serif TC"}], "align": "center"}``.
    * ``{"op": "geom", "id": "7/2", "x": 2, "y": 3, "w": 10, "h": 2}`` (cm; any
      subset). Lines take ``x1/y1/x2/y2``.
    * ``{"op": "add_text", "page": 0, "x": 2, "y": 2, "w": 10, "h": 1.5, "text": "..."}``,
      ``{"op": "add_rect", "page": 0, "x": .., "y": .., "w": .., "h": .., "fill": "#0B6BA8",
      "stroke": "#C9D0D7"}`` (``fill``/``stroke`` optional ``#RRGGBB``; no fill → light grey)
    * ``{"op": "delete", "id": "7/2"}``, ``{"op": "duplicate", "id": "7/2", "dx": 0.5, "dy": 0.5}``,
      ``{"op": "order", "id": "7/2", "to": "front" | "back" | "forward" | "backward"}``
    * ``{"op": "page_add", "after": 3}``, ``{"op": "page_duplicate", "page": 3}``,
      ``{"op": "page_delete", "page": 3}``, ``{"op": "page_move", "page": 3, "to": 0}``
    * ``{"op": "comment_delete", "comment": "c7/0"}`` — remove a comment once it is
      handled (comments are listed by ``outline_odp``); ``{"op": "comment_add",
      "id": "7/2", "text": "..."}`` to leave one for the user.

    When the user asks you to apply their comments (照留言改): read them with
    ``outline_odp``, make each change, and delete each comment you resolved in the
    same ``edit_odp`` call — the open editor then shows the page without it.

    Page numbers (``page_*`` ops) and comment ids are not pinned: they shift as
    earlier ops in the batch add or remove pages and comments, so delete those
    from the highest index down. Returns ``"ok: ..."`` with the ids of anything created, then
    the new outline of the pages touched; ``"error: ..."`` if any op was refused.
    """
    try:
        target = Path(path)
        if not target.is_file():
            return f"error: file not found: {path}"
        if not isinstance(ops, list) or not ops:
            return "error: ops must be a non-empty list"
        try:
            state = Document(target).apply(ops)
        except EditError as exc:
            return f"error: {exc}"
        created = state["created"]
        result = f"ok: applied {len(ops)} operation(s) to {target.resolve()}"
        if created:
            result += f"; created: {', '.join(created)}"
        return result + "\n\n" + outline_text(target)
    except Exception as exc:
        return f"error: {type(exc).__name__}: {_concise(str(exc))}"


@mcp.tool()
def open_editor(path: str) -> str:
    """Open an existing ``.odp`` in the web editor in the user's browser.

    Use it when the user asks to look at or change a deck. Reuses the editor
    already serving the file. Then call ``wait_for_feedback(path)``.
    """
    try:
        target = Path(path)
        if not target.is_file() or target.suffix.lower() != ".odp":
            return f"error: not an .odp file: {path}"
        url = ensure_editor(target)
        return (
            f"ok: 已在瀏覽器打開 {url}。使用者可以在網頁上留言、按「交給 AI 修改」;"
            f'接著呼叫 wait_for_feedback("{target.resolve()}")。'
        )
    except Exception as exc:
        return f"error: {type(exc).__name__}: {_concise(str(exc))}"


@mcp.tool()
async def wait_for_feedback(path: str, timeout_seconds: int = 50) -> str:
    """Wait for the person to hand you comments from the web editor, then return them.

    Use after opening the editor for them (``open_editor``, which opens their
    browser). They pin comments on the slides and press「交給 AI 修改」;
    this returns those comments (``feedback: ...``) with the element each one is
    about. Apply them with ``edit_odp`` — deleting each handled comment in the same
    call — then call this again to wait for the next batch.

    Returns ``waiting: ...`` when nothing arrived within ``timeout_seconds`` (keep
    calling; the person may still be writing), or ``done: ...`` when they pressed
    「完成」, which ends the loop. Never raises.
    """
    try:
        target = Path(path)
        if not target.is_file():
            return f"error: file not found: {path}"
        return await _wait(target, float(max(1, min(timeout_seconds, 3600))))
    except Exception as exc:
        return f"error: {type(exc).__name__}: {_concise(str(exc))}"


def main() -> None:  # pragma: no cover
    """Console-script entry point (``odpedit-mcp``): run the stdio MCP server."""
    mcp.run()


if __name__ == "__main__":  # pragma: no cover
    main()
