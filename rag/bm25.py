"""BM25 关键词检索：中文按字级 bigram 切词，零依赖"""

import math
from collections import Counter          # Counter 统计词频，比手写字典 +1 简洁

import config
from rag.store import fetch_all

K1 = 1.5    # 词频饱和系数：一个词出现 1 次和 10 次，得分不该差 10 倍，K1 控制这个衰减
B = 0.75     # 长度归一化强度：长文档天然词多、更容易命中，B 用来压这个不公平

def _bigram(run: str) ->list[str]:
    """把一段连续字符切成相邻两字的组合：'企业使命' → ['企业','业使','使命']"""
    low = run.lower()            # 统一小写，避免 Python 和 python 被当成两个词
    if len(low) == 1:
        return [low]
    return [low[i:i+2] for i in range(len(low) - 1)]

def _tokens(text: str) -> list[str]:
    """整段文本 → bigram 列表。标点和空白当分隔符，不作为词"""
    out: list[str] = []
    run: list[str] = []          # 攒一段连续的字母/数字/汉字

    for ch in text:
        if ch.isalnum():         # 汉字、字母、数字都算"字"，是同一个词的组成部分
            run.append(ch)
        else:                    # 遇到标点、空格、换行
            if run:
                out.extend(_bigram("".join(run)))       # 切完存进结果
                run = []
    if run:
        out.extend(_bigram("".join(run)))
    return out


def _build(docs: list[dict]) -> dict:
    """建索引：每篇的词频、长度、以及每个词的文档频率（df）"""
    tfs = [Counter(_tokens(d['text'])) for d in docs]   # 每篇一个 Counter：词 → 出现次数
    lens = [sum(tf.values()) for tf in tfs]             # 每篇的总词数（不是字数，是 bigram 个数）
    df: Counter = Counter()
    for tf in tfs:
        df.update(tf.keys())
    n = len(docs)
    avgdl = sum(lens) / n if n else 0.0
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}   # 越稀有 IDF 越大
    return {"tfs": tfs, "lens": lens,"avgdl": avgdl,"idf": idf}

def bm25_search(query: str, top_k: int | None = None) -> list[dict]:
    top_k = config.RAG_TOP_K if top_k is None else top_k
    data = fetch_all()
    docs = [{"text": t ,"meta": m or {}}
             for t, m in zip(data["documents"] or [], data["metadatas"] or [])]

    if not docs:
        return []

    idx = _build(docs)
    if idx["avgdl"] == 0:
        return []

    q_terms = _tokens(query)
    scores: list[float] = []
    for i, tf in enumerate(idx["tfs"]):
        s = 0.0
        for t in q_terms:
            f = tf.get(t,0)
            if not f :
                continue
            norm = 1 - B + B * idx["lens"][i] / idx["avgdl"]  # 长度归一化：长文档 denominator 变大，得分被压
            s += idx["idf"][t] * f * (K1 + 1) / (f + K1 * norm)  # BM25 主公式
        scores.append(s)

    order = sorted(range(len(docs)), key=lambda i: scores[i], reverse=True)[:top_k]    # 按分数降序取前 k
    return [{"text": docs[i]["text"], "score": scores[i], "meta": docs[i]["meta"]}
            for i in order if scores[i] > 0]

if __name__ == "__main__":
    import asyncio
    from rag.store import search as vector_search

    async def main() -> None:
        questions = ["KITO 的企业使命", "公司靠什么立足"]        # 一个 BM25 强项，一个向量强项
        for q in questions:
            print(f"\n===== {q} =====")
            print("--- BM25 ---")
            for h in bm25_search(q, 5):
                print(f"{h['score']:6.2f}  #{h['meta'].get('chunk')}  {h['text'][:36]}")
            print("--- 向量 ---")
            for h in await vector_search(q, top_k=5, min_score=0.0):
                print(f"{h['score']:6.4f}  #{h['meta'].get('chunk')}  {h['text'][:36]}")

    asyncio.run(main())