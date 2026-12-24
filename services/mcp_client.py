"""MCP 客户端封装：启动本地 MCP server，把它的工具转成模型能用的格式"""
import sys
from pathlib import Path

from mcp import Client,StdioServerParameters
from mcp.types import TextContent

SERVER_PATH = Path(__file__).resolve().parent.parent / "mcp_demo" / "server.py"


def server_params() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args = [str(SERVER_PATH)]
    )

async def list_openai_tools(client: Client) ->list[dict]:
    result = await client.list_tools()
    tools = []

    for tool in result.tools:
        tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            },
        })
    return tools

async def call_mcp_tool(client: Client, name: str, args: dict) -> str:
    result = await client.call_tool(name, args)
    text = "".join(
        block.text for block in result.content if isinstance(block, TextContent)
    )
    if result.is_error:
        raise RuntimeError(text or f"MCP 工具 {name} 执行失败")

    return text

def maks_mcp_fn(client: Client, name: str):              # 把一个 MCP 工具包成「像本地工具一样」的函数
    async def fn(**kwargs):                              # run_tool 里是 await fn(**args)，所以收关键字参数
        return await call_mcp_tool(client, name, kwargs) # kwargs 正好就是工具参数字典
    return fn
