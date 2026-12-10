import os
import requests
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel

load_dotenv()

app = FastAPI()

class AskReq(BaseModel):
  question:str

@app.get("/health")
def health():
  return {"status":"ok"}

@app.post("/ask")
def ask(req:AskReq):
  r = requests.post(
    f"{os.getenv('DEEPSEEK_BASE_URL').rstrip("/")}/chat/completions",
    headers={
      "Authorization":f"Bearer {os.getenv('DEEPSEEK_API_KEY')}",
      "Content-Type":"application/json"
    },
    json={
      "model":os.getenv("DEEPSEEK_MODEL"),
      "messages":[
        {"role":"user","content":req.question}
      ],
      "temperature":0.3
    },
    timeout=30
  )

  print("上游状态码",r.status_code)

  if r.status_code!=200:
    print("原文：",r.text[:500])
    r.raise_for_status()
  return {"answer":r.json()["choices"][0]["message"]["content"],"source":[]}