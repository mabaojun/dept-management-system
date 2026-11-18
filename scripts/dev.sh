#!/usr/bin/env bash
# =============================================================================
# 本地开发环境管理（DSH / 终端通用）
#   backend  : FastAPI + uvicorn  http://127.0.0.1:9000
#   frontend : Vite dev server   http://127.0.0.1:5174（/api 代理到 9000）
#
# 用法：
#   ./scripts/dev.sh start [all|backend|frontend]   # 启动（默认 all，等待就绪）
#   ./scripts/dev.sh stop  [all|backend|frontend]   # 停止（只杀本脚本拉起的进程）
#   ./scripts/dev.sh restart [all|backend|frontend]
#   ./scripts/dev.sh status                         # 进程 + 端口 + 健康检查
#   ./scripts/dev.sh logs [backend|frontend] [-f]   # 查看日志（默认最近 100 行）
#   ./scripts/dev.sh verify                         # 健康检查 + 管理员登录 + 首页可达
#   ./scripts/dev.sh doctor                         # 检查本机依赖与环境
#   ./scripts/dev.sh clean                          # 停止并清理 .dev/ 日志
#
# 约定：
#   - 端口固定为 9000 / 5174（宿主机 8000、5173 已被其他服务占用，勿改）
#   - 数据库默认 backend/dev.db（SQLite），首次启动自动建表 + 种子管理员
#   - 运行时文件放 .dev/（pid、日志），已被 .gitignore 忽略
#   - 本地默认没有 backend/.env（AI 走 Mock）；需要真实 AI 时见 docs/开发环境.md
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEV_DIR="$ROOT/.dev"
LOG_DIR="$DEV_DIR/logs"
PID_DIR="$DEV_DIR/pids"
BACKEND_PORT="${BACKEND_PORT:-9000}"
FRONTEND_PORT="${FRONTEND_PORT:-5174}"
HOST="127.0.0.1"
BACKEND_URL="http://$HOST:$BACKEND_PORT"
FRONTEND_URL="http://$HOST:$FRONTEND_PORT"

mkdir -p "$LOG_DIR" "$PID_DIR"

die() { printf '错误：%s\n' "$*" >&2; exit 1; }
info() { printf '%s\n' "$*"; }

port_pid() { lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null | head -n 1 || true; }

pid_alive() {
  local pid="$1"
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

# 进程命令名（ps 在沙箱内可能被禁，用 lsof；失败时返回空）
proc_name() {
  local pid="$1"
  lsof -p "$pid" -F c 2>/dev/null | awk '/^c/{sub(/^c/,""); print; exit}' || true
}

# 只杀本脚本记录、且仍持有对应端口的进程，避免误杀复用了 PID 的其他进程
stop_pidfile() {
  local name="$1" pidfile="$DEV_DIR/pids/$1.pid" pid="" cmd="" port="" want=""
  [ -f "$pidfile" ] || { info "${name}：无 pid 文件，跳过"; return 0; }
  pid="$(cat "$pidfile" 2>/dev/null || true)"
  if ! pid_alive "$pid"; then
    rm -f "$pidfile"
    info "${name}：进程不存在，清理 pid 文件"
    return 0
  fi
  case "$name" in
    backend)  port="$BACKEND_PORT";  want="python" ;;
    frontend) port="$FRONTEND_PORT"; want="node" ;;
  esac
  if [ "$(port_pid "$port")" != "$pid" ]; then
    info "${name}：PID $pid 未持有端口 $port（可能已退出或被复用），跳过并清理 pid 文件"
    rm -f "$pidfile"
    return 0
  fi
  cmd="$(proc_name "$pid")"
  [[ "$cmd" == *"$want"* ]] || { info "${name}：PID $pid 命令不是 $want（${cmd}），跳过"; return 0; }
  info "${name}：停止进程 $pid"
  kill "$pid" 2>/dev/null || true
  for _ in $(seq 1 30); do pid_alive "$pid" || break; sleep 0.2; done
  pid_alive "$pid" && { info "${name}：优雅退出超时，强制停止"; kill -9 "$pid" 2>/dev/null || true; }
  rm -f "$pidfile"
}

wait_http() {
  local url="$1" seconds="${2:-40}" i
  for ((i = 0; i < seconds * 2; i++)); do
    if curl -fsS -m 1 -o /dev/null "$url" 2>/dev/null; then return 0; fi
    sleep 0.5
  done
  return 1
}

