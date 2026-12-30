import json, requests, rag_full
from native_tools import search_notes, append_note

TOOLS = [
    {"type": "function", "function": {"name": "search_notes", "description": "搜索 Obsidian 笔记；用户要查笔记时必须调用", "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "检索问题"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "append_note", "description": "向 function_calling.md 追加笔记；用户明确要求记录或追加笔记时调用", "parameters": {"type": "object", "properties": {"content": {"type": "string", "description": "追加的 Markdown 内容"}}, "required": ["content"]}}}
]
TOOL_MAP = {"search_notes": search_notes, "append_note": append_note}

def call_model(messages):  #call_model意味调用大模型,由于会多次调用大模型所以专门建一个函数
    r = requests.post(f"{rag_full.BASE_URL.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {rag_full.API_KEY}"},
        json={"model": rag_full.MODEL, "messages": messages, "tools": TOOLS, "tool_choice": "auto"}, timeout=30)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]

def ask_agent(question, history=None):
  messages = rag_full.trim_history(history or []) + [{"role": "user", "content": question}]
  message = call_model(messages)
  if not message.get("tool_calls"): #根据大模型回答判断是否需要调用工具
    return {"answer": message.get("content") or "", "sources": []}
  call = message["tool_calls"][0]   #拿出大模型给的回答里面的工具调用部分的答案
  args = json.loads(call["function"]["arguments"]) #拿出参数
  result = TOOL_MAP[call["function"]["name"]](**args)  #匹配对应的函数工具执行并拿回结果
  print("[工具执行结果]", json.dumps(result, ensure_ascii=False, indent=2))
  messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": message["tool_calls"]})
  messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)}) #回填结果到历史对话
  print("[完整回填 messages]", json.dumps(messages, ensure_ascii=False, indent=2))
  final = call_model(messages)  #带着工具调用的结果重新调用大模型给出回答
  print("[第二次响应]", json.dumps(final, ensure_ascii=False, indent=2))
  return {"answer": final.get("content") or "", "sources": [h["source"] for h in result] if call["function"]["name"] == "search_notes" else []}

