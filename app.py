import os
from contextlib import asynccontextmanager
from pathlib import Path
import json
import time
import agent

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fastapi.responses import StreamingResponse#流式输出
from typing import Optional,Dict,List

import rag_full  # 复用你的检索+问答主链路
import native_tools

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


# 启动时建一次库，挂到 app.state，避免每问一次重建向量库
# 首次启动（空卷）init_db 会自动全量建库；笔记更新后设 REBUILD_INDEX=true 强制重建
@asynccontextmanager
async def lifespan(app: FastAPI):
    rebuild = os.getenv("REBUILD_INDEX", "false").lower() in ("1", "true", "yes", "on")
    app.state.col = rag_full.init_db(rebuild=rebuild)
    native_tools.col = app.state.col
    yield


app = FastAPI(lifespan=lifespan)


class AskReq(BaseModel):
    question: str
    history:Optional[List[Dict[str,str]]]=None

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
#这里return的是一个对象，但是在传输给前端的过程中会自己进行JSONstringify转化为json字符串传输




# 原来的 /ask 保持不变，下面新增一个流式端点
@app.post("/ask/stream")
def ask_stream(req: AskReq):
    q = req.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="question 不能为空")
    
    def generate():
        # rag_full.ask_stream 是同步生成器，每次 yield 一个字典
        for event in rag_full.ask_stream(app.state.col, q,history=req.history or []):
            # 转成 SSE 格式：data: {...}\n\n
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")

#新增agent调用端点
@app.post("/agent/ask")
def agent_ask(req: AskReq):
    q = req.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="question 不能为空")
    result = agent.ask_agent(q,req.history or [])
    return {"answer": result["answer"], "sources": result["sources"], "source": result["sources"]}

#要使用流式输出的话需要重写链路，而前端只能接收生成器形式的结果，因此将结果封装成生成器格式
@app.post("/agent/ask/stream")
def agent_ask_stream(req: AskReq):
    q = req.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="question 不能为空")
    result = agent.ask_agent(q,req.history or [])
    def generate():
        yield f"data: {json.dumps({'type': 'sources', 'sources': result['sources']}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'token', 'content': result['answer']}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'history', 'role': 'user', 'content': q}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'history', 'role': 'assistant', 'content': result['answer']}, ensure_ascii=False)}\n\n"
    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


# 挂载必须是最后注册的路由，否则会抢先吞掉 /ask
app.mount("/static", StaticFiles(directory=BASE_DIR / "static", html=True), name="static")