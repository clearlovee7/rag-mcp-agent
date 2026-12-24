"""重排序：把「问题 + 候选段落」成对送进模型，逐条打相关性分"""
import httpx

import config

RERANK_URL = "https://api.siliconflow.cn/v1/rerank"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"

async def rerank(query: str, docs: list[str], top_n: int | None = None) -> list[dict]:
    """输入问题 + 一堆候选文本，返回 [{"index": 原下标, "score": 相关性}]，按分数降序"""
    if not docs:
        return []


    body={
        "model": RERANK_MODEL,
        "query": query,
        "documents": docs,
        "return_documents": False,           # 只要分数不要原文，省带宽
    }

    if top_n is not None:
        body["top_n"] = top_n


    headers = {"Authorization": f"Bearer {config.API_KEY}"}

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(RERANK_URL, json=body, headers=headers)

        response.raise_for_status()                         # 非 200 直接抛，错误信息里有响应体
        data=response.json()

        hits = [{"index": r["index"], "score": r["relevance_score"]} for r in data["results"]]
        hits.sort(key=lambda h: h["score"], reverse=True)

        return hits

if __name__ == "__main__":

    import asyncio

    async def main():
        q = "KITO 的企业使命"
        docs = [
            "使命、愿景、价值观等文化框架，它的诞生既总结了金意陶 20 年的发展历程。",  # 相关
            "用心装饰世界，绿色构筑未来。",  # 高度相关
            "9 月，尽管身体抱恙，何总在办公室打着点滴，与高管团队讨论工厂改造方案。",  # 不相关
            "云远蕴藏无限的激情，理想生活需要智慧放光芒。",  # 歌词，不相关
        ]

        for h in await rerank(q, docs):
            print(f"{h['score']:.4f}  [{h['index']}]  {docs[h['index']][:30]}")


    asyncio.run(main())