import os,json,requests
from dotenv import load_dotenv
load_dotenv()

SYSTEM = """先输出一句“好的，这是结果：”，然后再返回JSON对象。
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
  print("answer:",data["answer"],"| confidence:",data["confidence"])
except json.JSONDecodeError:
  print("模型没按照json返回，查看原文：",raw)

