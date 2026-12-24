"""导出全部片段清单，用于标注评测集"""
import re                                        # 正则，用来清掉私有区字符
from pathlib import Path                         # 写文件用

from rag.store import fetch_all                  # 从库里拿全部原文 + meta

PUA = re.compile(r"[\ue000-\uf8ff]")             # 私有区字符范围，PDF 项目符号常落在这里


def clean(text: str) -> str:
    """删掉私有区字符，它们对检索没有任何意义"""
    return PUA.sub("", text)                     # sub("", text) 就是"替换成空串"，等于删除


def main() -> None:
    data = fetch_all()
    docs = data["documents"] or []
    metas = data["metadatas"] or []
    lines: list[str] = []
    for text, meta in zip(docs, metas):
        m = meta or {}
        one_line = clean(text).replace("\n", " ")[:70]
        lines.append(f'#{m.get("chunk"):>3}  {one_line}')

    out = Path(__file__).parent / "chunks.txt"       # ★ 脚本自己所在的目录，永远正确
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"已写出 {len(lines)} 段 → {out}")          # 顺带把完整路径打出来，方便确认


if __name__ == "__main__":
    main()
