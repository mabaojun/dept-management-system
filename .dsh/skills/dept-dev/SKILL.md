---
name: dept-dev
description: 联通部门管理系统（青青草原牛马管理系统）的本地开发环境管理：启动/停止后端 9000 与前端 5174、查看日志、检查依赖与端口、备份/重置本地 SQLite、登录与接口冒烟验证、常见故障排查。当用户说「本地跑起来 / 启动项目 / 服务起不来 / 端口占用 / 看日志 / 连不上 9000 / 数据库在哪 / 改完验证一下」时使用。
---

# dept-dev — 本地开发环境

项目根：包含 `.git`、`VERSION`、`scripts/dev.sh` 的目录（本仓库为 `/Users/goofy/项目/联通部门管理系统`）。

## 一、先看状态，不要盲目重启

```bash
cd <项目根>
./scripts/dev.sh status     # 进程 / 端口 / health / 前端首页 / dev.db
./scripts/dev.sh doctor     # Python/Node/venv/node_modules/端口/.env 检查
```

固定端口：后端 **9000**、前端 **5174**（宿主机 8000/5173 已被其他服务占用，不要改）。
URL：前端 <http://127.0.0.1:5174/>，API <http://127.0.0.1:9000/api>，健康检查 `/api/health`。

## 二、启停

```bash
./scripts/dev.sh start            # all = backend + frontend，会等到就绪
./scripts/dev.sh start backend    # 只起后端
./scripts/dev.sh start frontend   # 只起前端
./scripts/dev.sh stop             # 只停 scripts/dev.sh 拉起的进程（pid 文件校验命令行）
./scripts/dev.sh restart
./scripts/dev.sh logs backend -f  # 日志在 .dev/logs/{backend,frontend}.log
```

手工启动（等价，仅当脚本不可用时）：

```bash
cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 9000
cd frontend && ./node_modules/.bin/vite --host 127.0.0.1 --port 5174
```

不要用 `python app/main.py`，必须用 uvicorn 模块方式启动（`app.main:app`）。

## 三、验证改动（每次交付前）

```bash
./scripts/dev.sh verify
# 期望：health ok → admin 登录返回 access_token → /api/tasks、/api/dashboard/summary 200 → 前端 200
cd frontend && npm run build      # vue-tsc 类型检查 + 构建，发版前必过
```

接口契约以运行中的 OpenAPI 为准：<http://127.0.0.1:9000/openapi.json>。

## 四、数据库

- 本地库：`backend/dev.db`（SQLite，200K 左右；6 个账号、23 条任务为当前开发数据）。
- 种子库：`seed/dev.db`，打包脚本会把 `backend/dev.db` 复制过去；**线上只在数据卷为空时才用种子库**。
- 备份（本地）：

```bash
cp backend/dev.db backend/dev.db.bak-$(date +%Y%m%d-%H%M)
```

- 查看数据（只读，不改库）：

```bash
cd backend && .venv/bin/python - <<'PY'
import sqlite3
c = sqlite3.connect('dev.db')
for t in ('users', 'tasks', 'worklogs', 'period_reports'):
    print(t, c.execute(f'select count(*) from {t}').fetchone()[0])
print(c.execute('select id,username,name,role from users order by id').fetchall())
PY
```

- 本地重置（**只限本地**）：先备份，再删除 `backend/dev.db` 后重启后端，会重新建表并创建 admin。删除前必须确认路径是 `backend/dev.db`，线上卷一律不许删。
- 不要手工改 `seed/dev.db`；它以 `backend/dev.db` 为准，由 `scripts/package.sh` 刷新。

## 五、环境变量与 AI

| 文件 | 谁用 | 说明 |
|---|---|---|
| 根 `.env` | Docker Compose / 打包 | 目前只有 `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL`；**后端本地不会自动读它** |
| `backend/.env` | 本地 uvicorn | 可选；pydantic-settings 从 `backend/` 当前目录读 `.env` |

- 本地默认无 `backend/.env` → AI 功能自动 Mock，这是正常现象，不是故障。
- 需要本地真实 AI：在 `backend/.env` 写 `LLM_API_KEY=...`、`LLM_BASE_URL=...`、`LLM_MODEL=...`（可从根 `.env` 复制对应三行），重启后端。**不要把 Key 贴进聊天或提交到仓库。**
- 后台「设置 → AI 接口配置」写入数据库的配置优先于 `.env`；个人「我的 AI 配置」逐字段覆盖统一配置。

## 六、常见故障

| 现象 | 排查 |
|---|---|
| `port 9000/5174 already in use` | `lsof -nP -iTCP:9000 -sTCP:LISTEN`；确认不是别的项目；`./scripts/dev.sh stop` 后再起 |
| 前端能开但接口 502/404 | 后端没起或端口不对；先 `curl http://127.0.0.1:9000/api/health`；Vite 代理目标固定 9000 |
| 登录 401 | 本地库是旧数据？密码可能被改；用 `ADMIN_PASSWORD=... ./scripts/dev.sh verify` 测试；确认账号存在 |
| 后端启动报缺依赖 | `cd backend && .venv/bin/python -m pip install -r requirements.txt`；确认用 `.venv/bin/python` |
| `ModuleNotFoundError: app` | 必须在 `backend/` 目录下启动 |
| 前端构建报 TS 错 | `cd frontend && npm run build` 看完整输出；不要用 `vite build` 跳过 `vue-tsc` |
| 数据库 locked | 停掉多余的后端进程；SQLite 单写者，避免同时跑多个实例 |
| 定时任务日志时间不对 | 调度器用本机时区；`scheduler: 下次定时任务` 是预期日志 |

## 七、边界

- 本技能只管**本地开发环境**，不动线上服务器；部署升级走 `dept-release`。
- 不修改 `VERSION`、不打包，除非用户明确要求发版。
- 不删除 `seed/`、`backend/dev.db`、`.dev/logs` 之外的文件；删除任何数据库前先 `ls -l` 确认绝对路径。
