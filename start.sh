#!/usr/bin/env bash
# macOS / Linux 一键启动
set -euo pipefail
cd "$(dirname "$0")"

echo "=========================================="
echo "  obsidian-rag-qa  一键启动 (Docker)"
echo "=========================================="

echo "[1/4] 检查 Docker daemon ..."
if ! docker info >/dev/null 2>&1; then
  echo "[错误] Docker 未运行，请先启动 Docker Desktop / dockerd。"
  exit 1
fi

echo "[2/4] 检查 .env ..."
if [ ! -f .env ]; then
  cp .env.example .env
  echo "[提示] 已生成 .env，请填入 DEEPSEEK_API_KEY 后重新运行：$EDITOR .env"
  exit 1
fi
if ! grep -q '^DEEPSEEK_API_KEY=sk-' .env || grep -q '在这里填' .env; then
  echo "[错误] .env 中缺少有效的 DEEPSEEK_API_KEY。"
  exit 1
fi
PORT="$(grep -E '^PORT=' .env | cut -d= -f2 || true)"
PORT="${PORT:-8000}"

echo "[3/4] 构建镜像并启动容器（首次约需数分钟）..."
docker compose up -d --build

echo "[4/4] 等待服务健康 ..."
for i in $(seq 1 100); do
  status="$(docker inspect --format '{{.State.Health.Status}}' obsidian-rag-qa 2>/dev/null || true)"
  [ "$status" = "healthy" ] && break
  if [ "$i" -eq 100 ]; then
    echo "[错误] 健康检查超时，最近日志："
    docker compose logs --tail=60
    exit 1
  fi
  sleep 3
done

echo
echo "启动完成：http://localhost:${PORT}"
echo "查看日志：docker compose logs -f"
echo "停止服务：docker compose down"
echo "笔记更新后重建索引：REBUILD_INDEX=true docker compose up -d"
echo
if command -v open >/dev/null 2>&1; then open "http://localhost:${PORT}"; 
elif command -v xdg-open >/dev/null 2>&1; then xdg-open "http://localhost:${PORT}"; fi
docker compose logs --tail=20
