# odpedit

直接修改既有的 `.odp` 簡報:移動一個框、改一段字、加一頁。只動你指定的地方,檔案裡其他東西(樣式、字型、圖片、備忘稿、看不懂的元素)原樣保留。

一個套件,三種用法:

- **Python 函式庫**:把簡報讀成一份場景資料,送操作進去改,存回原檔。
- **瀏覽器編輯器**:`odpedit edit deck.odp`,在網頁上拖動、改字、增刪頁面,每一步自動存檔。不需要打開 LibreOffice。
- **給 AI 助理的 MCP 工具**:助理把簡報開在你的瀏覽器,你在投影片上釘留言、按「交給 AI 修改」,助理收到後照著改。

## 安裝

```bash
pip install odpedit              # 只要函式庫
pip install "odpedit[web]"       # 加上瀏覽器編輯器
pip install "odpedit[mcp]"       # 加上 MCP 工具(含編輯器)
```

## 瀏覽器編輯器

```bash
odpedit edit deck.odp
```

會在本機開一個網頁並自動打開。編輯器只接受本機連線,而且只回應它自己開的那個分頁。

## 在 Python 裡用

```python
from odpedit import Document, scene_of

scene = scene_of("deck.odp")          # 整份簡報的場景:頁面、元素、位置(公分)、文字與樣式
for element in scene["pages"][0]["elements"]:
    print(element["id"], element["kind"])

doc = Document("deck.odp")
doc.apply([
    {"op": "text", "id": "0/2", "paragraphs": ["新的標題"]},
    {"op": "geom", "id": "0/3", "x": 2, "y": 5},
])
doc.undo()
```

元素代號是 `"頁/序號"`(從 0 算),例如 `"7/2"`。一次 `apply` 裡的操作要嘛全部成功、要嘛全部不做;被拒絕時丟 `EditError`,檔案不變。

常用操作:

| 操作 | 範例 |
|---|---|
| 改字 | `{"op": "text", "id": "7/2", "paragraphs": ["第一段", "第二段"]}` |
| 移動、縮放 | `{"op": "geom", "id": "7/2", "x": 2, "y": 3, "w": 10, "h": 2}` |
| 加文字框 | `{"op": "add_text", "page": 0, "x": 2, "y": 2, "w": 10, "h": 1.5, "text": "..."}` |
| 加矩形 | `{"op": "add_rect", "page": 0, "x": 1, "y": 1, "w": 5, "h": 3, "fill": "#0B6BA8"}` |
| 刪除、複製 | `{"op": "delete", "id": "7/2"}`、`{"op": "duplicate", "id": "7/2", "dx": 0.5, "dy": 0.5}` |
| 調整前後 | `{"op": "order", "id": "7/2", "to": "front"}` |
| 頁面 | `page_add`、`page_duplicate`、`page_delete`、`page_move` |
| 留言 | `comment_add`、`comment_delete` |

文字的段落也可以寫成帶樣式的 `{"runs": [{"text": "...", "weight": 700, "color": "#C62828", "size": 20}], "align": "center"}`。

## 命令列

```bash
odpedit outline deck.odp          # 列出每個元素的代號、位置與文字
odpedit apply deck.odp ops.json   # 套用一批操作(用 - 從標準輸入讀)
```

## 給 AI 助理用

`odpedit-mcp` 是一個 stdio MCP 伺服器。以 Claude Code 為例:

```bash
claude mcp add odpedit -- odpedit-mcp
```

| 工具 | 作用 |
|---|---|
| `outline_odp` | 列出簡報的每個元素和待處理的留言 |
| `edit_odp` | 套用操作 |
| `open_editor` | 在使用者的瀏覽器打開這份簡報 |
| `wait_for_feedback` | 等使用者在網頁上送出留言,或按「完成」 |

留言和「完成」的狀態都寫在檔案本身,所以助理和編輯器之間不需要另外連線。

## 把編輯器裝進自己的服務

```python
from fastapi import FastAPI
from odpedit.routes import add_editor_routes

app = FastAPI()
add_editor_routes(app, "/api/docs/{doc_id}", resolve)   # resolve(doc_id) 回傳 Document
```

## 目前的限制

- 只支援 `.odp`。
- 編輯器畫得出文字框、矩形、圓形、線、圖片和群組。旋轉過的物件、表格、圖表、自訂圖形會保留在檔案裡,但畫面上只顯示成一個不能編輯的佔位框。
- 檔案內嵌字型子集時,打出原本沒有的字需要這台機器有原字型檔才能補進去(`pip install "odpedit[fonts]"`);沒有的話那個字會用替代字型顯示。
- 介面和訊息是繁體中文。

## 開發

```bash
pip install -e ".[test]"
npm --prefix web ci && npm --prefix web run build
pytest
npm --prefix web test
```

## 來源

從 [ODForge](https://github.com/FantasySakura0515/ODForge) 拆出來的元件。MIT 授權。
