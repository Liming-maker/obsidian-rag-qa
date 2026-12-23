#W2-2 + W2-3 + W2-4 合并：切片(chunk_notes.py) -> ChromaDB 建库(build_index.py) -> 检索 -> 拼 prompt -> 调模型 -> 校验
# 检索只用 chromadb，无开关、无关键词兜底

import os
import re
import sys
import json
from pathlib import Path

import requests
import chromadb

from dotenv import load_dotenv
#使用dotenv来读取.env中的虚拟环境变量的值；容器内由 docker-compose 直接注入环境变量

# --------- 配置 ---------
# 以文件所在目录为基准，保证从任意工作目录启动都能找到数据（容器内 WORKDIR=/app）
BASE_DIR=Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# 所有路径均可用环境变量覆盖：容器把向量库放到持久卷 /app/data 下
NOTES_DIR=Path(os.getenv("OBSIDIAN_NOTES", str(BASE_DIR / "notes")))
CHUNK_FILE=Path(os.getenv("CHUNK_FILE", str(BASE_DIR / "chunks.jsonl")))
DB_PATH=os.getenv("CHROMA_DB_PATH", str(BASE_DIR / "chroma_db"))
COLLECTION="notes"
TOP_K=5

API_KEY=os.getenv("DEEPSEEK_API_KEY")
BASE_URL=os.getenv("DEEPSEEK_BASE_URL")
MODEL=os.getenv("DEEPSEEK_MODEL")

# ---------- prompt：system 只放规则，user 放片段与问题 ----------
SYSTEM_RULES = """你是一个只依据给定笔记片段回答的助手。
规则：
1. 只能使用【笔记片段】里的信息，不得使用片段之外的知识。
2. 每个结论后必须标注来源，格式严格为 [来源: 文件路径]，路径必须原样抄自片段标注。
3. 若片段中没有能回答问题的信息，只输出一句话：「我的笔记里没有相关内容」，不要解释、但允许基于片段归纳。
4. 不要复述问题，不要写开场白或总结。"""
ABSTAIN = "我的笔记里没有相关内容"

