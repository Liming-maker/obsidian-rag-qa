import json
import requests, rag_full

def call_model():
    r = requests.post(f"{rag_full.BASE_URL.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {rag_full.API_KEY}"},
        json={"model": rag_full.MODEL, "temperature": 0,
              "messages": [{"role": "user", "content": '只输出 {"answer":"你叫小闯关","sources":[]}，不要 Markdown'}]},
        timeout=30)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]

# print(call_model())


def validate_answer(text):
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("顶层必须是对象")
    if not isinstance(data.get("answer"), str) or not data["answer"].strip():
        raise ValueError("answer 必须是非空字符串")
    if not isinstance(data.get("sources"), list):
        raise ValueError("sources 必须是数组")
    return data

# attempts = [
#     '{"answer":"缺少 sources"}',
#     '{"answer":"你叫小闯关","sources":[]}'
# ]
# result = None
def write_log(event):
    with open("execution.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

# for index, text in enumerate(attempts, start=1):
#     try:
#         result = validate_answer(text)
#         write_log({"attempt": index, "ok": True, "result": result})
#         print(f"第 {index} 次成功：", result)
#         break
#     except (json.JSONDecodeError, ValueError) as e:
#         write_log({"attempt": index, "ok": False, "error": str(e)})
#         print(f"第 {index} 次失败：{e}")
# if result is None:
#     print("全部尝试失败")


result = None
for index in range(1, 3):
    try:
        text = call_model()
        result = validate_answer(text)
        write_log({"attempt": index, "ok": True, "result": result})
        print(f"第 {index} 次成功：", result)
        break
    except (requests.RequestException, json.JSONDecodeError, ValueError) as e:
        write_log({"attempt": index, "ok": False, "error": str(e)})
        print(f"第 {index} 次失败：{e}")
if result is None:
    print("两次都失败")
