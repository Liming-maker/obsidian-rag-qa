import os,json,requests
from dotenv import load_dotenv
load_dotenv()

SYSTEM = """给我返回一个纯json答案，格式如下：
{"answer": "一句话回答", "confidence": 0到1的小数, "source": "来源或 none"}"""
BASE_URL=os.getenv("DEEPSEEK_BASE_URL")
LLM_API=os.getenv("DEEPSEEK_API_KEY")
MODEL=os.getenv("DEEPSEEK_MODEL")


r = requests.post(
  f"{BASE_URL.rstrip("/")}/chat/completions",
  headers={"Authorization":f"Bearer {LLM_API}",
           "Content-Type":"application/json"
  },
  json={
    "model":MODEL,
    "messages":[{"role":"system","content":SYSTEM},
                {"role":"user","content":"用一句话解释rag"}],
    "temperature":0.2,
  },
  timeout=30
)

raw = r.json()["choices"][0]["message"]["content"]


try:
  data = json.loads(raw)
  answer = data["answer"]
  print("answer:",data["answer"],"| confidence:",data["confidence"])
  if len(answer) > 30:
    print("⚠ 模型没遵守长度约束，需要后处理或重试")   # 校验比提示词更可靠
except json.JSONDecodeError:
  print("模型没按照json返回，查看原文：",raw)




