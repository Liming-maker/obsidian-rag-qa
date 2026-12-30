import rag_full, native_tools
from agent import ask_agent
native_tools.col = rag_full.init_db(rebuild=False)
print(ask_agent("请搜索我的笔记：RAG"))
