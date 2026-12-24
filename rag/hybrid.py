"""混合检索：向量召回 + BM25 召回 → RRF 融合成一个排序"""

import config
from rag.bm25 import bm25_search
from rag.store import search as vector_search

RRF_K = 60

def _key(hit: dict) -> str:
    """给每条结果一个唯一标识：文件名 + 段号。两个检索器必须用同一把钥匙"""
    meta = hit.get("meta") or {}
    return f"{meta.get('filename', '未知')}#{meta.get('chunk', -1)}"


def rrf_fuse(rankings: list[list[dict]], top_n: int = 5, k: int =RRF_K) -> list[dict]:
    """把多个排序列表按名次融合。完全不看原始分数，只看排第几"""
    scores: dict[str, float] = {}
    by_key: dict[str, dict] = {}

    for ranking in rankings:
        for rank, hit in enumerate(ranking,start=1):        # rank 是名次，从 1 开始
            key = _key(hit)
            scores[key] = scores.get(key, 0.0) + 1 / (k + rank)
            by_key.setdefault(key, hit)

    order = sorted(scores, key=lambda x: scores[x], reverse=True)[:top_n]
    return [{**by_key[key], "score": scores[key]} for key in order]

async def hybrid_search(
    query: str,
    top_k: int | None = None,
    pool: int = 20
) ->list[dict]:
    """两路各召回 pool 条 → 融合 → 返回 top_k 条"""
    top_k = config.RAG_TOP_K if top_k is None else top_k
    vec = await vector_search(query, top_k=pool, min_score=0.0)
    kw =  bm25_search(query, top_k=pool)
    return rrf_fuse([vec, kw], top_n=top_k)

if __name__ == "__main__":
    import asyncio
    from rag.store import search as vc

    async def main() -> None:
        questions =  ["KITO 的企业使命", "公司靠什么立足", "三好是哪三好"]
        for q in questions:
            print(f"\n===== {q} =====")
            print("-- 纯向量 --")
            for h in await vc(q, top_k=5, min_score=0.0):
                print(f"{h['score']:7.4f} #{h['meta'].get('chunk')} {h['text'][:26]}")
            print("-- 纯 BM25 --")
            for h in bm25_search(q, top_k=5):
                print(f"{h['score']:7.2f}  #{h['meta'].get('chunk')}  {h['text'][:26]}")
            print("-- 融合后 --")
            for i, h in enumerate(await hybrid_search(q, 5), start=1):
                print(f"{i}, {h['score']:7.2f}  #{h['meta'].get('chunk')}  {h['text'][:26]}")


    asyncio.run(main())