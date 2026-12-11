import os
from contextlib import asynccontextmanager

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import rag_full  # ← 复用你的检索+问答主链路

load_dotenv()


# 启动时建一次库，挂到 app.state，避免每问一次重建向量库
@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.col = rag_full.init_db(rebuild=False)  # 首次可改 True 建库
    yield


app = FastAPI(lifespan=lifespan)


class AskReq(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


# 用 def（非 async）：rag_full.ask 内部是同步 requests，放线程池不阻塞事件循环
@app.post("/ask")
def ask(req: AskReq):
    q = req.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="question 不能为空")
    result = rag_full.ask(app.state.col, q)
    # 关键：返回 sources（复数）对齐前端；source 单数也一并给，兼容旧字段
    return {
        "answer": result["answer"],
        "sources": result["sources"],
        "source": result["sources"],
        "check": result["check"],
    }


@app.get("/")
def index():
    return FileResponse("static/index.html")


# 挂载必须是最后注册的路由，否则会抢先吞掉 /ask
app.mount("/static", StaticFiles(directory="static", html=True), name="static")