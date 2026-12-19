# obsidian-rag-qa

个人 Obsidian 笔记库 RAG 问答（进行中 · W4）

## 当前进度
- W1：环境与第一次大模型 API 调用 ✅
- W2: 把自己的 Obsidian 笔记喂进去，问一个笔记里的问题，能答出来并给出处。✅
- W3: 一张带数字的评测对比表。✅

## 环境与运行
- Python 3.10+，`pip install -r requirements.txt`
- 配置环境变量：`DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL`,使用的时候需要.env + load_dotenv()
- `python hello_llm.py "用一句话解释 RAG"`
- 命令行版：`python rag_full.py "问题"`
- 界面板：`uvicorn app:app --reload`后访问http://127.0.0.1:8000/

## 目录
- `hello_llm.py` 第一次 API 调用
- `structured_output.py` 结构化输出示例
- `rag_full.py`完整rag流程
- `app.py`前后端联调
- `static/`前端页面文件
- `evaluate.py`测试文件
- `eval_set.jsonl`评测集
- `eval_report.md`评测结果对比
