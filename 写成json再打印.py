import json

data = [
    {"q": "问题1", "a": "答案1"},
    {"q": "问题2", "a": "答案2"}
]

with open("data.json","w",encoding="utf-8") as f:
  json.dump(data,f,ensure_ascii=False,indent=2)

with open("data.json","r",encoding="utf-8") as f:
  loaded =json.load(f)

print(loaded)