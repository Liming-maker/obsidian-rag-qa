# obsidian-rag-qa：FastAPI + ChromaDB，镜像自带 ONNX embedding 模型，运行时不依赖外网下载模型
# 不要加 "# syntax=docker/dockerfile:1"：它会让 BuildKit 去 Docker Hub 拉取
# docker/dockerfile:1 前端镜像，国内直连会超时。本文件只用内置前端支持的语法。
# BASE_IMAGE 可用 docker compose 的 BASE_IMAGE 变量覆盖：
# 国内直连 Docker Hub 超时时，设为 hub.rat.dev/library/python:3.12-slim 等加速源
ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/appuser \
    OBSIDIAN_NOTES=/app/notes \
    CHROMA_DB_PATH=/app/data/chroma_db \
    CHUNK_FILE=/app/data/chunks.jsonl \
    REBUILD_INDEX=false

WORKDIR /app

# 1) 依赖单独成层：改代码时无需重装 1GB 级依赖
COPY requirements.docker.txt /app/requirements.docker.txt
RUN pip install --no-cache-dir -r /app/requirements.docker.txt

# 2) 源码、静态资源、笔记、切片文件
COPY . /app/

# 3) 非 root 运行（直接用数字 UID，不依赖 slim 镜像里是否有 useradd）
#    把离线模型放进 HOME 的 Chroma 缓存目录；若无缓存，下一步预热会自动从官方 S3 下载
RUN mkdir -p /app/data /home/appuser/.cache/chroma/onnx_models \
 && if [ -d /app/.cache/chroma/onnx_models ]; then \
      cp -r /app/.cache/chroma/onnx_models/. /home/appuser/.cache/chroma/onnx_models/; \
    fi \
 && chown -R 10001:10001 /app /home/appuser \
 && chmod 0777 /app/data

USER 10001:10001

# 4) 预热 embedding：确认六个 ONNX 文件齐全（不齐则联网下载），避免首次提问时才下载
RUN python -c "from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2; v = ONNXMiniLM_L6_V2()(['warmup']); print('ONNX embedding ready, dim =', len(v[0]))" \
 && rm -rf /app/.cache

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=90s --retries=24 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
