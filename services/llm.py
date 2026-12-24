"""大模型调用层：对外只暴露一个异步生成器"""
from openai import AsyncOpenAI

import config

client = AsyncOpenAI(
    api_key=config.API_KEY,
    base_url=config.BASE_URL,
)

def trim(messages: list[dict]) -> list[dict]:
    """系统提示全留，对话只留最近 N 条，且保证从 user 开头"""
    system = [m for m in messages if m["role"] == "system"]
    dialog = [m for m in messages if m["role"] != "system"][-config.MAX_HISTORY:]
    while dialog and dialog[0]["role"] != "user":           # 裁完可能以 assistant 开头
        dialog.pop(0)
    return system + dialog

async def stream_chat(messages: list[dict], tools: list[dict] | None = None):
    """调用模型，逐块 yield 正文。调用方用 async for 消费"""

    body = {
        "model": config.MODEL,
        "messages": trim(messages),
        "stream": True,
    }

    if tools:
        body["tools"] = tools  # 只有传了才加

    stream = await client.chat.completions.create(**body)

    tool_calls: dict[int, dict] = {}  # 按 index 累加

    async for chunk in stream:
        if not chunk.choices:
            continue

        delta = chunk.choices[0].delta

        if getattr(delta, "reasoning_content", None):        # 思考内容不往外抛
            continue

        # ---------- 工具调用帧 ----------
        if delta.tool_calls:
            for d in delta.tool_calls:
                i = d.index or 0
                if i not in tool_calls:
                    tool_calls[i] = {
                        "id": "", "type": "function",
                        "function": {"name": "", "arguments": ""},
                    }
                t = tool_calls[i]
                if d.id:
                    t["id"] += d.id  # 只在第一片出现
                if d.function and d.function.name:
                    t["function"]["name"] += d.function.name
                if d.function and d.function.arguments:
                    t["function"]["arguments"] += d.function.arguments  # 字符串拼接
            continue  # 工具帧不吐正文

        piece = delta.content or ""
        if piece:
            yield {"content": piece}

    # 流结束后，如果累到了工具调用，一次性吐出
    if tool_calls:
        yield {"tool_calls": [tool_calls[k] for k in sorted(tool_calls)]}

# 单独运行本文件即可验证，不必启动服务
if __name__ == "__main__":
    import asyncio

    async def _test() -> None:
        messages = [{"role": "user", "content": "用三句话介绍 Python 的异步编程"}]
        async for ev in stream_chat(messages):
            if "content" in ev:
                print(ev["content"], end="", flush=True)
        print()


    asyncio.run(_test())