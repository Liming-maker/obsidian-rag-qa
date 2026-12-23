# obsidian-rag-qa

个人 Obsidian 笔记库 RAG 问答（进行中 · W4）

## 当前进度
- W1：环境与第一次大模型 API 调用 ✅
- W2: 把自己的 Obsidian 笔记喂进去，问一个笔记里的问题，能答出来并给出处。✅
- W3: 一张带数字的评测对比表。✅

## 环境与运行（本机）
- Python 3.10+，`pip install -r requirements.txt`
- 配置环境变量：`DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL`,使用的时候需要.env + load_dotenv()
- 命令行版：`python rag_full.py "问题"`
- 界面板：`uvicorn app:app --reload`后访问http://127.0.0.1:8000/

## Docker 一键启动

前置条件：Docker Desktop（Windows/macOS）或 Docker Engine + Compose v2。

1. 更改 `.env.example` 为 `.env`，填入 `DEEPSEEK_API_KEY`。
2. Windows 双击 `start.bat`；macOS/Linux 运行 `bash start.sh`。
   （等价命令：`docker compose up -d --build`）
3. 打开 <http://localhost:8000>。

脚本会自动检查 Docker daemon 与密钥、构建镜像、启动容器、等待 `/health` 通过后打开浏览器。

### 容器化相关文件
| 文件 | 作用 |
| --- | --- |
| `Dockerfile` | `python:3.12-slim` + 精简依赖 + 非 root 运行 + 内置 ONNX embedding 模型 + HEALTHCHECK |
| `docker-compose.yml` | 端口映射、环境变量注入、`notes` 只读挂载、`chroma-data` 卷持久化 |
| `requirements.docker.txt` | 仅运行所需的 5 个直接依赖 |
| `.dockerignore` | 排除 `.env`（密钥）、`venv/`（423MB）、`chroma_db/`、`__pycache__` |
| `.cache/chroma/` | 本地预置的 ONNX 模型（约 88MB，不进 git），使构建无需联网下载模型 |
| `start.bat` / `start.sh` | 一键启动脚本 |

### 设计要点
- **不直接使用 `requirements.txt`**：它是 Windows 上 `pip freeze` 的全量快照，含 `pywin32==311`、`pythonnet==3.0.5`、`pywebview` 等仅 Windows 可安装的包，在 Linux 镜像里会安装失败。容器用 `requirements.docker.txt`，间接依赖由 pip 解析。
- **密钥不进镜像**：`.env` 被 `.dockerignore` 排除；Compose 从宿主机 `.env` 插值，只把 3 个 `DEEPSEEK_*` 变量注入容器。
- **embedding 模型离线可用**：ChromaDB 默认用 `all-MiniLM-L6-v2` ONNX 模型，首次调用会从 S3 下载约 83MB。构建阶段已把 `.cache/chroma/onnx_models/` 复制进镜像并预热，运行时不再联网。全新 clone（无该缓存）会回退到构建时联网下载。
- **路径可配置**：`OBSIDIAN_NOTES` / `CHUNK_FILE` / `CHROMA_DB_PATH` 三个环境变量控制数据位置，代码默认以自身目录为基准，不再依赖启动时的 cwd。

### 常用操作
```bash
docker compose logs -f                          # 看日志
docker compose down                             # 停止（保留向量库卷）
REBUILD_INDEX=true docker compose up -d         # 笔记更新后重建索引
NOTES_DIR=/path/to/notes docker compose up -d   # 换笔记目录
docker compose down -v                          # 连向量库一起删除（下次启动重建）
```
`PORT` 可在 `.env` 中修改以更换宿主机端口。健康端点：`GET /health`。

### 故障排查（国内网络）
| 现象 | 根因 | 处理 |
| --- | --- | --- |
| `ERROR resolve image config for docker-image://docker.io/docker/dockerfile:1`，随后 `Head https://registry-1.docker.io/...` 超时 | Dockerfile 顶部的 `# syntax=docker/dockerfile:1` 让 BuildKit 去 Docker Hub 拉取外部 frontend 镜像 | 已移除该指令，改用 BuildKit 内置 frontend。本文件不含需要外部 frontend 的语法，不要再加回去 |
| `FROM python:3.12-slim` 拉取超时 | Docker Hub 直连不通且未配 registry-mirrors | 在 `.env` 设置 `BASE_IMAGE=hub.rat.dev/library/python:3.12-slim`（已作为默认值写入 `.env.example`）；也可在 Docker Desktop → Settings → Docker Engine 配置 `registry-mirrors` 后重启 |
| `AttributeError: 'tokenizers.Tokenizer' object has no attribute 'enable_truncation'` | chromadb 1.5.9 只声明 `tokenizers>=0.13.2`，pip 装到的新版 tokenizers 移除了该 API | 已在 `requirements.docker.txt` 钉死 `tokenizers==0.23.3`（连同 `onnxruntime==1.32.0`、`numpy==2.5.5`），与本机已验证组合一致 |
| 脚本提示 "Docker 未运行" | Docker Desktop / daemon 未就绪 | 启动 Docker Desktop，等托盘图标稳定后再运行 |

`BASE_IMAGE` 是 `docker compose build` 的构建参数：网络通畅或已配置加速器时，改回 `python:3.12-slim` 即可；若本地已有该镜像，BuildKit 不会重新拉取。

## 目录
- `hello_llm.py` 第一次 API 调用
- `structured_output.py` 结构化输出示例
- `rag_full.py`完整rag流程
- `app.py`前后端联调
- `static/`前端页面文件
- `evaluate.py`测试文件
- `eval_set.jsonl`评测集
- `eval_report.md`评测结果对比
