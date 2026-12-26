"""对话接口：检索 → 拼接上下文 → SSE 流式返回"""
import json
import asyncio
import time
import uuid                                   # ★ 生成确认编号 confirm_id

from contextlib import AsyncExitStack         # 托管异步资源，类似 async with，但不用缩进整段代码

from chromadb.db import system
from mcp import Client

from services.mcp_client import server_params,list_openai_tools,maks_mcp_fn

from fastapi import APIRouter
from fastapi.responses import StreamingResponse    # ★ 流式响应专用
from pydantic import BaseModel

import config
from agent.tools import IMPL,TOOLS,DANGEROUS_TOOLS
# from rag.store import search
from rag.retrieve import retrieve
from services.llm import stream_chat,summarize_history

router = APIRouter()

PENDING_CONFIRMS: dict[str, asyncio.Future] = {}       # confirm_id → 等待用户决定的 Future

class ConfirmReq(BaseModel):
    confirm_id: str
    approved: bool                                     # True=允许，False=拒绝

class ChatReq(BaseModel):
    messages: list[dict]
    summary: str = ""
    summary_count: int = 0


def sse(obj: dict) -> str:
    """统一封装 SSE 帧，冒号后有空格是硬要求"""
    return f"data: {json.dumps(obj,ensure_ascii =False)}\n\n"

