# API 速查

> 最后更新：2026-11-30 ｜ 对应 v0.7.1 ｜ 完整契约以运行中的 <http://127.0.0.1:9000/openapi.json>（Swagger：`/docs`）为准
> Base URL：本地 `http://127.0.0.1:9000/api`；线上经 Nginx 为 `http://43.142.109.125:8080/api`

## 1. 认证

1. 登录：`POST /auth/login`，body `{"username":"...","password":"..."}` → `{access_token, token_type, user}`
2. 后续请求带 `Authorization: Bearer <access_token>`，有效期 `TOKEN_EXPIRE_DAYS`（默认 7 天）
3. 取当前用户：`GET /auth/me`；改密码：`POST /auth/change-password` body `{old_password,new_password}`（新密码 ≥6 位）

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:9000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -s http://127.0.0.1:9000/api/auth/me -H "Authorization: Bearer $TOKEN"
```

## 2. 端点总表（共 46 个）

| 模块 | 方法与路径 | 权限 | 说明 |
|---|---|---|---|
| **认证** | `POST /auth/login` | 公开 | 登录换 JWT |
| | `GET /auth/me` | 登录 | 当前用户信息 |
| | `POST /auth/change-password` | 登录 | 修改自己密码 |
| **成员** | `GET /users` | 登录 | 成员列表（全员可读，用于负责人下拉） |
| | `POST /users` | admin/manager | `{username,password,name,role}`；新增成员 |
| | `DELETE /users/{user_id}` | admin | 名下有任务/日志/绩效时拒绝 |
| | `PUT /users/{user_id}/password` | admin | body `{new_password}` 重置他人密码 |
| **任务** | `GET /tasks?status=&assignee_id=&archived=` | 登录 | staff 只返回自己的；`archived` 默认 false |
| | `POST /tasks` | 登录 | 全员可建；staff 只能给自己建；返回**任务数组**（协作人各生成一条） |
| | `PATCH /tasks/{task_id}` | 管理者或负责人 | 管理者可改任意字段；staff 仅 `status/description/progress`；逐字段写审计 |
| | `GET /tasks/{task_id}/changes` | 登录（限本人/管理侧） | 改动时间线（最近 100 条，倒序） |
| | `POST /tasks/{task_id}/archive` | admin/manager | 仅 `done` 任务可存档 |
| | `POST /tasks/{task_id}/reopen` | admin/manager | 存档任务恢复为 `todo` 回主清单 |
| | `DELETE /tasks/{task_id}` | admin/manager | 物理删除 |
| | `POST /tasks/estimate-difficulty` | admin/manager | `{title,description,progress?,status?}` → 三因素建议值（AI/Mock） |
| | `GET /tasks/{task_id}/difficulty-scores` | 登录（限本人/管理侧） | 难度核算历史（每次随进展重算留痕） |
| | `POST /tasks/{task_id}/difficulty/rescore` | admin/manager | 按当前实际进展手动重算一次难度 |
| **工作日志** | `GET /worklogs?month=YYYY-MM&user_id=` | 登录 | staff 只看自己；管理侧可看全部/指定人 |
| | `POST /worklogs` | 登录 | `{log_date?,content}` 提交日志 |
| | `POST /worklogs/{log_id}/parse` | 登录 | AI 解析任务/工时/摘要（Mock 降级） |
| **阶段总结** | `GET /reports` | 登录 | 报告列表，按生成时间倒序 |
| | `POST /reports/generate` | admin/manager | `{"kind":"weekly"\|"midweek"}` 手动生成 |
| **绩效分析** | `POST /analysis/monthly-review` | 登录 | `{month:"YYYY-MM",user_id?}`；staff 的 `user_id` 被强制为自己 |
| | `GET /analysis/reviews?user_id=` | 登录 | 历史绩效意见；staff 只能看到自己的 |
| | `GET /analysis/kpi` | **admin** | `period_type=month\|quarter\|custom` + `period` 或 `start/end` |
| | `POST /analysis/kpi/commentary` | **admin** | AI 评语与调度建议（参数同上，不落库） |
| | `POST /analysis/kpi/difficulty/refresh` | **admin** | 重算失效任务难度；`force=true` 全量重算 |
| **看板** | `GET /dashboard/summary` | 登录 | 状态分布/趋势/最近未完成；`member_load` 仅管理侧返回 |
| **知识库** | `POST /knowledge` | 登录 | `multipart/form-data`：`title`、`category`、`content`、`files[]` |
| | `GET /knowledge?q=&category=&page=&page_size=` | 登录 | 检索 + 分页 |
| | `GET /knowledge/announcements` | 登录 | 置顶/最新公告（首页） |
| | `POST /knowledge/ask` | 登录 | `{question}` 基于知识库 AI 问答（附引用） |
| | `GET /knowledge/files/{file_id}/download` | 登录 | 下载附件 |
| | `GET /knowledge/{item_id}` | 登录 | 条目详情 |
| | `PUT /knowledge/{item_id}` | **admin** | 编辑条目 |
| | `PATCH /knowledge/{item_id}/pin` | **admin** | 置顶/取消置顶 |
| | `POST /knowledge/{item_id}/reindex` | **admin** | 重建 AI 索引 |
| | `DELETE /knowledge/{item_id}` | **admin** | 删除（含附件） |
| **AI 配置** | `GET/PUT /config/ai` | **admin** | 统一 LLM 配置；PUT 语义：`null`=不变、空串=清除回退环境变量 |
| | `POST /config/ai/test` | **admin** | 测试统一配置连通性 |
| | `GET/PUT /config/ai/my` | 登录 | 个人 AI 配置（逐字段覆盖统一配置） |
| | `POST /config/ai/my/test` | 登录 | 按本人生效配置测试 |
| **天气** | `GET /weather/current` | 登录 | 最新天气播报（无记录时返回空态） |
| **健康** | `GET /health` | 公开 | `{"status":"ok"}` |

## 3. 枚举与约束

| 字段 | 取值 | 约束 |
|---|---|---|
| `status` | `todo` / `in_progress` / `done` / `blocked` | 非法值 400；`done` 时写 `completed_at`，离开 `done` 清空 |
| `priority` | `low` / `mid` / `high` / `urgent` | 非法值 400 |
| `role` | `admin` / `manager` / `staff` | 前端 `adminOnly`：kpi、settings；`managerOnly`：users |
| 难度三因素 | `difficulty_process` / `difficulty_cross_dept` / `difficulty_client` | 1–5 整数；仅管理侧可改；staff 自建固定 3 |
| 难度核算来源 | `difficulty_source` | `ai` 按进展核算 / `manual` 管理员校准 / `rule` 规则兜底 |
| 难度核算历史 | `task_difficulty_scores` | 每次核算一条；KPI 使用 `tasks` 上的最新值 |
| 知识分类 | `政策` / `产品方案` / `项目` / `流程` / `通知` / `其他` | 非法 400 |
| 报告 `kind` | `weekly` / `midweek` | KPI `period_type`：`month` / `quarter` / `custom` |
| 附件 | pdf / docx / xlsx / xls / pptx / ppt / txt / md / png / jpg / jpeg / gif / webp | 单文件 ≤10MB，单条 ≤5 个（`services/storage.py`） |

## 4. 行为要点

- **协作人拆任务**：`POST /tasks` 传 `collaborator_ids` 时，按“负责人 + 每位协作人”各生成一条独立任务，响应是数组；协作人去重且不与负责人重复。
- **权限双层**：前端隐藏入口只是体验，后端 `require_roles` / 数据范围过滤才是边界；staff 越权统一 403。
- **审计**：任务字段有实际变化才写 `task_change_logs`（old→new + 修改人），无变化不记。
- **难度动态核算**：标题/详情/进展/状态变化后内容指纹失效；进展更新会触发后台重算，KPI 计算前再补齐所有失效任务，每天 03:00 全量兜底。
- **KPI 口径**：`role=admin` 的系统管理员不进入成员列表、排名与评语；进入 KPI 前会先完成难度核算。
- **AI 降级**：无可用 Key 时，解析/难度/KPI 评语/问答返回 Mock 演示数据，不报 500；测试连接类接口会明确返回未配置。
- **LLM 配置优先级**：个人配置（非空字段）→ 系统设置（`system_configs`）→ 环境变量。API 地址填到 `/v1`，系统自动拼 `/chat/completions`。
- **月份参数**：`month=YYYY-MM`，非法格式 400；查询区间为左闭右开。
- **删除成员**：先把名下任务/日志/绩效转移或清理，否则接口拒绝（保护历史数据）。

## 5. 相关文档

- 环境与启动：[开发环境](开发环境.md)
- 数据模型与权限矩阵：[项目概览](项目概览.md)
- 前端接口封装：`frontend/src/api/index.ts`；后端路由：`backend/app/api/*.py`