# ---------- 1) 切片：读 ./notes 下所有 .md，按标题切，保留 source ----------
def build_chunks():
  files=list(NOTES_DIR.rglob("*.md"))
  if not files:
    raise FileNotFoundError(f"{NOTES_DIR} 下没有 .md 笔记：先复制 5-10 篇进去")
  chunks=[]
  for p in files:
    lines=p.read_text(encoding="utf-8").splitlines()

    if lines and lines[0].strip() == "---":
      end = next((i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"), None)
      if end:
        lines = lines[end + 1:]        # 丢掉 --- 到 --- 之间的元数据
        
    title,buf="开头",[]
    for line in lines:
      if line.startswith("#"):
        text="\n".join(buf).strip()
        if(len(text)>20):
          chunks.append({"title":title,"text":text,"source":str(p)})
        title,buf=line.lstrip("# ").strip(),[]
      else:
        buf.append(line)
    text="\n".join(buf).strip()
    if len(text)>20:
      chunks.append({"title":title,"text":text,"source":str(p)})
  if not chunks:
    raise ValueError("切片为空：笔记太短或者只有标题")
  CHUNK_FILE.parent.mkdir(parents=True, exist_ok=True)
  with CHUNK_FILE.open("w",encoding="utf-8") as f:
    for c in chunks:
      f.write(json.dumps(c,ensure_ascii=False) + "\n")
  print(f"[1/4] 切片：{len(files)} 篇笔记 -> {len(chunks)} 个切片 -> {CHUNK_FILE}")
  return chunks

# ---------- 2) ChromaDB 建库：命令行每次重建；Web 服务复用 ----------

def init_db(rebuild=False):
  Path(DB_PATH).mkdir(parents=True, exist_ok=True)
  client=chromadb.PersistentClient(path=DB_PATH)
  if rebuild:
    try:
      client.delete_collection(COLLECTION)
    except Exception:
      pass
    col=client.create_collection(COLLECTION)
    chunks=build_chunks()
    col.add(
      ids=[f"chunk-{i}" for i in range(len(chunks))],
      documents=[c["text"] for c in chunks],
      metadatas=[{"title":c["title"],"source":c["source"]}for c in chunks]
    )
    print(f"[2/4] ChromaDB 建库完成：collection={COLLECTION}")
  else:
    try:
      col=client.get_collection(COLLECTION)
      print("[2/4] 复用已有 ChromaDB 向量库")
    except Exception:
      print("[2/4] 未找到向量库，转为全量建库")
      return init_db(rebuild=True)
  print(f"      当前切片数：{col.count()}")
  return col

# ---------- 3) 向量检索 Top-K ----------

def retrieve(col,question,k=TOP_K):
  n=min(col.count(),k)
  if n == 0:
     return []
  res= col.query(query_texts=[question],n_results=n)
  return [
    {"text":d,"source":m["source"]}
    for d,m in zip(res["documents"][0],res["metadatas"][0])
  ]

#---------- 历史裁剪：限制轮数与 token ----------

def trim_history(history, max_rounds=5, max_tokens=4000):
    """
    history: [{"role":"user","content":"..."}, {"role":"assistant","content":"..."}, ...]
    max_rounds: 保留最近几轮（1轮=user+assistant）
    max_tokens: 粗略 token 上限（按字符数/4估算）
    """
    if not history:
        return []
    
    # 1. 先按轮数截断：只留最后 max_rounds*2 条消息
    max_msgs = max_rounds * 2
    if len(history) > max_msgs:
        history = history[-max_msgs:]
    
    # 2. 再按 token 数截断（从最旧的开始丢）
    # 简单估算：1 token ≈ 4 个字符（中英文混合粗略估计）
    def token_count(text):
        return len(text) // 4
    
    total_tokens = sum(token_count(m.get("content", "")) for m in history)
    while total_tokens > max_tokens and len(history) >= 2:
        # 丢掉最旧的一轮（2条消息）
        history = history[2:]
        total_tokens = sum(token_count(m.get("content", "")) for m in history)
    
    return history

# ---------- 4) 拼 prompt ----------
def build_messages(question,hits,history=None):
  chunks_text = "\n\n".join(
      f"[片段 {i + 1}]\n来源: {h['source']}\n{h['text']}"
      for i, h in enumerate(hits)
  )
  user_content = f"【笔记片段】\n{chunks_text}\n\n【问题】\n{question}"

  messages = [{"role": "system", "content": SYSTEM_RULES}]
  if history:
          messages.extend(history)
      
      # 最后加上当前问题（带上下文）
  messages.append({"role": "user", "content": user_content})
  return messages
  

# ---------- 5) 校验：不信任模型输出 ----------

def verify(answer,hits):
  valid={s["source"].strip() for s in hits}
  cited=[s.strip() for s in re.findall(r"\[来源[:：]\s*([^\]]+)\]",answer)]
  if ABSTAIN in answer:
    return {"ok":len(answer)<30,"abstain":True,"cited":[],
           "notes":"正确拒答" if len(answer)<30 else "拒答了但夹带多余内容" 
    }
  if not cited:
    return{"ok":False,"abstain":False,"cited":[],
           "notes":"回答缺少 [来源: ...] 标注，判为不合格"
    }
  bogus=[s for s in cited if s not in valid]
  return{
    "ok":not bogus,"abstain":False,"cited":cited,
    "notes":"来源全部命中召回集" if not bogus else f"模型编造了路径：{bogus}"
  }

# ---------- 6) 主链路 ----------
def ask(col,question):
  hits = retrieve(col,question)
  print(f"[3/4] 召回 {len(hits)} 个片段：{[h['source'] for h in hits]}")
  if not hits:
    return {"answer": ABSTAIN, "sources": [],
        "check": {"ok": True, "abstain": True, "cited": [], "notes": "无召回片段，直接拒答"}}
  r = requests.post(
    f"{BASE_URL.rstrip('/')}/chat/completions",
    headers={
      "Authorization":f"Bearer {API_KEY}",
      "Content-Type":"application/json"
    },
    json={
      "model":MODEL,
      "messages":build_messages(question,hits),
      "temperature":0.2
    },
    timeout=30,
  )
  print("上游状态码：",r.status_code)
  if r.status_code !=200:
    print("报错原文：",r.text[:500]),
    r.raise_for_status()
  answer=r.json()["choices"][0]["message"]["content"].strip()
  return {"answer": answer, "sources": [h["source"] for h in hits], "check": verify(answer, hits)}



# ---------- 7) 流式主链路（新增） ----------
def ask_stream(col, question,history=None):
    """
    流式生成器：逐步产出字典事件,支持历史消息
    事件类型：
      - {"type": "sources", "sources": [...]}        # 检索到的来源列表
      - {"type": "token", "content": "..."}          # 模型生成的一个文本片段
      - {"type": "check", "check": {...}}            # 校验结果
      - {"type": "error", "detail": "..."}           # 错误信息
    """

    history = history or []
    # 裁剪历史
    history = trim_history(history, max_rounds=5, max_tokens=4000)

    # 1. 检索（同步，和原来一样）
    hits = retrieve(col, question)
    print(f"[3/4] 召回 {len(hits)} 个片段：{[h['source'] for h in hits]}")
    sources = [h["source"] for h in hits]
    
    # 先告诉前端召回了哪些来源
    yield {"type": "sources", "sources": sources}
    
    # 无召回直接拒答
    if not hits:
        answer = ABSTAIN
        check = {"ok": True, "abstain": True, "cited": [], "notes": "无召回片段，直接拒答"}
        yield {"type": "token", "content": answer}
        yield {"type": "check", "check": check}
         # 多轮：把当前问答也返回给前端存历史
        yield {"type": "history", "role": "user", "content": question}
        yield {"type": "history", "role": "assistant", "content": answer}
        return
    
    # 2. 拼 prompt
    messages = build_messages(question, hits,history)
    
    # 3. 流式调用 DeepSeek / OpenAI 兼容接口
    try:
        response = requests.post(
            f"{BASE_URL.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": MODEL,
                "messages": messages,
                "temperature": 0.2,
                "stream": True          # ← 关键：开启流式
            },
            timeout=30,
            stream=True                # ← requests 的流式读取
        )
        print("上游状态码：", response.status_code)
        if response.status_code != 200:
            error_text = response.text[:500]
            print("报错原文：", error_text)
            yield {"type": "error", "detail": f"上游错误 {response.status_code}: {error_text}"}
            return
        
        # 4. 逐块读取并 yield
        full_answer = ""
        for line in response.iter_lines():
            if not line:
                continue
            # line 是 bytes，解码
            line_str = line.decode("utf-8")
            # SSE 格式：data: {...}
            if line_str.startswith("data: "):
                data_str = line_str[6:]
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                    delta = chunk["choices"][0]["delta"]
                    if "content" in delta and delta["content"]:
                        content = delta["content"]
                        full_answer += content
                        yield {"type": "token", "content": content}
                except (json.JSONDecodeError, KeyError, IndexError):
                    # 忽略解析失败的块（比如心跳）
                    continue
        
        # 5. 完整答案收集完毕，做校验
        check = verify(full_answer, hits)
        yield {"type": "check", "check": check}
        # 返回完整的对话给前端
        yield {"type": "history", "role": "user", "content": question}
        yield {"type": "history", "role": "assistant", "content": full_answer}
    except requests.exceptions.RequestException as e:
        yield {"type": "error", "detail": f"请求异常: {str(e)}"}
    except Exception as e:
        yield {"type": "error", "detail": f"未知错误: {str(e)}"}

# ----------main-------------
def main():
  q = sys.argv[1] if len(sys.argv)>1 else "我的笔记里关于rag记了什么"
  col = init_db(rebuild=True)
  result=ask(col,q)
  print("\n原文：",result["answer"])
  print("\n来源：",result["sources"])
  print("\n校验：",result["check"])

if __name__ == "__main__":
  main()