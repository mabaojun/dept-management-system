---
name: dept-release
description: 联通部门管理系统（青青草原牛马管理系统）的打包与线上发版流程：递增 VERSION、写升级文档、跑构建与冒烟、执行 scripts/package.sh、按 DEPLOY.md 的 7 步升级服务器、验证与回滚。当用户说「打包 / 发版 / 升级线上 / 出安装包 / 回滚 / 服务器更新 / 部署到 43.142.109.125」时使用。只负责发布链路；本地开发环境问题走 dept-dev。
---

# dept-release — 打包与发版

**强制规范**：[DEPLOY.md](../../../DEPLOY.md)（版本号、命名、7 步升级、验证清单、红线）。本技能只做执行摘要，冲突时以 DEPLOY.md 为准。

线上事实：`http://43.142.109.125:8080` ｜ 部署目录 `/bumenguanli/bmms` ｜ 包存档 `/bumenguanli/releases` ｜ 数据卷 `bmms_backend-data`。
- 2026-11-18 已升级：线上 **v0.7.0**，Ubuntu 24.04，同机还有 `opt-backend`(8000) / `opt-db`(5432) / `portainer`(9443)，restart=`unless-stopped`。
- 服务器有 `YJ-FIREWALL-INPUT` geo 规则：宿主机 `curl 127.0.0.1:8080/9000` 会超时，健康检查用 `./scripts/server_ops.py status dagong-test` 或公网 8080。

## 一、发版前检查（缺一不可）

```bash
cd <项目根>
git status --short                 # 确认改动范围；不要把 .env、dev.db、seed、上传文件带进去
cat VERSION                        # 当前版本
./scripts/dev.sh verify            # 本地后端 + 登录 + 接口 + 前端冒烟
cd frontend && npm run build       # vue-tsc 类型检查 + 构建必须通过
./scripts/server_ops.py check dagong-test          # 服务器可达性
./scripts/server_ops.py status dagong-test         # 线上版本 / 容器 / 健康（升级前留底）
```

- 版本号语义（`DEPLOY.md` 第 2 节）：修 Bug/样式 → 修订位 +1；新功能 → 次位 +1；破坏性/重构 → 主位 +1。
- 写 `升级文档-vX.Y.Z.md`（参考同目录历史文件）：本次更新、数据兼容、升级步骤、验证清单、回滚、红线。
- 同步更新 `docs/README.md` 的版本与文档索引、README 的入口（如有新模块）。

## 二、打包（必须用脚本）

```bash
# 1. 先改 VERSION（不得手写包名）
printf '0.6.1\n' > VERSION
# 2. 打包：自动刷新 seed/dev.db → 前端构建校验 → 命名压缩到项目上级目录
./scripts/package.sh
# 产物：../bmms-vX.Y.Z-YYYYMMDD.tar.gz
```

包内包含：源码、`docker-compose.yml`、`seed/dev.db`、`VERSION`、根 `.env`（含 LLM Key，走 scp）。
包内不含：`node_modules`、`.venv`、`dist`、`.git`、`backend/dev.db`、`backend/uploads`、`*.bak`。
包名已被上传过时**禁止覆盖**，递增版本重新打。

## 三、服务器升级（标准 7 步）

```bash
# 0) 本机上传到 releases 存档目录
scp ../bmms-vX.Y.Z-YYYYMMDD.tar.gz root@43.142.109.125:/bumenguanli/releases/

# 1) 服务器：备份数据库（必做；本机执行封装脚本也可）
./scripts/server_ops.py backup dagong-test --yes
# 等价：docker run --rm -v bmms_backend-data:/data:ro -v /bumenguanli:/backup \
#   python:3.12-slim cp /data/dev.db /backup/db-backup-$(date +%Y%m%d-%H%M).db

# 2) 解压覆盖到唯一固定目录
mkdir -p /bumenguanli/bmms
tar -xzf /bumenguanli/releases/bmms-vX.Y.Z-YYYYMMDD.tar.gz -C /bumenguanli/bmms
cd /bumenguanli/bmms

# 3) 启动前确认没有第二套系统抢端口
docker ps --format '{{.Names}}\t{{.Ports}}' | grep -E '8080|9000' || true

# 4) 重建并启动（中断约半分钟）
docker compose up -d --build

# 5) 清理悬空镜像（可选；同机有其他服务，非必要不执行）
```

## 四、升级后验证（逐项）

```bash
./scripts/server_ops.py status dagong-test             # 版本 + 容器 + 容器内健康
docker compose ps                      # backend / frontend 均为 Up
docker compose logs backend --tail 40  # 有 Uvicorn 启动与 scheduler 日志，无 Traceback
# 宿主机 localhost:9000 会被 geo 防火墙 DROP，用公网 8080：
curl -s http://43.142.109.125:8080/api/health
curl -s -X POST http://43.142.109.125:8080/api/auth/login \
  -H 'Content-Type: application/json' -d '{"username":"admin","password":"..."}' | head -c 120
```

浏览器 `http://43.142.109.125:8080`：旧任务/成员/日志都在 → 新功能可用 → 手机端侧边栏正常。
每次升级按对应 `升级文档-vX.Y.Z.md` 的验证表补齐逐项结果。

## 五、回滚

```bash
tar -xzf /bumenguanli/releases/<上一个可用版本>.tar.gz -C /bumenguanli/bmms
cd /bumenguanli/bmms && docker compose up -d --build
```

新版本改过表结构导致旧代码不兼容时，才按 DEPLOY.md 第 6/7 节用备份库还原（会丢升级后的新数据，先确认）。

## 六、红线（任何情况下不执行）

- `docker compose down -v`、`docker volume rm bmms_backend-data`。
- 在根 `.env` 里加 `DATABASE_URL`（会让数据不落卷）。
- 把新版本解压到第二个目录并行运行（历史事故：dept-console 与新目录抢 8080/9000）。
- 对服务器上的 `opt-backend`(8000) / `opt-db`(5432) 做 stop/down/rm。
- 把 `.env`、AI Key、数据库、上传文件提交到 git 或贴到公网页面。
- 在没有备份的情况下动线上库或数据卷。

## 七、边界

- SSH 已开通，但**未经用户明确确认不得执行升级/重启/改 compose**；先给命令清单与验证表。
- 本地环境（9000/5174、dev.db、依赖）问题走 `dept-dev`；本技能从“打包”开始。
- 打包脚本会覆盖 `seed/dev.db`，这是预期行为；不要反向用 seed 覆盖开发库。
