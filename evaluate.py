# evaluate.py：一次建库 + 循环评测，输出可判定的指标
import sys
import json
from pathlib import Path
import rag_full

EVAL = Path("eval_set.jsonl")

def run(label, col, rows):
    hit = rel = abstain_ok = 0
    bad = []
    for r in rows:
        out = rag_full.ask(col, r["question"])
        answer, sources, check = out["answer"], out["sources"], out["check"]
        # 兼容两种字段名（你改过 abstain/notes，旧分支是 abstained/note）
        abstained = check.get("abstain", check.get("abstained", False))
        exp = r["expected_source"]
        is_abstain_case = exp in ("", None, "none")

        h = True if is_abstain_case else any(exp in s for s in sources)
        kws = r.get("expected_keywords", [])
        a = True if (is_abstain_case or not kws) else all(k in answer for k in kws)
        ab = (abstained == is_abstain_case)

        hit += h; rel += a; abstain_ok += ab
        if not (h and a and ab):
            bad.append({"id": r["id"], "q": r["question"], "answer": answer[:120],
                        "hit": h, "rel": a, "abstain_ok": ab, "sources": sources})
    n = len(rows)
    return {"label": label, "n": n,
            "召回命中率": round(hit / n, 3),
            "答案相关性": round(rel / n, 3),
            "拒答正确率": round(abstain_ok / n, 3)}, bad

if __name__ == "__main__":
    label = sys.argv[1] if len(sys.argv) > 1 else "基线"
    rebuild = "--rebuild" in sys.argv
    rows = [json.loads(l) for l in EVAL.read_text(encoding="utf-8").splitlines() if l.strip()]
    col = rag_full.init_db(rebuild=rebuild)     # 只建一次，别放进循环
    metrics, bad = run(label, col, rows)
    Path(f"eval_{label}.json").write_text(
        json.dumps({"metrics": metrics, "badcases": bad}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print("指标:", metrics)
    print("失败样本数:", len(bad))