"""工具定义：告诉模型它能调什么"""
import ast                     # 把表达式解析成语法树，用来安全求值
import operator                # 把运算符映射成 Python 函数

TOOLS= [{
    "type": "function",
    "function": {
        "name": "search_knowledge_base",
        "description": (
            "在项目知识库中检索相关片段。"
            "当用户问题涉及已入库文档的内容时调用；"
            "闲聊、问候、通用常识问题不要调用。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "检索用的关键词或问题，尽量包含专有名词",
                }
            },
            "required": ["query"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "list_documents",
        "description": (
            "列出知识库里有哪些文档，以及每个文档切成了多少段。"
            "用户问「库里有几份文档」「都有什么资料」「知识库有多少内容」时调用。"
        ),
        "parameters": {
            "type": "object",
            "properties": {}
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "calculate",
        "description": (
            "计算数学表达式，支持 + - * / 和括号。"
            "用户要求算数时调用，比如「(1200+300)*2 等于多少」。"
            "不要自己心算，算术容易出错，交给这个工具算。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "数学表达式，例如 (1200 + 300) * 2"
                }
            },
            "required": ["expression"]
        }
    }

},
{
    "type": "function",
    "function": {
        "name": "delete_document",
        "description": (
            "删除知识库中某份文档的全部片段，属于危险操作。"
            "只有用户明确要求删除某份文档时才调用；"
            "不确定文件名时先调 list_documents 查。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {
                    "type": "string",
                    "description": "要删除的文档文件名，和 list_documents 显示的一致",
                }
            },
            "required": ["filename"]
        }
    }
}
]


async def _search_knowledge_base(query: str) -> dict:
    """检索知识库，返回拼好的片段文本（工具结果统一是字符串）"""
    from rag.retrieve import retrieve

    hits = await retrieve(query)
    if not hits:
        return {"text": "（知识库中未检索到相关内容）", "references": []}

    text =  "\n\n".join(
        f'[片段{i + 1} | {h["meta"].get("filename", "未知")} '
        f'第{int(h["meta"].get("chunk", 0)) + 1}段]\n{h["text"]}'
        for i, h in enumerate(hits)
    )
    return {"text": text, "references": hits}

async def _list_documents() -> str:
    """列出库里的文件和段数。没有参数，直接读统计"""
    from rag.store import stats

    s = stats()
    if not s.get("total"):
        return "知识库当前是空的，还没有任何文档。"

    lines = [f"共{s['total']}段，包含以下文件："]
    for name, n in s["files"].items():
        lines.append(f"- {name}: {n}段 ")

    return "\n".join(lines)

_OPS = {
    ast.Add: operator.add,      # +
    ast.Sub: operator.sub,      # -
    ast.Mult: operator.mul,     # *
    ast.Div: operator.truediv,  # /
    ast.Pow: operator.pow,      # **
    ast.USub: operator.neg,     # 负号
}

def _eval_ast(node) -> float:
    """递归遍历语法树，只认数字和 _OPS 里的运算符"""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value                                       # 数字字面量，直接返回
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))  # 二元运算 a

    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_ast(node.operand))                      # 一元运算 -a
    raise ValueError(f"不支持的写法：{ast.dump(node)[:40]}")

async def _calculate(expression: str) -> str:
    """安全计算四则运算。用 ast 解析，不用 eval"""
    try:
        tree = ast.parse(expression, mode="eval")

        return str(_eval_ast(tree.body))
    except ZeroDivisionError:
        return  "计算失败：除数不能为 0"
    except Exception as e:
        return f"计算失败：{e}"



async def _delete_document(filename: str) -> str:
    """删除知识库中某份文档的全部片段（危险操作，执行前要等用户确认）"""
    from rag.store import stats,delete_by_filename

    s = stats()
    files = s.get("files", {})
    if filename not in files:
        name = "、".join(files) or "(暂无文档)"
        return f"删除失败：没有找到文档{filename}。 当前文档{name}"

    n = files[filename]
    delete_by_filename(filename)

    return f"已删除文档{filename},共移除{n}段"

DANGEROUS_TOOLS = {"delete_document"}

IMPL = {
    "search_knowledge_base": _search_knowledge_base,
    "list_documents": _list_documents,
    "calculate": _calculate,
    "delete_document": _delete_document,
}