@router.post("/api/chat")
async def chat(req: ChatReq):
    # ★ 注意：这是生成器，响应开始后才执行，所以异常不能靠 HTTP 状态码表达
    async def event_stream():
        stack = AsyncExitStack()                # 用来托管 MCP Client 的进入和关闭
        try:
            mcp_client = await stack.enter_async_context(Client(server_params()))      # 启动 server.py

            mcp_tools = await  list_openai_tools(mcp_client)

            mcp_names = [t["function"]["name"] for t in mcp_tools]

            all_tools = TOOLS + mcp_tools


            history = req.messages

            if len(history) > config.MAX_HISTORY:
                cut = len(history) - config.MAX_HISTORY
                while cut < len(history) and history[cut].get("role") != "user":  # 切点往后挪到 user
                    cut +=1
                if cut >= len(history):
                    cut = len(history) - 1
            else:
                cut = 0

            summary = (req.summary or "").strip()
            already = min(max(req.summary_count, 0), len(history))           # 已摘要的前缀条数，防越界

            if cut > already:
                summary = await summarize_history(summary, history[already:cut])
                already = cut

                yield sse({"type": "summary", "text": summary, "count": already})

            system_text = config.AGENT_SYSTEM_PROMPT

            if summary:
                system_text += f"\n\n【历史对话摘要】\n{summary}"



            working = [
                {"role": "system", "content": system_text},
                *history[already:],
            ]

            finished = False            # 标记：模型是否已经"不再调工具、直接给出回答"

            async def run_tool(name: str, args: dict, fn) -> tuple[bool,object,int]:  # 把单个工具的调用包一层，便于并发

                start = time.perf_counter()         # 开始计时（单调时钟，不会因改系统时间跳变）

                if fn is None:  # IMPL 里没这个名字
                    return False, f"未知工具：{name}", 0  # 返回字符串而不是抛异常，让模型能读懂

                last_err = None                 # 记录最后一次异常，重试用完

                for attempt in range(1, config.TOOL_MAX_ATTEMPTS + 1):          # 第 1 次到第 3 次尝试

                    try:
                        result =  await fn(**args)  # 真正执行工具（**args 把字典展开成关键字参数）
                        ms = int((time.perf_counter() - start) * 1000)      # 成功时算总耗时（含前面重试等待）

                        return True, result, ms

                    except Exception as e:  # 单个工具失败，不能拖垮整条流
                        last_err = e
                        print(f"[工具重试] {name} 第 {attempt} 次失败：{type(e).__name__}: {e}",flush=True)

                        if attempt < config.TOOL_MAX_ATTEMPTS:
                            await asyncio.sleep(config.TOOL_RETRY_DELAY * attempt)

                ms = int((time.perf_counter() - start) * 1000)      # 全部失败：也算总耗时

                # 全部尝试都失败 → 降级为一段模型能懂的文本
                return (
                            False,
                            f"工具 {name} 暂时不可用（已尝试 {config.TOOL_MAX_ATTEMPTS} 次）："
                            f"{type(last_err).__name__}: {last_err}。请告诉用户稍后再试，不要编造资料。",
                            ms
                        )



            for _ in range(config.MAX_TOOL_ROUNDS):

                # ---------- 第 1 轮：带工具 ----------
                pending = None
                async for ev in stream_chat(working, all_tools):
                    if "content" in ev:
                        yield sse({"choices": [{"delta": {"content": ev["content"]}}]})
                    elif "tool_calls" in ev:
                        pending = ev["tool_calls"]

                if not pending:
                    # yield "data: [DONE]\n\n"
                    finished = True
                    break

                working.append({"role": "assistant", "tool_calls": pending})


                jobs =[]
                for call in pending:
                    name = call["function"]["name"]
                    args = json.loads(call["function"]["arguments"] or "{}")
                    fn = IMPL.get(name)  # 先查本地分发表
                    if fn is None and name in mcp_names:
                        fn = maks_mcp_fn(mcp_client, name)

                    jobs.append((call, name, args, fn))


                    yield sse({"type": "tool_call", "id": call["id"], "name": name, "args": args})




                # results = await asyncio.gather(
                #     *(run_tool(name,args,fn) for call,name,args,fn in jobs)
                # )


                # for (call, name, args, fn) , (ok, result, ms) in zip(jobs,results):
                #
                #     yield sse({"type": "tool_result", "id": call["id"], "name": name, "ok": ok,  "ms": ms})
                #
                #     if isinstance(result, dict):
                #         if result.get("references"):
                #             yield sse({
                #                         "type": "references",
                #                         "items": result["references"],
                #                     })
                #         text = result.get("text","")
                #     else:
                #         text = str(result)
                #
                #     working.append({"role": "tool", "tool_call_id": call["id"], "content": text})

                approved_jobs = []            # 允许执行的调用列表
                cancelled = {}                # call_id → 取消时回填给模型

                for job in jobs:
                    call, name, args, fn = job
                    if name not in DANGEROUS_TOOLS:
                        approved_jobs.append(job)           # 普通工具不用确认，直接放行
                        continue

                    confirm_id = uuid.uuid4().hex
                    future = asyncio.get_running_loop().create_future()
                    PENDING_CONFIRMS[confirm_id] = future

                    yield sse({
                        "type": "tool_confirm",
                        "id": confirm_id,
                        "tool_call_id": call["id"],
                        "name": name,
                        "args": args
                    })

                    try:
                        approved = await asyncio.wait_for(future, timeout=config.CONFIRM_TIMEOUT)

                    except asyncio.TimeoutError:
                        approved = False
                    finally:
                        PENDING_CONFIRMS.pop(confirm_id, None)


                    if approved:
                        approved_jobs.append(job)
                    else:
                        cancelled[call["id"]] = (
                            f"用户未批准执行 {name}，操作已取消，没有产生任何修改。"
                        )

                results = await asyncio.gather(
                    *(run_tool(name, args, fn) for call, name, args, fn in approved_jobs),
                )
                result_by_call = {
                    job[0]["id"]:res for job, res in zip(approved_jobs, results)
                }

                for call, name, args, fn in jobs:
                    if call["id"] in cancelled:
                        yield sse({
                            "type": "tool_result",
                            "id": call["id"],
                            "name": name,
                            "ok": False,
                            "ms": 0,
                            "cancelled": True             # 前端可显示「已取消」
                        })

                        working.append({
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": cancelled[call["id"]],
                        })

                        continue

                    ok, result, ms = result_by_call[call["id"]]
                    yield sse({
                        "type": "tool_result",
                        "id": call["id"],
                        "name": name,
                        "ok": ok,
                        "ms": ms,
                    })

                    if isinstance(result, dict):
                        if result.get("references"):
                            yield sse({"type": "references", "items": result["references"]})
                        text = result.get("text", "")
                    else:
                        text = str(result)


                    working.append({"role":"tool", "tool_call_id": call["id"], "content": text})


            if not finished:
                # ---------- 第 2 轮：不带工具，纯生成 ----------
                async for ev in stream_chat(working):
                    if "content" in ev:
                        yield sse({"choices": [{"delta": {"content": ev["content"]}}]})

            # ⑤ 结束标记
            yield "data: [DONE]\n\n"

            # call = pending[0]
            # args = json.loads(call["function"]["arguments"] or "{}")
            # query= args.get("query", "")
            #
            # yield sse({"type": "tool_call", "name": call["function"]["name"], "query": query})
            #
            # # hits = await search(query)
            # hits = await retrieve(query)
            #
            # if hits:
            #     yield sse({
            #         "type": "references",
            #         "items": hits,
            #     })

            # ---------- 回填工具结果 ----------
            # working.append({"role": "assistant", "tool_calls": [call]})
            # working.append({
            #     "role": "tool",
            #     "tool_call_id": call["id"],
            #     "content": "\n\n".join(
            #         f'[片段{i+1} | {h["meta"].get("filename", "未知")} '
            #         f'第{int(h["meta"].get("chunk", 0)) + 1}段]\n{h["text"]}'
            #         for i, h in enumerate(hits)
            #     ) or "（知识库中未检索到相关内容）",
            # })



        except Exception as e:
            # ★ 已经返回 200 了，错误只能用数据帧告诉前端
            yield sse({"error": str(e)})

        finally:
            await stack.aclose()



    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/api/chat/confirm")
async def confirm(req: ConfirmReq):
    """前端点击允许/拒绝后调用，唤醒正在等待的 /api/chat 流"""
    fut = PENDING_CONFIRMS.get(req.confirm_id)
    if fut is None or fut.done():
        return {"ok": False, "error": "确认已过期或不存在"}

    fut.set_result(req.approved)
    return {"ok": True}