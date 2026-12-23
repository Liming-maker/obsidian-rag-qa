@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ==========================================
echo   obsidian-rag-qa  一键启动 (Docker)
echo ==========================================

echo [1/4] 检查 Docker Desktop / daemon ...
docker info >nul 2>&1
if errorlevel 1 (
  echo [错误] Docker 未运行。请先启动 Docker Desktop，等右下角鲸鱼图标稳定后再运行本脚本。
  pause
  exit /b 1
)

echo [2/4] 检查 .env ...
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo [提示] 已从 .env.example 生成 .env，请填入 DEEPSEEK_API_KEY 后重新双击本脚本。
  notepad .env
  exit /b 1
)
findstr /B /C:"DEEPSEEK_API_KEY=sk-" .env >nul 2>&1
if errorlevel 1 goto NEEDKEY
findstr /C:"在这里填" .env >nul 2>&1
if not errorlevel 1 goto NEEDKEY

if not exist "notes" mkdir notes
for /f "tokens=2 delims==" %%a in ('findstr /B /C:"PORT=" .env 2^>nul') do set "PORT=%%a"
if not defined PORT set "PORT=8000"

echo [3/4] 构建镜像并启动容器（首次约需数分钟）...
docker compose up -d --build
if errorlevel 1 (
  echo [错误] 启动失败，请查看上方报错。
  pause
  exit /b 1
)

echo [4/4] 等待服务健康 ...
set /a TRIES=0
:WAIT
set "HS="
for /f "delims=" %%s in ('docker inspect --format "{{.State.Health.Status}}" obsidian-rag-qa 2^>nul') do set "HS=%%s"
if "!HS!"=="healthy" goto READY
set /a TRIES+=1
if !TRIES! GEQ 100 (
  echo [错误] 健康检查超时，最近日志：
  docker compose logs --tail=60
  pause
  exit /b 1
)
timeout /t 3 /nobreak >nul
goto WAIT

:READY
echo.
echo 启动完成：http://localhost:%PORT%
echo 查看日志：docker compose logs -f
echo 停止服务：docker compose down
echo 笔记更新后重建索引：set REBUILD_INDEX=true ^&^& docker compose up -d
echo.
start "" "http://localhost:%PORT%"
docker compose logs --tail=20
pause
exit /b 0

:NEEDKEY
echo [错误] .env 中缺少有效的 DEEPSEEK_API_KEY，请填入后重新双击本脚本。
notepad .env
exit /b 1
