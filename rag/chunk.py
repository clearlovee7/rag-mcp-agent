"""文本切分：固定长度 + 重叠，返回带位置信息的片段"""

def split(text: str, size: int = 300, overlap: int = 100) -> list[dict]:
    """把长文本切成定长片段，相邻片段重叠 overlap 个字符"""
    if overlap >= size:
        raise ValueError("overlap 必须小于 size")

    chunks : list[dict] = []
    start = 0
    index = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append({
            "text": text[start:end],
            "index": index,
            "start": start,
            "end": end,
        })
        if end >= len(text):
            break
        start = end - overlap
        index += 1

    return chunks

if __name__ == "__main__":
    sample = "这是一段测试文本，用来验证切分逻辑是否正确。" * 30
    parts = split(sample, size=100, overlap=20)

    print(f"原文 {len(sample)} 字 → {len(parts)} 段")
    for p in parts:
        print(f"[{p['index']}] {p['start']}-{p['end']} | {p['text'][:15]}...")