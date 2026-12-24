
import asyncio
import httpx
import config

async def get_embedding(text: str) -> list[float]:
    """把一句话变成 1024 个数字"""
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            config.EMBEDDING_URL,
            headers={"Authorization": f"Bearer {config.EMBEDDING_KEY}"},
            json={"model": config.EMBEDDING_MODEL, "input": text},
        )

    if res.status_code != 200:
        raise RuntimeError(f"失败 {res.status_code}: {res.text[:200]}")
    return res.json()["data"][0]["embedding"]



async def get_embeddings(texts: list[str]) -> list[list[float]]:
    """批量向量化，返回顺序与传入一致"""
    async with httpx.AsyncClient(timeout=60) as client:      # 批量耗时长，超时放宽
        res = await client.post(
            config.EMBEDDING_URL,
            headers={"Authorization": f"Bearer {config.EMBEDDING_KEY}"},
            json={"model": config.EMBEDDING_MODEL, "input": texts},
        )
    if res.status_code != 200:
        raise RuntimeError(f"失败 {res.status_code}: {res.text[:200]}")

    data = res.json()["data"]
    data.sort(key=lambda x: x["index"])        # ★ 返回顺序不保证，必须按 index 排
    return [item["embedding"] for item in data]


if __name__ == "__main__":
    vec = asyncio.run(get_embedding("测试一句话"))
    print("维度:", len(vec))
    print("前三个数:", vec[:3])