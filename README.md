# RAG + MCP Agent

基于 **FastAPI** 的知识库问答与 Function Calling Agent 项目：文档上传入库 → 向量召回 + Rerank 精排 → 模型多轮调用本地工具与外部 MCP 工具 → SSE 流式返回，前端使用 Vue 3 + Element Plus。

## 功能特性

- **RAG 检索链路**：支持 `.txt` / `.md` / `.pdf` / `.docx` 上传解析，按 300 字 / 重叠 100 字切分入库；检索时先向量召回 10 段，再经 `bge-reranker-v2-m3` 精排取前 5 段。
- **多轮 Tool Calling**：模型可连续多轮调用工具（最多 4 轮）；同一轮多个工具调用通过 `asyncio.gather` 并发执行。
- **工具失败重试与降级**：单个工具失败最多尝试 3 次（间隔 0.5s / 1s），全部失败时返回降级提示，不中断整条 SSE 流。
- **MCP 接入**：通过 stdio 启动本地 MCP Server，把其暴露的工具转成 OpenAI tools 格式，与本地工具合并后交给模型调用。
- **本地工具**：`search_knowledge_base`（知识库检索）、`list_documents`（文档统计）、`calculate`（基于 AST 的安全算术计算）。
- **前端交互**：知识库上传 / 删除 / 查看，聊天页展示工具执行步骤（调用中 / 完成 / 失败 + 耗时）与参考来源。

## 技术栈

| 层次 | 选型 |
|---|---|
| 后端 | Python 3.13、FastAPI、Uvicorn、Pydantic |
| 向量库 | Chroma（PersistentClient，本地持久化） |
| 模型服务 | OpenAI 兼容接口（硅基流动：对话模型 + `BAAI/bge-m3` Embedding + `BAAI/bge-reranker-v2-m3` Rerank） |
| Agent / MCP | 手写工具循环、重试与降级；`mcp[cli]` v2 SDK（stdio） |
| 前端 | Vue 3、TypeScript、Vite、Element Plus、marked + DOMPurify、highlight.js |

## 项目结构

```text
.
├── main.py                 # FastAPI 入口，挂载路由与 CORS
├── config.example.py       # 配置模板（复制为 config.py 并填写 API Key）
├── controllers/
│   ├── ingest.py           # 文档上传 / 入库 / 知识库列表接口
│   └── chat.py             # SSE 对话接口、多轮工具循环、并发与重试
├── agent/
│   └── tools.py            # 本地工具定义（TOOLS）与实现表（IMPL）
├── rag/
│   ├── loader.py           # txt / pdf / docx 解析与页眉页脚清洗
│   ├── chunk.py            # 固定长度 + 重叠切分
│   ├── store.py            # Chroma 增删查与统计
│   ├── retrieve.py         # 向量召回 + Rerank 两阶段检索
│   ├── bm25.py             # BM25 实验实现（未接入主链路）
│   └── hybrid.py           # RRF 融合实验实现（未接入主链路）
├── services/
│   ├── embedding.py        # Embedding 请求封装
│   ├── rerank.py           # Rerank 请求封装
│   ├── llm.py              # 流式对话与 tool_calls 聚合
│   └── mcp_client.py       # MCP Client 封装与工具格式转换
├── mcp_demo/
│   ├── server.py           # 自建 MCP Server（count_text / current_time / divide）
│   └── client.py           # 独立 MCP Client 测试脚本
├── eval/                   # 检索评测脚本（评测语料与题库不随仓库公开）
└── web/                    # Vue 3 + Element Plus 前端
```

## 快速开始

### 1. 准备配置

```powershell
cd G:\create-ai-py
Copy-Item config.example.py config.py
```

编辑 `config.py`，填写 `API_KEY`（硅基流动 API Key）。其余常量已有默认值。`config.py` 已在 `.gitignore` 中忽略，不会被提交。

### 2. 启动后端

```powershell
# 在虚拟环境中安装依赖
pip install fastapi "uvicorn[standard]" httpx openai chromadb pypdf python-docx python-multipart "mcp[cli]"

# 启动服务（项目根目录）
uvicorn main:app --reload --port 8000
```

健康检查：`GET http://127.0.0.1:8000/api/ping` → `{"ok": true}`。

### 3. 启动前端

```powershell
cd web
npm install
npm run dev
```

打开 `http://127.0.0.1:5174`。Vite 已配置 `/api` 代理到 `http://localhost:8000`。

## 使用说明

1. 进入「知识库」页面上传文档（`.txt` / `.md` / `.pdf` / `.docx`），可查看各文档已入库的片段数量；同名文档重新上传时会替换旧片段。
2. 进入「对话」页面提问：
   - 涉及库内资料的问题会触发 `search_knowledge_base`；
   - 问“有哪些文档”会触发 `list_documents`；
   - 需要精确算术时会触发 `calculate` 或 MCP 的 `divide`；
   - 需要当前时间 / 文本字数行数时分别触发 MCP 的 `current_time` / `count_text`。
3. 「执行过程」可展开查看每次工具调用的参数、状态与耗时，消息底部展示参考来源片段。

## API 概览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/ping` | 健康检查 |
| POST | `/api/ingest` | JSON 文本入库（`filename` / `content` / `mode`） |
| POST | `/api/ingest/file` | 表单上传文件入库（multipart） |
| GET | `/api/store` | 查看知识库文档及片段统计 |
| POST | `/api/chat` | SSE 流式对话，事件类型：`tool_call` / `tool_result` / `references` / `choices` / `error` |

## MCP 示例

`mcp_demo/server.py` 暴露 3 个工具：`count_text`、`current_time`、`divide`。

```powershell
# 用自带 Client 走 stdio 调用测试
python mcp_demo\client.py

# 用 MCP Inspector 调试（需要 uv）
mcp dev mcp_demo\server.py
```

`controllers/chat.py` 在每次 `/api/chat` 请求开始时通过 stdio 启动该 Server，请求结束时自动关闭子进程。

## 说明

- `eval/chunks.txt` 与 `eval/set.json` 含内部评测语料，未提交到本仓库；`eval/` 下仅保留评测脚本。
- `bm25.py` 与 `hybrid.py` 为检索实验代码，主链路当前使用向量召回 + Rerank。

## License

[MIT](LICENSE)
