import json
import rag_full

col =None

def search_notes(query):
    if col is None:
        raise RuntimeError("向量库尚未绑定，请先启动 app.py")
    return rag_full.retrieve(col, query)


def append_note(content):
    path = rag_full.NOTES_DIR / "function_calling.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write("\n\n" + content.strip() + "\n")
    return {"ok": True, "path": str(path)}

if __name__ == "__main__":
  hits = search_notes("RAG")
  print(json.dumps(hits, ensure_ascii=False, indent=2))


