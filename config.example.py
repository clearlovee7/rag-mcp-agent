"""全局配置示例：复制本文件为 config.py，填上自己的 API Key 后即可运行。

config.py 已在 .gitignore 中忽略，不会提交到 Git；本示例文件可以提交。
PowerShell 复制命令（在项目根目录执行，不要覆盖已有 config.py）：
    Copy-Item config.example.py config.py
"""

# ===== 必填 =====
API_KEY = ""                    # 必填：硅基流动 API Key，在 https://cloud.siliconflow.cn/ 的「API 密钥」里创建（形如 sk-... 或 pk-...）

# ===== 可选：默认已能跑，按需修改 =====
BASE_URL = "https://api.siliconflow.cn/v1"                     # 模型接口地址（OpenAI 兼容格式）
MODEL = "deepseek-ai/DeepSeek-V4.1-Flash"                     # 对话模型名

# ---- Embedding（检索链路默认与对话共用同一个 Key）----
EMBEDDING_URL = "https://api.siliconflow.cn/v1/embeddings"    # 向量化接口地址
EMBEDDING_MODEL = "BAAI/bge-m3"                               # 向量模型，维度 1024
EMBEDDING_KEY = API_KEY                                       # 与对话共用 API_KEY；若用别的服务商可单独填

# ---- 对话与检索参数 ----
MAX_TOOL_ROUNDS = 4            # 一次提问最多允许模型连续调几轮工具（防止死循环）
MAX_HISTORY = 10               # 送入模型的对话窗口条数上限
SUMMARY_MAX_CHARS = 300        # 历史对话摘要最多保留多少字（既写进提示词，也做硬截断兜底）
RAG_TOP_K = 5                  # 检索最终返回给模型的片段数
RAG_MIN_SCORE = 0.5            # 旧的向量相似度阈值，当前检索链路未使用，保留兼容

# ---- 工具失败重试 ----
TOOL_MAX_ATTEMPTS = 3          # 每个工具最多尝试几次（含第一次）
TOOL_RETRY_DELAY = 0.5         # 第 n 次失败后等待 n*0.5 秒（即 0.5s、1s）
CONFIRM_TIMEOUT = 120           # 危险工具等用户确认的最长秒数，超时按拒绝处理


# ---- 提示词 ----
SYSTEM_PROMPT = "你是一个简洁的中文助手，回答控制在三句话内。"

AGENT_SYSTEM_PROMPT = """你是项目知识助手。
需要项目相关信息时，调用 search_knowledge_base 工具检索，不要凭记忆回答。
检索结果不够时，直接回答"根据已有资料无法回答"，不要编造。
另外还有三个外部 MCP 工具：current_time（当前时间）、count_text（统计字符数和行数）、divide（两数相除）；
用户提到当前时间、统计文本字数/行数、除法计算时，调用对应工具。
调用规则：
- 用户问项目资料里的具体内容，只调 search_knowledge_base。
- 只有用户明确问"有哪些文档/资料"时，才调 list_documents。
- 只有用户明确问当前时间、文本字数/行数、除法时，才调对应的 MCP 工具。
- 不要为了确认环境而调用无关工具。
"""

RAG_SYSTEM_PROMPT = """你是项目知识助手。请仅根据以下参考资料回答用户问题。
如果参考资料中没有相关信息，直接回答"根据已有资料无法回答"，不要编造。

【参考资料】
{context}"""
