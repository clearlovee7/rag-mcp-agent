"""大模型调用层：对外只暴露一个异步生成器"""
from openai import AsyncOpenAI

import config

client = AsyncOpenAI(
    api_key=config.API_KEY,
    base_url=config.BASE_URL,
)

def trim(messages: list[dict]) -> list[dict]:
    """保留 system 和当前提问所在的完整一轮，其余历史最多补到 MAX_HISTORY 条"""
    system = [m for m in messages if m["role"] == "system"]
    dialog = [m for m in messages if m["role"] != "system"]
    if len(dialog) <= config.MAX_HISTORY:
        return system + dialog

    user_idx = [i for i, m in enumerate(dialog) if m["role"] == "user"]     # 所有 user 消息的位置
    if not user_idx:                                        # 极端情况：没有 user
        return system + dialog[-config.MAX_HISTORY:]        # 退回只截尾部

    last_user = user_idx[-1]                                # 最后一条 user = 本轮问题

    current = dialog[last_user:]                            # 本轮问题及其后的工具消息

    budget = max(0, config.MAX_HISTORY - len(current))      # 还能补多少条旧历史

    older = dialog[:last_user][-budget:] if budget else []  # 从旧历史尾部往前补
    while older and older[0]["role"] != "user":
        older.pop(0)

    return system + older + current                         # 旧历史 + 完整本轮


async def summarize_history(previous_summary: str, dropped: list[dict]) -> str:
    """把旧摘要 + 被挤出的历史消息合并成一段新摘要；失败时返回旧摘要"""
    lines = []                                              # 被挤出的消息转成可读文本
    for m in dropped:                                       # 逐条取被裁掉的消息
        role = "用户" if m.get("role") == "user" else "助手"  # 只处理 user / assistant
        content = (m.get("content", "") or "").strip()
        if content:
            lines.append(f"{role}: {content}")

    if not lines:
        return (previous_summary or "").strip()

    old = (previous_summary or "").strip() or "(无)"
    history_text = "\n".join(lines)

    prompt = f"""请把下面「旧摘要」和「新增对话」合并成一段新的对话摘要。
    要求：
    1. 保留用户给出的事实、偏好、姓名、目标、结论、待办，以及已经执行过的操作结果。
    2. 不要编造没有出现过的信息，不要写客套话。
    3. 用简洁的中文短句或条目，总长度不超过 {config.SUMMARY_MAX_CHARS} 字。

    【旧摘要】
    {old}

    【新增对话】
    {history_text}"""

    try:
        response = await client.chat.completions.create(
            model=config.MODEL,
            messages=[
                {"role": "system", "content": "你负责压缩对话历史，只输出摘要正文。"},
                {"role": "user", "content": prompt},
            ],
            stream=False,
            temperature=0.2                                 # 低温度，摘要尽量稳定
        )

        text = (response.choices[0].message.content or "").strip()
        return text[:config.SUMMARY_MAX_CHARS]
    except Exception as e:
        print(f"[摘要失败] {type(e).__name__}: {e}", flush=True)
        return (previous_summary or "").strip()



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