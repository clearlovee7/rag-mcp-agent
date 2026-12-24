"""评测：纯向量 vs 向量+rerank，算 Recall@10 / Hit@5 / MRR@5"""

import asyncio                                    # 要跑 async 函数
import json                                       # 读 set.json
from pathlib import Path                          # 用 __file__ 定位，不受启动目录影响

from rag.retrieve import retrieve                 # 两阶段检索（向量召回 + rerank）
from rag.store import fetch_all                   # 拿全库文本，用于 gold 自检
from rag.store import search as vector_search     # 纯向量检索

SET_PATH = Path(__file__).parent / "set.json"     # 评测集就在同目录


def load_cases() -> list[dict]:
    """读评测集。JSON 是数组，每项 {q, gold}"""
    return json.loads(SET_PATH.read_text(encoding="utf-8"))


def all_texts() -> list[str]:
    """库里所有片段原文，只用于 gold 自检"""
    data = fetch_all()
    return data["documents"] or []


def self_check(cases: list[dict], texts: list[str]) -> list[str]:
    """gold 自检：每个片段在库里应该恰好命中 1 段。命中 0 段=填错，命中多段=太泛"""
    problems: list[str] = []
    for c in cases:
        for g in c["gold"]:
            n = sum(1 for t in texts if g in t)     # 数有多少段包含这个片段
            if n == 0:
                problems.append(f"  不存在：{c['q']} → {g}")
            elif n > 3:
                problems.append(f"  太泛（命中 {n} 段）：{c['q']} → {g}")
    return problems


def first_rank(hits: list[dict], gold: list[str]) -> int | None:
    """返回第一条命中 gold 的排名（从 1 起）；一条都没命中返回 None"""
    for i, h in enumerate(hits, start=1):
        if any(g in h["text"] for g in gold):      # 任一 gold 片段出现即算命中
            return i
    return None


async def score_ranking(name: str, cases: list[dict], ranker) -> dict:
    """跑一个检索方案，返回三个指标"""
    n = len(cases)
    recall10 = hit5 = 0                            # 计数器
    mrr = 0.0                                      # MRR 累加器

    for i, c in enumerate(cases, start=1):
        print(f"  {name} {i}/{n} {c['q'][:16]}", flush=True)   # 逐题打进度，flush 立刻刷出，不然全程静默看着像卡死
        ranked = await ranker(c["q"])              # 拿到有序的 10 条
        if first_rank(ranked, c["gold"]) is not None:
            recall10 += 1                          # 前 10 里有正确答案
        r = first_rank(ranked[:5], c["gold"])      # 只看前 5
        if r is not None:
            hit5 = hit5 + 1
            mrr = mrr + (1 / r)                           # 第 1 名计 1.0，第 3 名计 0.333

    return {"name": name, "recall10": recall10 / n, "hit5": hit5 / n, "mrr": mrr / n}


async def vec_rank(q: str) -> list[dict]:
    """纯向量方案：取 10 条，阈值关掉"""
    return await vector_search(q, top_k=10, min_score=0.0)


async def rerank_rank(q: str) -> list[dict]:
    """rerank 方案：召回 10 条后重排，同样返回 10 条（MRR 需要完整排名）"""
    return await retrieve(q, top_k=10)


async def main() -> None:
    cases = load_cases()
    texts = all_texts()

    problems = self_check(cases, texts)             # 先自检，gold 有问题后面全白跑
    print(f"评测集 {len(cases)} 条")
    if problems:
        print(f"gold 自检发现 {len(problems)} 个问题：")
        print("\n".join(problems))
    else:
        print("gold 自检通过")

    a = await score_ranking("纯向量", cases, vec_rank)
    b = await score_ranking("向量+rerank", cases, rerank_rank)

    print(f"\n{'方案':<14}{'Recall@10':>11}{'Hit@5':>9}{'MRR@5':>9}")
    for r in (a, b):
        print(f"{r['name']:<14}{r['recall10']:>11.2f}{r['hit5']:>9.2f}{r['mrr']:>9.2f}")


if __name__ == "__main__":
    asyncio.run(main())
