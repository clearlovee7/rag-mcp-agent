"""最小可用的向量存储与检索"""
import json
import math

import uuid
from pathlib import Path

import chromadb

import config
from services.embedding import get_embedding


STORE_PATH = Path(__file__).parent.parent / "data" / "chroma"

client = chromadb.PersistentClient(path = str(STORE_PATH))

col = client.get_or_create_collection(
    name = "docs",
    configuration={"hnsw": {"space": "cosine"}}
)

def reset() -> None:
    """清空整个库（replace 模式用）"""
    global col
    try:
        client.delete_collection("docs")
    except Exception as e:
        pass                                    # 集合不存在时会抛，忽略
    col = client.get_or_create_collection(      # 必须重建，旧对象已失效
        name="docs",
        configuration={"hnsw": {"space": "cosine"}}
    )

def add_items(items: list[dict]) -> None:
    """增量写入。items 每项 {"text": str, "vector": [...], "meta": {...}}"""
    if not items:
        return
    col.add(
    ids=[str(uuid.uuid4()) for _ in items],
    documents=[it["text"] for it in items],
    embeddings=[it["vector"] for it in items],
    metadatas=[it.get("meta") or {"filename": "未知"} for it in items]
    )

def delete_by_filename(filename: str) -> None:
    """删掉某个文件的全部片段。Chroma 按 metadata 过滤，where 里写 meta 的字段名"""
    col.delete(where={"filename": filename})

def count() -> int:
    return col.count()

def stats() -> dict:
    """给 /api/store 用：总数 + 每个文件多少条"""
    res = col.get(include=["metadatas"])
    files: dict[str, int] = {}
    for m in res["metadatas"]:
        name = str((m or {}).get("filename","未知"))
        files[name] = files.get(name, 0) + 1
    return {"total": len(res["ids"]), "files": files}

def fetch_all() ->dict:
    """取出库里全部内容（BM25 建索引用）。不传 ids 就是全量，include 决定返回哪些字段"""
    return col.get(include=["documents", "metadatas"])

async def search(
    query: str,
    top_k: int | None = None,
    min_score: float | None = None,
) -> list[dict]:
    """检索：返回 [{"text":..., "score":..., "meta": {...}}]，score 越大越相关"""
    top_k = config.RAG_TOP_K if top_k is None else top_k
    min_score = config.RAG_MIN_SCORE if min_score is None else min_score
    total = col.count()
    if total == 0:
        return []

    qv = await get_embedding(query)
    res = col.query(
        query_embeddings=[qv],
        n_results=min(top_k, total),  # 不能超过总条数
        include=["documents", "distances","metadatas"],
    )

    docs = res["documents"][0]
    dists = res["distances"][0]
    metas = res["metadatas"][0]

    hits = [
        {"text": d, "score": 1-dist, "meta": m or {}}
        for d, dist, m in zip(docs, dists,  metas)
    ]
    return [h for h in hits if h["score"] >= min_score]


if __name__ == "__main__":
    import asyncio
    from services.embedding import get_embeddings

    async def main() -> None:
        texts = [
            "Python 的列表推导式怎么写",
            "今天天气不错，适合出门散步",
            "FastAPI 怎么做流式响应",
        ]
        vecs = await get_embeddings(texts)
        reset()
        add_items([
            {"text": t, "vector": v, "meta": {"filename": "test.txt"}}
            for t, v in zip(texts, vecs)
        ])
        print("count:", count())
        print("stats:", stats())
        for h in await search("流式输出怎么实现"):
            print(f"{h['score']:.4f}  {h['text']}")

    asyncio.run(main())


# def save(items: list[dict]) -> None:
#     """整个库写进 JSON"""
#     STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
#     STORE_PATH.write_text(
#         json.dumps(items, ensure_ascii=False),
#         encoding="utf-8"
#     )
#
# def load() -> list[dict]:
#     """读整个库，文件不存在返回空列表"""
#     if not STORE_PATH.exists():
#         return []
#     return json.loads(STORE_PATH.read_text(encoding="utf-8"))
#
# def cos(a:list[float], b:list[float]) -> float:
#     """余弦相似度"""
#     dot = sum(x*y for x, y in zip(a, b))
#     na = math.sqrt(sum(x**2 for x in a))
#     nb = math.sqrt(sum(x**2 for x in b))
#     return dot / (na * nb)

# async def search(query: str, top_k: int = 2) -> list[tuple[str, float]]:
#     """问题 → 向量 → 和库里每条算相似度 → 排序取前 k"""
#     qv = await get_embedding(query)
#     items = load()
#     if not items:
#         return []
#
#     scored = [(item["text"], cos(qv, item["vector"])) for item in items]
#     scored.sort(key=lambda x: x[1], reverse=True)
#     return scored[:top_k]

# if "__main__" == __name__:
#     import asyncio
#
#     async def main() -> None:
#         texts = [
#             "Python 的列表推导式怎么写",
#             "今天天气不错，适合出门散步",
#             "FastAPI 怎么做流式响应",
#         ]
#
#         items = []
#         for t in texts:
#             items.append({"text": t, "vector": await get_embedding(t)})
#         save(items)
#         print(f"入库 {len(items)} 条，当前库大小 {len(load())}")
#
#         print("\n检索「流式输出怎么实现」：")
#         for text, score in await search("流式输出怎么实现"):
#             print(f"{score:.4f}  {text}")
#
#     asyncio.run(main())
