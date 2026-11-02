# 部门管理系统 API 速查（qqcy-ops 用）

线上系统（默认）：`http://43.142.109.125:8080/api`，登录页 `http://43.142.109.125:8080/#/login`（Nginx 统一入口，9000 端口未对外开放）。
本地开发：`http://localhost:9000/api`。
认证：`POST /auth/login` 换 `access_token`，后续请求头 `Authorization: Bearer <token>`。CLI 已封装。

## 端点表

| 操作 | 方法与路径 | 权限 |
|---|---|---|
| 登录 | `POST /auth/login` body `{username, password}` | 公开 |
| 当前身份 | `GET /auth/me` | 登录用户 |
| 成员清单 | `GET /users` | admin/manager |
| 建成员 | `POST /users` body `{username, password, name, role}` | admin/manager |
| 删成员 | `DELETE /users/{id}` | admin |
| 重置密码 | `PUT /users/{id}/password` body `{new_password}` | admin |
| 任务清单 | `GET /tasks?status=&assignee_id=&archived=` | 登录用户（staff 仅本人） |
| 建任务 | `POST /tasks` body `{title, description, assignee_id, collaborator_ids?, priority?, due_date?}` | 全员（staff 只能给自己建） |
| 改任务 | `PATCH /tasks/{id}` | 管理侧任意字段；staff 仅 status/description/progress |
| 改动记录 | `GET /tasks/{id}/changes` | 登录用户 |
| 删任务 | `DELETE /tasks/{id}` | admin/manager |
| 任务存档 | `POST /tasks/{id}/archive`（仅 done 可存档） | admin/manager |
| 重新下发 | `POST /tasks/{id}/reopen`（存档 → todo） | admin/manager |
| 工作日志 | `GET /worklogs?month=&user_id=`；`POST /worklogs` body `{log_date, content}` | 登录用户 |
| 日志 AI 解析 | `POST /worklogs/{id}/parse` | 本人或管理侧 |
| 阶段总结 | `GET /reports`；生成 `POST /reports/generate` body `{kind: "weekly"|"midweek"}` | 列表全员；生成仅管理侧 |
| 绩效分析 | `POST /analysis/monthly-review` body `{month: "YYYY-MM", user_id?}` | 管理侧 |
| 看板 | `GET /dashboard/summary`（member_load 仅管理侧） | 管理侧 |
| 知识库 | `GET/POST /knowledge`、`GET /knowledge/announcements`、`POST /knowledge/ask` | 登录用户 |

## 字段枚举

- status：`todo 待开始` / `in_progress 进行中` / `done 已完成` / `blocked 阻塞`
- priority：`low` / `mid` / `high` / `urgent`
- role：`admin` / `manager` / `staff`
- TaskOut 字段：`id, title, description, progress, assignee_id, creator_id, priority, status, due_date, created_at, completed_at, archived`

## 《工作任务跟踪表》导入映射规则

| 表中标记 | 系统 status | 说明 |
|---|---|---|
| ⏳ 未开始 | todo | |
| 🔄 进行中 | in_progress | |
| ✅ 已结束 | done | 废标/终止类任务 priority 降为 low |
| 🚧 阻塞 | blocked | 阻塞原因写入 description |
| 🔴 紧急 | 不单独成状态 | status 按描述（通常 in_progress），priority 设为 urgent |

- 优先级补充：「本月必完成」章节任务 → high；表中 🟡 中紧急度 → high；其余 → mid
- 多负责人：第一位为主负责人（assignee_name），其余以「协助：某人（分工）」写入 description
- 标题格式：`任务板块｜工作内容`；description 第一行写 `【跟踪表序号 N】`，随后写协助人与备注
- 协作人填 `collaborator_names`，系统会按负责人+每位协作人各生成一条独立任务

## CLI 配置文件

首次 `login` 成功后自动维护，一次配置长期可用（也可手工修改）：

- `~/.dept-copilot/config.json`（chmod 600）：`{"base_url": "...", "username": "...", "password": "..."}`
- `~/.dept-copilot/auth.json`：token 缓存（0600），过期自动用 config.json 凭据重登，勿手工编辑

## 姓名解析规则

凡按姓名定位人的参数统一走 `resolve_name`：精确姓名 → 用户名（姓名全拼）→ 模糊匹配。
模糊命中不会自动写入任何字段，会报错并列出最接近的 3 个候选姓名，需向用户确认后用正确姓名重试。
`tasks`/`task` 输出自动附带 `assignee_name`、`creator_name`。

## 故障排查

- 无法连接 → `health` 探测；检查后端是否启动、base_url 是否正确
- 401 且提示缺少账号密码 → 在终端执行一次 `login`（交互输入，自动持久化）
- 403 → 当前角色越权（staff 只能操作本人任务/日志），如实告知用户
- 「找不到成员…最接近的成员」→ 姓名有错别字或不在系统内，把候选给用户确认；确实没有的人先找管理员在系统里建成员
