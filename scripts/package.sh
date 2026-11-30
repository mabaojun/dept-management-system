#!/usr/bin/env bash
# 一键打包部署包：刷新种子库 → 前端构建校验 → 按规范命名压缩
# 用法：./scripts/package.sh
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION=$(cat VERSION)
DATE=$(date +%Y%m%d)
NAME="bmms-v${VERSION}-${DATE}"
OUT_DIR="${PACKAGE_DIR:-..}"

# 1. 刷新种子数据库（打包前必须执行，保证初始数据为最新本地库）
mkdir -p seed
cp backend/dev.db seed/dev.db

# 2. 前端构建校验（类型检查 + 产物生成，失败则中止打包）
(cd frontend && npm run build > /dev/null)
echo "前端构建通过"

# 3. 压缩（默认输出到项目上级目录；DSH 沙箱可用 PACKAGE_DIR=. 输出到项目内）
# 注意：.env（含 LLM 密钥）随包分发，走 scp 加密传输，避免在公网网页端明文提交密钥
pack() {
  COPYFILE_DISABLE=1 tar --exclude node_modules --exclude .venv --exclude __pycache__ \
      --exclude 'frontend/dist' --exclude .git --exclude '*.pyc' \
      --exclude 'backend/dev.db' --exclude 'backend/uploads' --exclude '*.bak' \
      --exclude '.dev' --exclude '.screenshots' --exclude '*.tar.gz' \
      --exclude '.DS_Store' --exclude '._*' \
      -czf "$1" .
}
OUT="${OUT_DIR}/${NAME}.tar.gz"
if ! pack "$OUT"; then
  rm -f "$OUT" 2>/dev/null || true
  OUT="$PWD/${NAME}.tar.gz"
  echo "提示：无法写入 ${OUT_DIR}/，改为项目目录内生成"
  pack "$OUT"
fi

if grep -q '^LLM_API_KEY=..*' .env 2>/dev/null; then
  echo "提示：.env 已随包分发（LLM_API_KEY 已配置）"
else
  echo "警告：.env 中 LLM_API_KEY 为空，AI 功能将以演示模式运行"
fi

echo "打包完成：$OUT"
echo "上传命令：scp \"$OUT\" root@43.142.109.125:/bumenguanli/releases/"
