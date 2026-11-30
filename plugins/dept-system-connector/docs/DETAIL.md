# 部门管理系统连接器

在 DSH 内直接操作「部门协同效能管理平台」，免去每次打开网页登录。一次保存账号后，所有部门工具都会自动登录。

## 能力

- 登录与记住密码（`dept_setup`）
- 看板摘要（`dept_dashboard`）
- 任务列表 / 更新 / 创建（`dept_tasks` / `dept_task_update` / `dept_task_create`）
- 工作日志提交 / 列表 / AI 解析（`dept_worklog_add` / `dept_worklogs` / `dept_worklog_parse`）
- AI 月度绩效分析（`dept_monthly_review`）与 KPI 排名（`dept_kpi`）

## 第一次使用

调用 `dept_setup`，传入部门系统的用户名和密码。成功后会保存到 DSH 凭据库，之后无需再输入。

## 后端地址

默认连接线上 `http://43.142.109.125:8080`。本地调试时设置环境变量 `DSH_DEPT_BASE_URL=http://127.0.0.1:9000`，或在 `cordis.patch.yml` 的 `config.baseUrl` 中指定。

## 限制

- 权限沿用部门系统角色：成员只能看到自己的任务/日志，KPI 与指定成员分析仅管理员可用。
- Web 端保持不变，插件只是另一个客户端。
