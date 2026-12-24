from mcp import Client, StdioServerParameters       # v2 的客户端和 stdio 启动参数
from mcp.types import TextContent                   # 工具返回内容里的「文本块」类型
import sys                                          # sys.executable 是当前 venv 的 python.exe
import anyio                                        # anyio.run 作为异步入口（mcp 自带依赖）

from pathlib import Path



async def main() -> None:
    params = StdioServerParameters(                          # 告诉 Client 怎么启动 server 子进程
        command=sys.executable,                              # 用当前虚拟环境的 python.exe
        args=[str(Path(__file__).with_name("server.py"))],
    )

    async with Client(params) as client:                     # 进入：启动子进程并握手
        print("server_info:", client.server_info)            # 服务器身份，应看到 OwnDemo
        print("protocol:", client.protocol_version)          # 协商的 MCP 协议版本

        tools = await client.list_tools()                    # 发 tools/list
        print("tools:", [t.name for t in tools.tools])       # 应打印三个工具名
        for tool in tools.tools:                             # 逐个看自动生成的参数 schema
            print(" -",tool.name, "参数：", tool.input_schema)
        result = await client.call_tool("count_text",{"text": "你好 MCP"})
        print("count_text is_error",result.is_error)
        for block in result.content:                         # content 是块列表
            if isinstance(block, TextContent):
                print("count_text:", block.text)

        result = await client.call_tool("current_time",{})
        print("current_time is_error",result.is_error)
        for block in result.content:
            if isinstance(block, TextContent):
                print("current_time:", block.text)

        result = await client.call_tool("divide",{"a": 1, "b": 0})
        print("divide is_error",result.is_error)
        for block in result.content:
            if isinstance(block, TextContent):
                print("divide(1,0)", block.text)

        result = await client.call_tool("divide", {"a": 10, "b": 2})
        print("divide is_error", result.is_error)
        for block in result.content:
            if isinstance(block, TextContent):
                print("divide(10,2)", block.text)

        result = await client.call_tool("not_exist",{})
        print("not_exist is_error",result.is_error)
        for block in result.content:
            if isinstance(block, TextContent):
                print("not_exist:", block.text)


if __name__ == "__main__":
    anyio.run(main)
