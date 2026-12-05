import os, json
from pathlib import Path #引入路径工具，作用是把路径变为对象然后调用对象方法来对文件进行处理

VAULT = Path(os.getenv("OBSIDIAN_VAULT", "./notes"))   # 指向笔记目录
OUT = Path("chunks.jsonl")

def chunk_file(p: Path):
    lines = p.read_text(encoding="utf-8").splitlines()
    chunks, title, buf = [], "（开头）", []
    for line in lines:
        if line.startswith("#"):                       # 遇到标题就切一段
            if buf:
                chunks.append({"title": title, "text": "\n".join(buf).strip(), "source": str(p)})
            title, buf = line.lstrip("# ").strip(), []
        else:
            buf.append(line)
    if buf:
        chunks.append({"title": title, "text": "\n".join(buf).strip(), "source": str(p)})
    return [c for c in chunks if len(c["text"]) >= 20]  # 丢掉过短的空片段

def main():
    files = list(VAULT.rglob("*.md"))
    print("找到笔记:", len(files))
    n = 0
    with OUT.open("w", encoding="utf-8") as f:
        for p in files:
            for c in chunk_file(p):
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
                n += 1
    print("切片数:", n)

if __name__ == "__main__":
    main()