start_backend() {
  local pidfile="$DEV_DIR/pids/backend.pid" logfile="$DEV_DIR/logs/backend.log" py=""
  if [ -f "$pidfile" ] && pid_alive "$(cat "$pidfile")"; then
    if [ "$(port_pid "$BACKEND_PORT")" = "$(cat "$pidfile")" ]; then
      info "backend：已在运行（PID $(cat "$pidfile")）"
      return 0
    fi
    info "backend：pid 文件存在但未持有端口 $BACKEND_PORT，按残留处理"
  fi
  rm -f "$pidfile"
  if [ -x "$ROOT/backend/.venv/bin/python" ]; then
    py="$ROOT/backend/.venv/bin/python"
  else
    py="$(command -v python3 || true)"
    [ -n "$py" ] || die "找不到 python3，请先安装 Python 3.10+"
    info "警告：未找到 backend/.venv，使用系统 ${py}（依赖可能缺失）"
  fi
  "$py" -c 'import uvicorn, fastapi' 2>/dev/null || \
    die "缺少后端依赖，请执行：cd backend && $py -m pip install -r requirements.txt"
  : > "$logfile"
  (
    cd "$ROOT/backend"
    nohup "$py" -m uvicorn app.main:app --host "$HOST" --port "$BACKEND_PORT" >>"$logfile" 2>&1 &
    echo $! > "$pidfile"
  )
  info "backend：启动中（PID $(cat "$pidfile")，日志 .dev/logs/backend.log）"
  if wait_http "$BACKEND_URL/api/health" 40; then
    info "backend：就绪 $BACKEND_URL/api/health"
  else
    tail -n 30 "$logfile" >&2 || true
    die "backend 启动失败（端口 ${BACKEND_PORT}），请查看 .dev/logs/backend.log"
  fi
}

start_frontend() {
  local pidfile="$DEV_DIR/pids/frontend.pid" logfile="$DEV_DIR/logs/frontend.log"
  if [ -f "$pidfile" ] && pid_alive "$(cat "$pidfile")"; then
    if [ "$(port_pid "$FRONTEND_PORT")" = "$(cat "$pidfile")" ]; then
      info "frontend：已在运行（PID $(cat "$pidfile")）"
      return 0
    fi
    info "frontend：pid 文件存在但未持有端口 $FRONTEND_PORT，按残留处理"
  fi
  rm -f "$pidfile"
  command -v node >/dev/null || die "找不到 node，请先安装 Node.js 18+"
  [ -x "$ROOT/frontend/node_modules/.bin/vite" ] || \
    die "前端依赖未安装，请执行：cd frontend && npm install"
  : > "$logfile"
  (
    cd "$ROOT/frontend"
    nohup ./node_modules/.bin/vite --host "$HOST" --port "$FRONTEND_PORT" >>"$logfile" 2>&1 &
    echo $! > "$pidfile"
  )
  info "frontend：启动中（PID $(cat "$pidfile")，日志 .dev/logs/frontend.log）"
  if wait_http "$FRONTEND_URL/" 40; then
    info "frontend：就绪 $FRONTEND_URL/"
  else
    tail -n 30 "$logfile" >&2 || true
    die "frontend 启动失败（端口 ${FRONTEND_PORT}），请查看 .dev/logs/frontend.log"
  fi
}

cmd_start() {
  local target="${1:-all}"
  case "$target" in
    all) start_backend; start_frontend ;;
    backend) start_backend ;;
    frontend) start_frontend ;;
    *) die "未知目标：${target}（all|backend|frontend）" ;;
  esac
}

cmd_stop() {
  local target="${1:-all}"
  case "$target" in
    all) stop_pidfile frontend; stop_pidfile backend ;;
    backend) stop_pidfile backend ;;
    frontend) stop_pidfile frontend ;;
    *) die "未知目标：${target}（all|backend|frontend）" ;;
  esac
}

print_service() {
  local name="$1" port="$2" pidfile="$DEV_DIR/pids/$1.pid" pid="" state="未运行" listen="未监听"
  if [ -f "$pidfile" ]; then
    pid="$(cat "$pidfile" 2>/dev/null || true)"
    pid_alive "$pid" && state="运行中"
  fi
  [ -n "$(port_pid "$port")" ] && listen="监听中"
  printf '  %-9s PID %-7s %-6s 端口 %-5s %s\n' \
    "$name" "${pid:-—}" "$state" "$port" "$listen"
}

cmd_status() {
  info "本地开发环境（${ROOT}）"
  print_service backend "$BACKEND_PORT"
  print_service frontend "$FRONTEND_PORT"
  if curl -fsS -m 2 "$BACKEND_URL/api/health" >/dev/null 2>&1; then
    info "  backend 健康检查：OK（$BACKEND_URL/api/health）"
  else
    info "  backend 健康检查：不可达"
  fi
  if curl -fsS -m 2 -o /dev/null "$FRONTEND_URL/" 2>/dev/null; then
    info "  frontend 首页：OK（$FRONTEND_URL/）"
  else
    info "  frontend 首页：不可达"
  fi
  [ -f "$ROOT/backend/dev.db" ] && info "  数据库：backend/dev.db（$(du -h "$ROOT/backend/dev.db" | cut -f1)）" || info "  数据库：backend/dev.db 不存在（启动时自动创建）"
}

cmd_logs() {
  local target="${1:-backend}" follow="${2:-}"
  case "$target" in
    backend|frontend) ;;
    *) die "未知目标：${target}（backend|frontend）" ;;
  esac
  local logfile="$DEV_DIR/logs/$target.log"
  [ -f "$logfile" ] || die "日志不存在：${logfile}（先 start）"
  if [ "$follow" = "-f" ]; then tail -n 100 -f "$logfile"; else tail -n 100 "$logfile"; fi
}

