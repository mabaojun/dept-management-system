# 联通部门管理系统 — 项目工作说明（AGENTS.md）

> 本文件由 DSH 在会话中自动加载，是接手本项目的**第一入口**。
> 最近核对：2026-11-18 ｜ 版本 `VERSION` = 0.7.0 ｜ 本地环境已实测可启动。
> 更完整的文档地图见 [docs/README.md](docs/README.md)。

## 1. 项目是什么

部门数字化管理终端（界面品牌名「青青草原牛马管理系统」）—— 部门任务、工作日志、AI 绩效分析、知识库一体化内部系统。

- 线上入口：<http://43.142.109.125:8080>（2026-11-18 探测 `/api/health` 返回 `{"status":"ok"}`）
- 仓库：`git@github.com:mabaojun/dept-management-system.git`，主分支 `main`
- 代码规模：后端 FastAPI 10 个 API 模块 + 8 个 service；前端 Vue3 9 个页面 + 1 个布局

## 2. 技术栈与运行形态

| 层 | 技术 | 说明 |
|---|---|---|
| 后端 | Python 3.12（容器）/ FastAPI 0.115 + SQLAlchemy 2.0 | `backend/app`，入口 `app.main:app` |
| 数据库 | SQLite（本地 `backend/dev.db`、线上 Docker 卷 `/data/dev.db`）；可切 PostgreSQL | 启动时 `create_all` + 轻量迁移 |
| 前端 | Vue3 + TypeScript + Element Plus + ECharts + Vite | `frontend/src`，hash 路由 |
| AI | OpenAI 兼容协议（DeepSeek / 火山方舟 / 中转站均可） | 未配置 Key 时全链路 Mock |
| 部署 | Docker Compose：backend(9000) + Nginx frontend(8080) | 线上目录 `/bumenguanli/bmms` |

## 3. 常用命令（本机）

```bash
./scripts/dev.sh doctor    # 检查 Python/Node/依赖/端口/数据库
./scripts/dev.sh start     # 启动后端 9000 + 前端 5174（等待就绪）
./scripts/dev.sh status    # 进程 / 端口 / 健康检查
./scripts/dev.sh verify    # 健康 + 管理员登录 + 鉴权接口 + 前端首页
./scripts/dev.sh logs backend -f
./scripts/dev.sh stop      # 只停本脚本拉起的进程

./scripts/server_ops.py check dagong-test     # 线上 SSH 连通性
./scripts/server_ops.py status dagong-test    # 线上版本 / 容器 / 健康（只读）
./scripts/server_ops.py inventory dagong-test # 线上容器 / 卷 / 端口（只读）

cd frontend && npm run build   # 前端类型检查 + 构建（发版前必过）
./scripts/package.sh           # 打包发版（会先刷新 seed/dev.db 并跑前端构建）
```

本地地址：前端 <http://127.0.0.1:5174/>，API <http://127.0.0.1:9000/api>，OpenAPI <http://127.0.0.1:9000/openapi.json>。

## 4. 固定环境事实（不要随意改）

| 项 | 值 | 备注 |
|---|---|---|
| 端口 | 后端 **9000**、前端开发 **5174**、Nginx **8080** | 宿主机 8000/5173 已被别的服务占用 |
| 本地数据库 | `backend/dev.db`（SQLite） | 首次启动自动建表并创建 admin |
| 种子库 | `seed/dev.db` | 仅 Docker 卷为空时导入；打包脚本自动刷新 |
| 环境变量 | 根 `.env`（Docker/打包用）；`backend/.env`（本地可选，优先级更高） | **本地后端默认不读根 `.env`**，AI 会走 Mock |
| 本地开发账号 | `admin` / `admin123` | 已实测；线上密码勿复用 |
| 本机工具链 | Python 3.13.9、Node 24.18.1、npm 11.16.0；**未安装 Docker** | Docker 构建只能在服务器验证 |
| 服务器 SSH | 大工测试已免密；大工高性能（122）已扫码并免密；82 吊车暂不接入 | 统一走 `server-ops` / `servers/registry.json`，变更需确认 |
| 线上部署 | 目录 `/bumenguanli/bmms`、包存档 `/bumenguanli/releases`、卷 `bmms_backend-data`；**线上版本 v0.7.0（2026-11-18 升级，restart=unless-stopped）** | 详见 [DEPLOY.md](DEPLOY.md)、[docs/服务器清单.md](docs/服务器清单.md) |

