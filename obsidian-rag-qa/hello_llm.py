import os
import requests
import sys

# 引入虚拟环境里的环境变量
from dotenv import load_dotenv
load_dotenv()

API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL")
MODEL = os.getenv("DEEPSEEK_MODEL","deepseek-chat")

def ask(question:str) ->str:
  resp = requests.post(
    f"{BASE_URL.rstrip('/')}/chat/completions",
    headers={
      "Authorization":f"Bearer {API_KEY}",
      "Content-Type":"application/json",
    },
    json={
      "model":MODEL,
      "messages":[
        {"role":"system","content":"回答不超过 15 个汉字，超出即失败"},
        {"role":"user","content":question}
      ],
      "temperature":0.3,
    },
    timeout=30,
  )

  print("状态码：",resp.status_code)
  if resp.status_code!=200:
    print("返回原文：",resp.text[:500])
    resp.raise_for_status()
  return resp.json()["choices"][0]["message"]["content"]

if __name__ == "__main__":
  q = sys.argv[1] if len(sys.argv) > 1 else "一句话解释RAG"
  print("问题：",q)
  print("回答：",ask(q))



