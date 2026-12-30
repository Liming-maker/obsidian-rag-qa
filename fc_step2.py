from native_tools import search_notes,append_note
import json, requests
import rag_full

tools = [
    {"type": "function", "function": {"name": "search_notes", "description": "搜索 Obsidian 笔记；用户要查笔记时必须调用", "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "append_note", "description": "向 function_calling.md 追加笔记；用户明确要求记录或追加笔记时调用", "parameters": {"type": "object", "properties": {"content": {"type": "string", "description": "要追加的 Markdown 内容"}}, "required": ["content"]}}}
]

messages = [{"role": "user", "content": "1 + 1 等于几？只回答数字。"}]
payload = {"model": rag_full.MODEL, "messages": messages, "tools": tools, "tool_choice": "auto"}
r = requests.post(
    f"{rag_full.BASE_URL.rstrip('/')}/chat/completions",
    headers={"Authorization": f"Bearer {rag_full.API_KEY}"},
    json=payload, timeout=30
)
r.raise_for_status()
message = r.json()["choices"][0]["message"]

print(json.dumps(message, ensure_ascii=False, indent=2)) #检查模型有没有不调用工具的能力
if not message.get("tool_calls"):
    print("\n[模型决定不调用工具]")
    print(message.get("content"))
    raise SystemExit

call = message["tool_calls"][0]
args = json.loads(call["function"]["arguments"])
print("\n[模型生成的参数]", args)

tool_map = {"search_notes": search_notes, "append_note": append_note}  #这一步是自己写的工具列表，接下来要取出模型的判断来选择对应的工具执行,注意值的写法不带括号，并未在此处调用
result = tool_map[call["function"]["name"]](**args)

print("\n[工具执行结果]", json.dumps(result, ensure_ascii=False, indent=2))
messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": message["tool_calls"]})
messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)})
print("\n[完整回填 messages]")
print(json.dumps(messages, ensure_ascii=False, indent=2))


