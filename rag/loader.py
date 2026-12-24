"""文档解析：把各种格式的字节流转成纯文本"""
import io
from pathlib import Path

TEXT_EXT = {".txt",".md",".markdown",".text"}

def extract(filename: str, data: bytes) -> str:
    """按扩展名分派，返回纯文本。提取不到内容时抛 ValueError"""
    ext = Path(filename).suffix.lower()    #suffix 取最后一段 也就是.pdf

    if ext in TEXT_EXT:
        text = _from_text(data)
    elif ext == ".pdf":
        text = _from_pdf(data)
    elif ext == ".docx":
        text = _from_docx(data)
    else:
        raise ValueError(f"不支持的格式：{ext or '无扩展名'}，目前支持 .txt / .md / .pdf / .docx")

    text = text.strip()
    if not text:
        raise ValueError("没有提取到文本，可能是扫描件或空文件")

    return text


def _from_text(data: bytes) -> str:
    """文本文件：按常见编码依次尝试"""
    for enc in ("utf-8", "utf-8-sig", "gbk"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue

    return data.decode("utf-8",errors="ignore")


def _strip_running_lines(pages: list[list[str]]) -> list[list[str]]:
    """删掉在超过一半页面重复出现的首行/末行，也就是页眉页脚"""
    from collections import Counter

    n = len(pages)
    if n < 4:
        return pages

    heads = Counter(p[0] for p in pages if p)
    tails = Counter(p[-1] for p in pages if p)
    limit = n * 0.5
    bad_heads = {t for t, c in heads.items() if c > limit}
    bad_tails = {t for t, c in tails.items() if c > limit}

    cleaned: list[list[str]] = []
    for p in pages:
        keep = list(p)
        if keep and keep[0] in bad_heads:
            keep = keep[1:]
        if keep and keep[-1] in bad_tails:
            keep = keep[:-1]

        cleaned.append(keep)
    return cleaned


def _from_pdf(data:bytes) ->str:
    """PDF：逐页提取 → 删页眉页脚 → 保留页码标记"""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages: list[list[str]] = []
    for page in reader.pages:
        text = (page.extract_text() or "" ).strip()
        lines = [ln.strip() for ln in text.splitlines()]     # 按换行拆开，逐行去首尾空白
        lines = [ln for ln in lines if ln]                   # 丢掉空行，否则"首行"可能是空串，统计会失效
        pages.append(lines)

    pages = _strip_running_lines(pages)                       # 关键一步：跨页重复的首行/末行在这里被删掉

    out: list[str] = []
    for i ,lines in enumerate(pages,start=1):
        if lines:
            out.append(f"[第 {i} 页]\n" + "\n".join(lines))

    return "\n\n".join(out)




# def _from_pdf(data: bytes) -> str:
#     """PDF：逐页提取，保留页码标记"""
#     from pypdf import PdfReader
#
#     reader = PdfReader(io.BytesIO(data))
#     pages = []
#     # enumerate 每次返回 (序号, 元素)：i 是页码从 1 起，page 是这一页的对象
#     for i, page in enumerate(reader.pages, start=1):
#         t = (page.extract_text() or "").strip()
#         if t :
#             pages.append(f"[第 {i} 页]\n{t}")
#     return "\n\n".join(pages)    # ["a","b"] -> "a\n\nb"，页与页之间空一行

def _from_docx(data: bytes) -> str:
    """Word：正文段落 + 表格"""
    import docx
    doc = docx.Document(io.BytesIO(data))
    # 列表推导式：遍历所有段落 → 取 .text → 去首尾空白 → 只保留非空的
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

    # 表格内容不在 paragraphs 里，必须单独遍历，否则表格全部丢失且不报错
    for idx, table in enumerate(doc.tables, start=1):
        rows = []                    # 攒这一张表的每一行
        for row in table.rows:
            # 每个单元格：去首尾空白 + 把单元格内换行换成空格，保证一行表格拼在一行
            cells = [c.text.strip().replace("\n"," ") for c in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))            # 用 " | " 连接单元格，模拟表格
        if rows:
            parts.append(f"[表格 {idx}]\n" + "\n".join(rows))     # 先写标题，再拼所有行

    return "\n\n".join(parts)


if __name__ == "__main__":

    # 只有"直接运行本文件"时才执行；被 ingest.py import 时整段跳过
    import sys

    path = sys.argv[1]                       # python -m rag.loader a.pdf → argv[1] 就是 a.pdf
    with open(path, "rb") as f:              # with 保证用完自动关文件；rb = 只读 + 二进制
        raw = f.read()


    out = extract(Path(path).name, raw)      # .name 只取文件名；extract 只关心扩展名
    print(f"提取 {len(out)} 字，前 300 字：\n")
    print(out[:300])
