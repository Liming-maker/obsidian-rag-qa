import chromadb
from pathlib import Path
import json

client = chromadb.PersistentClient(path="./chroma_db")

try:
    client.delete_collection("notes")
except ValueError:
    pass
#先清空集合以规避重复运行代码产生的id不更新问题
col=client.get_or_create_collection("notes")

rows=[json.loads(l) for l in Path("chunks.jsonl").read_text(encoding="utf-8").splitlines()]
col.add(
  ids=[str(i) for i in range(len(rows))],
  documents=[r["text"]for r in rows],  #documents是切片文本
  metadatas=[{"source":r["source"],"title":r["title"]}for r in rows]  #metadatas元数据是source来源和title大标题
)
print("已入库切片：",col.count())

res=col.query(query_texts=["我的笔记里关于rag记了什么","我的笔记里关于找工作都有哪些内容"],n_results=3)

for doc,meta in zip(res["documents"][1],res["metadatas"][1]): #这里是0的原因是因为query可以传好多组问题，是按照序号排列的，所以需要加个0表示回答的第一个问题
  print(meta["source"],"|",doc[:80])