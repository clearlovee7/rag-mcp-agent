"""文档入库：切分 → 向量化 → 存盘"""

from fastapi import APIRouter, HTTPException, File, UploadFile, Form
from pydantic import BaseModel

from rag.chunk import split
from rag.loader import extract
# from rag.store import load,save
from rag.store import add_items, count, reset, stats,delete_by_filename
from services.embedding import get_embeddings

router = APIRouter()

BATCH = 16   # 一次向量化多少段
MAX_BYTES = 10*1024*1024    # 单文件上限 10MB（1024*1024 是 1MB）

class IngestReq(BaseModel):
    """请求体结构，FastAPI 会自动校验"""
    filename: str = "未命名"
    content: str
    mode: str = "append"


async def _ingest_text(filename: str, content: str, mode: str) -> dict:
    """切分 → 批量向量化 → 写库。两个入口（JSON / 文件）都走这里"""
    if not content.strip():
        raise HTTPException(400,"内容为空")

    chunks = split(content)                  # list[dict]：每项含 text / index / start / end
    texts = [c["text"] for c in chunks]      # 向量化只需要文本，先把它们抽出来

    vectors: list[list[float]] = []
    for i in range(0, len(texts), BATCH):  # 分批，避免一次传太多
        vectors.extend(await get_embeddings(texts[i:i + BATCH]))
        
    total = len(chunks)  # 整篇一共切了几段，写进每条的 meta

    items = [
        {
            "text": c["text"],
            "vector": v,
            "meta": {
                "filename": filename,
                "chunk": c["index"],
                "start": c["start"],
                "end": c["end"],
                "total": total,
            }
        }
        for c, v in zip(chunks, vectors)
    ]

    if mode == "replace":
        reset()
    else:
        delete_by_filename(filename)

    add_items(items)

    return {"ok": True, "chunks": len(items), "total": count()}

@router.post("/api/ingest")
async def ingest(req: IngestReq) -> dict:
    return await _ingest_text(req.filename, req.content, req.mode)


@router.post("/api/ingest/file")
async def ingest_file(
        file: UploadFile = File(...),             # File(...) 表示"从请求体里取文件字段"，... 表示必填
        mode: str = Form("append")                # Form(...) 表示"从表单字段里取值"，默认 append
        )-> dict:
    """文件入口：multipart 上传二进制，交给 loader 解析"""
    name = file.filename or "未命名"

    data = await file.read()                       # 读出原始字节，类型 bytes（.text() 会把二进制读坏）

    if not data:
        raise HTTPException(400,"文件是空的")
    if len(data) > MAX_BYTES:
        raise HTTPException(413,"文件超过 10MB，请拆分后再上传")

    try:
        content = extract(name, data)
    except ValueError as e:
        raise HTTPException(400,str(e))
    except Exception as e:
        raise HTTPException(400, f"文件解析失败：{type(e).__name__}")

    return await _ingest_text(name, content, mode)



# @router.post("/api/ingest")
# async def ingest(req: IngestReq) -> dict:
#     if not req.content.strip():
#         raise HTTPException(400, "内容为空")
# 
#     chunks = split(req.content)         # 现在是 list[dict]
#     texts = [c["text"] for c in chunks]
# 
#     vectors: list[list[float]] = []
#     for i in range(0, len(texts), BATCH):        # 分批，避免一次传太多
#         vectors.extend(await get_embeddings(texts[i:i + BATCH]))
# 
#     total = len(texts)
# 
#     items = [
#         {
#             "text": c["text"],
#             "vector": v,
#             "meta": {
#                 "filename": req.filename,
#                 "chunk": c["index"],
#                 "start": c["start"],
#                 "end": c["end"],
#                 "total": total,
#             }
#         }
#         for c, v in zip(chunks, vectors)
#     ]
# 
#     # existing = [] if req.mode == "replace" else load()
#     # save(existing + items)
#     if req.mode == "replace":
#         reset()
#     add_items(items)
# 
#     return {"ok": True, "chunks": len(items), "total": count()}


@router.get("/api/store")
async def list_store() -> dict:
    return {"ok": True, **stats()}

    # items = load()
    # files: dict[str, int] = {}
    # for it in items:
    #     name = it.get("meta", {}).get("filename", "未知")
    #     files[name] = files.get(name, 0) + 1
    # return {"total": len(items), "files": files}