cmd_verify() {
  local username="${ADMIN_USERNAME:-admin}" password="${ADMIN_PASSWORD:-admin123}" body token
  info "== 后端健康 =="
  curl -fsS -m 3 "$BACKEND_URL/api/health" || die "后端不可达：$BACKEND_URL"
  info ""
  info "== 管理员登录（${username}）=="
  body="$(curl -fsS -m 5 -X POST "$BACKEND_URL/api/auth/login" \
    -H 'Content-Type: application/json' \
    -d "{\"username\":\"$username\",\"password\":\"$password\"}" || true)"
  if [[ "$body" == *access_token* ]]; then
    info "登录：OK（返回 access_token）"
    token="$(printf '%s' "$body" | sed -n 's/.*"access_token":"\([^"]*\)".*/\1/p')"
    info "== 鉴权接口抽查 =="
    curl -fsS -m 5 "$BACKEND_URL/api/tasks" -H "Authorization: Bearer $token" >/dev/null && info "GET /api/tasks：OK"
    curl -fsS -m 5 "$BACKEND_URL/api/dashboard/summary" -H "Authorization: Bearer $token" >/dev/null && info "GET /api/dashboard/summary：OK"
  else
    info "登录失败：$body"
    info "提示：管理员密码可能已改。ADMIN_PASSWORD=你的密码 ./scripts/dev.sh verify"
    return 1
  fi
  info "== 前端首页 =="
  curl -fsS -m 3 -o /dev/null "$FRONTEND_URL/" && info "GET $FRONTEND_URL/：OK" || die "前端不可达：$FRONTEND_URL"
  info ""
  info "验证通过：$FRONTEND_URL/"
}

cmd_doctor() {
  local ok=0
  check() { printf '  %-38s %s\n' "$1" "$2"; }
  info "== 工具链 =="
  if command -v python3 >/dev/null; then
    check "python3" "$(python3 -V 2>&1)（$(command -v python3)）"
  else check "python3" "缺失"; ok=1; fi
  if [ -x "$ROOT/backend/.venv/bin/python" ]; then
    check "backend/.venv" "$("$ROOT/backend/.venv/bin/python" -V 2>&1)"
    "$ROOT/backend/.venv/bin/python" -c 'import fastapi,uvicorn,sqlalchemy' 2>/dev/null \
      && check "后端依赖 fastapi/uvicorn/sqlalchemy" "OK" || { check "后端依赖" "缺失"; ok=1; }
  else check "backend/.venv" "不存在（python3 -m venv backend/.venv）"; ok=1; fi
  if command -v node >/dev/null; then check "node" "$(node -v)（$(command -v node)）"; else check "node" "缺失"; ok=1; fi
  if command -v npm >/dev/null; then check "npm" "$(npm -v)"; else check "npm" "缺失"; ok=1; fi
  [ -x "$ROOT/frontend/node_modules/.bin/vite" ] && check "frontend/node_modules" "OK" \
    || { check "frontend/node_modules" "缺失（cd frontend && npm install）"; ok=1; }
  info "== 运行时文件 =="
  [ -f "$ROOT/backend/dev.db" ] && check "backend/dev.db" "存在（$(du -h "$ROOT/backend/dev.db" | cut -f1)）" \
    || check "backend/dev.db" "不存在（首次启动自动创建）"
  [ -f "$ROOT/.env" ] && check "根 .env（Docker/打包用）" "存在" || check "根 .env" "不存在（cp .env.example .env）"
  [ -f "$ROOT/backend/.env" ] && check "backend/.env（本地 AI）" "存在" \
    || check "backend/.env（本地 AI）" "不存在（AI 走 Mock，可选创建）"
  info "== 端口 =="
  local p lpid
  for p in "$BACKEND_PORT" "$FRONTEND_PORT"; do
    lpid="$(port_pid "$p")"
    if [ -n "$lpid" ]; then
      check "端口 $p" "已被 PID $lpid 占用：$(proc_name "$lpid")"
    else
      check "端口 $p" "空闲"
    fi
  done
  info ""
  if [ "$ok" -eq 0 ]; then info "doctor：通过"; else info "doctor：发现缺失项，按提示处理后重试"; return 1; fi
}

cmd_clean() {
  cmd_stop all
  rm -rf "$LOG_DIR" "$PID_DIR"
  info "已停止服务并清理 .dev/ 下日志与 pid 文件"
}

usage() { awk 'NR>2 && /^# =====/{exit} NR>2{sub(/^# ?/,""); print}' "${BASH_SOURCE[0]}"; }

main() {
  local cmd="${1:-status}"
  shift || true
  case "$cmd" in
    start) cmd_start "${1:-all}" ;;
    stop) cmd_stop "${1:-all}" ;;
    restart) cmd_stop "${1:-all}"; cmd_start "${1:-all}" ;;
    status) cmd_status ;;
    logs) cmd_logs "${1:-backend}" "${2:-}" ;;
    verify) cmd_verify ;;
    doctor) cmd_doctor ;;
    clean) cmd_clean ;;
    -h|--help|help) usage ;;
    *) usage; exit 2 ;;
  esac
}

main "$@"
