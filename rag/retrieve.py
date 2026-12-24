"""两阶段检索：向量召回一批 → rerank 重新打分 → 取前 N"""

import config
from rag.store import search as vector_search
from services.rerank import rerank


async def retrieve(query: str, top_k: int | None = None, pool: int = 10) ->list[dict]:
    """返回 [{"text","score","meta"}]，score 是 rerank 分，越大越相关"""
    top_k = config.RAG_TOP_K if top_k is None else top_k

    coarse = await vector_search(query, top_k=pool,min_score=0.0)
    if not coarse:
        return []

    docs = [h["text"] for h in coarse]
    ranked = await rerank(query, docs,top_n=top_k)

    hits:list[dict] =[]
    for r in ranked:
        src= coarse[r["index"]]
        hits.append({"text":src["text"],"score":r["score"],"meta":src["meta"]})

    return hits

if __name__ == "__main__":

    import asyncio

    from rag.store import search as vs

    async def main():
        for q in ["KITO 的企业使命", "公司靠什么立足", "三好是哪三好"]:
            print(f"\n===== {q} =====")
            print("-- 纯向量 top5 --")
            for h in await vs(q, top_k=5, min_score=0.0):
                print(f"{h['score']:7.4f}  #{h['meta'].get('chunk')}  {h['text'][:24]}")
            print("-- 向量召回10 + rerank 取5 --")
            for i, h in enumerate(await retrieve(q, top_k=5), start=1):
                print(f"{i}. {h['score']:7.4f}  #{h['meta'].get('chunk')}  {h['text'][:24]}")

    asyncio.run(main())