import json
import rag_full

col = rag_full.init_db(rebuild=False)

def search_notes(query):
    return rag_full.retrieve(col, query)


def append_note(content):
    path = rag_full.NOTES_DIR / "function_calling.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write("\n\n" + content.strip() + "\n")
    return {"ok": True, "path": str(path)}

if __name__ == "__&#8203;main__":
  hits = search_notes("RAG")
  print(json.dumps(hits, ensure_ascii=False, indent=2))


