import os
from contextlib import asynccontextmanager
import json
import time

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fastapi.responses import StreamingResponse#流式输出
from typing import Optional,Dict,List

import rag_full  # 复用你的检索+问答主链路

load_dotenv()


# 启动时建一次库，挂到 app.state，避免每问一次重建向量库
@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.col = rag_full.init_db(rebuild=False)  # 首次可改 True 建库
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


@app.get("/")
def index():
    return FileResponse("static/index.html")


# 挂载必须是最后注册的路由，否则会抢先吞掉 /ask
app.mount("/static", StaticFiles(directory="static", html=True), name="static")