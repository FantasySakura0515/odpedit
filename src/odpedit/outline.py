"""An ``.odp`` as plain text an agent (or a person in a terminal) can read."""

from __future__ import annotations

from pathlib import Path

from .scene import scene_of


def outline_text(path: Path) -> str:
    """Every element of ``path`` on one line each: id, kind, box, text."""
    scene = scene_of(path)
    size = f"{scene['width']:g} × {scene['height']:g} cm"
    lines = [f"{path.name}: {len(scene['pages'])} 頁,頁面 {size}"]
    for index, page in enumerate(scene["pages"]):
        lines.append(f"\n第 {index + 1} 頁(page={index})")
        for el in page["elements"]:
            if el["kind"] == "line":
                where = f"({el['x1']:.2f},{el['y1']:.2f})→({el['x2']:.2f},{el['y2']:.2f})"
            else:
                where = f"x={el['x']:.2f} y={el['y']:.2f} w={el['w']:.2f} h={el['h']:.2f}"
            detail = ""
            text = el.get("text")
            if text:
                paragraphs = ["".join(r["text"] for r in p["runs"]) for p in text["paragraphs"]]
                first = next((r for p in text["paragraphs"] for r in p["runs"]), {})
                size = f" {first.get('size'):g}pt" if first.get("size") else ""
                detail = f"{size} 「" + " / ".join(paragraphs)[:120] + "」"
            elif el.get("fill"):
                detail = f" 填色 {el['fill']}"
            lines.append(f"  [{el['id']}] {el['kind']} {where}{detail}")
        for comment in page.get("comments", []):
            about = f"關於 [{comment['target']}]" if comment["target"] else "整頁"
            text = comment["text"].replace("\n", " / ")
            lines.append(f"  留言 [{comment['id']}] {about}:{text}")
    pending = sum(len(p.get("comments", [])) for p in scene["pages"])
    if pending:
        lines.insert(1, f"待處理留言 {pending} 則(照留言改完後,用 comment_delete 刪掉該則留言)")
    return "\n".join(lines)
