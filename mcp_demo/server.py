from mcp.server import MCPServer
from datetime import datetime
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer("OwnDemo")

@mcp.tool()                                 # 注册成 MCP 工具：函数名=工具名，类型注解=参数 schema
def count_text(text: str) -> str:
    """统计输入文本的字符数和行数。"""
    lines = len(text.splitlines()) or 1
    return f"字符数：{len(text)}，行数：{lines}"

@mcp.tool()
def current_time() -> str:
    """返回服务器当前的本地日期时间，格式 YYYY-MM-DD HH:MM:SS。"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

@mcp.tool()
def divide(a:float, b:float) -> float:
    """两数相除；除数为 0 时返回工具错误。"""
    if b == 0:
        raise ToolError("除数不能为0")
    return a / b


if __name__ == "__main__":
    mcp.run(transport="stdio")