## 5. 目录速览

```
backend/
  app/api/          # auth users tasks worklogs analysis dashboard reports config_api knowledge weather
  app/services/     # ai difficulty kpi report scheduler storage sysconfig weather
  app/models/       # 12 张表（users/tasks/task_change_logs/task_difficulty_scores/worklogs/...）
  app/main.py       # 路由挂载、轻量迁移、种子管理员、调度器
  scripts/          # import_tracking.py、fetch_weather.py
frontend/src/
  views/            # Dashboard Tasks Worklogs Analysis Kpi Knowledge Users Settings Login
  api/              # http.ts / index.ts / types.ts
  router/index.ts   # 路由与 adminOnly / managerOnly 守卫
docs/               # 项目文档（见 docs/README.md）
scripts/dev.sh      # 本地开发环境管理
scripts/package.sh  # 一键打包
scripts/server_ops.py # 多服务器接入/状态刷新/变更记录
servers/registry.json # 服务器注册表（三台服务器的接入信息）
DEPLOY.md           # 部署升级强制规范
升级文档-vX.Y.Z.md  # 每次发版的升级说明
```

## 6. 改代码的固定套路

1. **后端**：在 `app/api/<模块>.py` 加路由 → 在 `app/main.py` 的 `include_router` 列表注册 → schema 放 `app/schemas.py` → 新表在 `app/models/entities.py` + `app/models/__init__.py` 导出。
2. **数据库**：已有表加列走 `main.py` 的 `_MIGRATIONS`（SQLite/PostgreSQL 通用 DDL）；新表靠 `create_all`；尽量不要做破坏性变更。
3. **权限**：管理侧用 `require_roles` / `MANAGEMENT_ROLES`；`staff` 只能操作自己的任务与日志，越权必须 403。
4. **前端**：页面放 `frontend/src/views/`，路由登记到 `router/index.ts`（注意 `adminOnly` / `managerOnly`），接口封装到 `frontend/src/api/index.ts`。
5. **文档**：功能变化 → 递增 `VERSION` → 新增 `升级文档-vX.Y.Z.md` → 同步更新 [docs/README.md](docs/README.md) 与 README 的入口。
6. **验证**：`./scripts/dev.sh verify` + `cd frontend && npm run build` + 手动巡检改动页面；本项目**没有自动化测试与 CI**，不能只靠编译通过就交付。

## 7. 红线（会丢数据或造成双系统）

- 线上禁止 `docker compose down -v`、`docker volume rm bmms_backend-data`、在根 `.env` 加 `DATABASE_URL`。
- 禁止把新版本解压到第二个目录并行运行（历史事故：抢占 8080/9000）。
- 服务器上的 `opt-backend`(8000) / `opt-db`(5432) 是另一套系统，严禁 stop/down/rm。
- 不提交 `backend/dev.db`、`seed/`、`.env`、`node_modules`、`dist`、`uploads`、`.dev/`、`*.tar.gz`。
- 不把 AI Key 写进代码、文档或聊天记录；走 `.env` / 后台配置。

## 8. 可用技能（DSH）

`.dsh/skills/` 下是本项目的 DSH 技能：

| 技能 | 用途 |
|---|---|
| `dept-dev` | 本地开发环境：启停、日志、数据库、排障、验证 |
| `dept-release` | 打包发版、服务器升级、回滚、验证清单 |
| `server-ops` | 多服务器（大工/122/吊车）接入、扫码/密钥、状态刷新、盘点、变更记录 |
| `dept-system-ops` | 通过 API 操作系统（任务/成员/看板） |
| `qqcy-ops` | 免前端 CLI 操作线上/本地系统（`~/.dept-copilot`） |
| `import-tracking-table` / `weekly-standup-prep` | 跟踪表导入、周一晨会准备 |
| `monthly-performance-review` / `period-report-fetch` | 月度绩效、阶段总结抓取推送 |

后 6 个业务技能通过符号链接复用 `.trae/skills/` 的既有内容，改一处两边生效。

任务级协作方式（技能怎么触发、长驻服务怎么管、审批边界）见 [docs/DSH工作台.md](docs/DSH工作台.md)。
