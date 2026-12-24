from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from controllers.ingest import router as ingest_router
from controllers.chat import router as chat_router

app = FastAPI(title = "create-ai-py")

# ★ 前端在 5173 端口，这里是 8000，属于跨域，不加这段浏览器会拦截
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],       # 开发阶段全放开，上线前改成具体域名
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest_router)  # 挂载入库路由
app.include_router(chat_router) 

@app.get("/api/ping")
async def ping():
    return {"ok": True}