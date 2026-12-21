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

from fastapi.responses import StreamingResponse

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
    
    # 先拿到完整结果（这里还是用原来的 ask，只是模拟流式）
    result = rag_full.ask(app.state.col, q)
    
    # 定义生成器：先发元数据，再发字符流
    def generate():
        # 1. 先发送 sources 和 check（作为第一个 SSE 事件）
        meta = {
            "type": "meta",
            "sources": result["sources"],
            "source": result["sources"],
            "check": result["check"]
        }
        yield f"data: {json.dumps(meta, ensure_ascii=False)}\n\n"
        
        # 2. 再发送模拟的逐字流
        for char in result["answer"]:
            token = {
                "type": "token",
                "content": char
            }
            yield f"data: {json.dumps(token, ensure_ascii=False)}\n\n"
            time.sleep(0.05)  # 模拟打字延迟
    
    # 返回 StreamingResponse，媒体类型必须是 text/event-stream
    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/")
def index():
    return FileResponse("static/index.html")


# 挂载必须是最后注册的路由，否则会抢先吞掉 /ask
app.mount("/static", StaticFiles(directory="static", html=True), name="static")