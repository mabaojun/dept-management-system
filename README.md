# 部门协同效能管理平台

部门任务、工作日志、绩效分析与知识沉淀一体化内部管理平台（内部系统）。当前版本 **v0.7.1**。

## 功能模块

| 模块 | 说明 |
|---|---|
| 数据看板 | 任务状态分布、近 14 天完成趋势、成员任务负载、最近未完成任务；首页公告栏 + 平阴天气 |
| 任务管理 | 建任务 / 协作人 / 指派 / 进展叙述 / 状态流转（待开始、进行中、已完成、受阻），难度三因素（1–5）与全量字段改动审计 |
| 工作日志 | 成员提交日志，AI 自动解析任务关联与工时 |
| AI 绩效分析 | 月度绩效参考意见（逐任务评定 + 更新频率 + 难度；OpenAI 兼容协议，默认 DeepSeek；未配 Key 时降级 Mock 演示） |
| 效能 KPI 排名 | 月度 / 季度 / 自定义周期，难度加权 × 产出 × 跟进，同周期归一 0–100；仅管理员可见，附 AI 评语与调度建议 |
| 阶段总结 | 每周二 / 周五 17:00 自动生成，支持手动触发 |
| 知识库 | 全员收集（pdf/docx/xlsx/ppt/txt/md/图片等附件）、AI 摘要与关键词、检索与知识问答；仅管理员可改删/置顶 |
| 成员管理 | 账号增删、密码重置、角色分配 |
| 系统设置 | LLM 接入配置（仅管理员，DB 配置优先于 .env）；成员可绑定个人 AI Key |

## 技术栈

- 后端：Python FastAPI + SQLAlchemy 2.0，本地 SQLite（`backend/dev.db`），生产 PostgreSQL（`DATABASE_URL` 切换）
- 前端：Vue3 + TypeScript + Element Plus + ECharts
- AI：OpenAI 兼容协议（DeepSeek / Qwen / GLM 均可）
- 部署：Docker Compose（后端 + Nginx 前端）

## 端口说明（重要）

宿主机 8000 / 5173 已被其他服务占用，本项目统一使用以下端口：

| 服务 | 端口 | 说明 |
|---|---|---|
| 后端 API | **9000** | 本地开发 `http://localhost:9000/api`；Docker 部署同样发布到宿主机 9000 |
| 前端开发服务器 | **5174** | `npm run dev`，代理 `/api` 到本地 9000 |
| 前端（Docker/Nginx） | **8080** | `docker compose up` 后访问 `http://localhost:8080`，Nginx 反代 `/api` 到容器内后端 9000 |

## 快速开始（本地开发）

```bash
# 推荐：一键环境自检 + 启动后端 9000 / 前端 5174
./scripts/dev.sh doctor
./scripts/dev.sh start
./scripts/dev.sh verify     # 健康检查 + 管理员登录 + 接口冒烟
./scripts/dev.sh stop
```

手工启动（等价）：

```bash
# 后端（默认 SQLite，首次启动自动建表并创建初始管理员）
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # 按需修改，务必更换 SECRET_KEY
uvicorn app.main:app --port 9000

# 前端（另开终端）
cd frontend
npm install
npm run dev   # http://localhost:5174
```

> 本地后端只读 `backend/.env`，不读根 `.env`；根 `.env` 供 Docker/打包使用。详见 [开发环境](docs/开发环境.md)。

初始管理员账号：`admin`（密码由 `ADMIN_PASSWORD` 配置，默认 `admin123`，上线务必修改）。
初始成员账号用户名为姓名全拼（如 qiujinbao、chenzhuo），初始密码由管理员掌握并可在成员管理页重置。

## Docker 部署

```bash
cp .env.example .env   # 配置 DATABASE_URL（生产建议 PostgreSQL）、SECRET_KEY、LLM_API_KEY
docker compose up -d --build
```

- 访问入口：`http://localhost:8080`（前端），API 直连：`http://localhost:9000/api`
- 数据持久化：Docker 卷 `backend-data`（SQLite 时为 `/data/dev.db`）

## 角色权限

- `admin`（系统管理员）/ `manager`（部门管理者）：管理成员、任务、看板、绩效分析
- `staff`（部门成员）：仅能查看和操作自己的任务与日志
- 看板中的「成员任务负载」仅管理侧（admin/manager）可见

## 目录结构

```
├── backend/            # FastAPI 后端（app/api 接口层、app/services 业务层、app/models 数据模型）
├── frontend/           # Vue3 前端（src/views 页面、src/api 接口封装）
├── docs/               # 项目文档（索引、概览、开发环境、开发规范、API）
├── scripts/dev.sh      # 本地开发环境管理（启动/停止/状态/日志/验证）
├── scripts/package.sh  # 一键打包发版
├── scripts/server_ops.py # 多服务器接入/状态刷新/变更记录
├── servers/registry.json # 服务器注册表
├── .dsh/skills/        # DSH 项目技能（dept-dev / dept-release + 既有业务技能）
├── docker-compose.yml  # 编排：backend(9000) + frontend/nginx(8080)
├── .env.example        # 环境变量样例（Docker/打包用）
└── DEPLOY.md           # 部署升级强制规范
```

## 更多文档

- [文档索引](docs/README.md) — 接手项目从这里开始
- [DSH 工作台](docs/DSH工作台.md) — 在本项目里用 DSH 管理开发的入口
- [服务器管理](docs/服务器清单.md) — 联通云 SSH 接入、版本状态与同机容器边界
- [项目概览](docs/项目概览.md) — 模块、架构、数据模型、权限、版本历史
- [开发环境](docs/开发环境.md) — 本机准备、启停、数据库、AI 配置、排障
- [开发规范](docs/开发规范.md) — 代码/文档/发版/git 约定
- [API 速查](docs/API.md) — 46 个端点、权限与枚举
- [部署升级规范](DEPLOY.md) — 打包、服务器升级、回滚、红线
