---
name: qqcy-ops
description: 不用打开前端界面，通过 CLI 直接操作部门协同效能管理平台。拉取在运行事项与成员名录并自动分析关键推进、提交工作汇报与补充任务进展、把任务清单批量导入数据库、修改任务状态与优先级。姓名支持模糊纠错，录入前先确认，避免协作字段写错。当用户说「拉一下任务」「看看在运行的活」「汇报今天的工作」「把跟踪表同步进系统」「把某任务改成已完成」或提到协同效能平台时使用。不负责修改系统前后端代码。
---

# qqcy-ops — 部门协同效能管理平台 AI 助手（免前端操作终端）

通过 `scripts/dept_cli.py`（仅 Python 3 标准库，无第三方依赖）调用系统 HTTP API。所有输出为 UTF-8 JSON，直接读取分析即可。命令写法：`python3 <本skill目录>/scripts/dept_cli.py <子命令>`（下文示例省略前缀）。

## 首次使用 / 连接配置（一次配置长期可用）

1. 默认连接线上系统 `http://43.142.109.125:8080`（登录页即 `http://43.142.109.125:8080/#/login`，API 经 Nginx 暴露），无需额外配置。本机开发调试用 `--base-url http://localhost:9000` 或环境变量 `DEPT_BASE_URL` 指定。
2. 首次配置：向用户要一次账号密码，在终端执行 `login`（缺账号时会交互式提示输入）。成功后凭据自动存入 `~/.dept-copilot/config.json`（0600）、token 存入 `~/.dept-copilot/auth.json`，此后所有命令免登录，token 过期自动重登，**无需再次配置**。
3. 也可用环境变量 `DEPT_USERNAME/DEPT_PASSWORD` 或 `--username/--password` 提供账号（登录成功后同样持久化）。
4. 连不通先执行 `health` 排查；`whoami` 确认当前身份与角色（admin/manager/staff）。

## 成员名录与姓名纠错（防协作字段写错）

- 所有 `tasks` / `task` 拉取结果自动附带 `assignee_name`、`creator_name`，分析时直接使用姓名，无需换算 id。
- 凡按姓名定位人的参数（`--assignee`、`--collaborator`、import 的 `assignee_name`/`collaborator_names`、`worklogs --user`）都经过精确 → 全拼 → 模糊三级解析；**模糊命中绝不自动写入**，CLI 会报错并列出最接近的候选姓名。
- 看到候选报错时，把候选列给用户确认，用正确姓名重试；不要凭猜测重试。
- `members` 可随时拉取部门人员清单（姓名/用户名/角色），导入前先用它核对名单。

## 四大能力

### 1. 拉取在运行事项（只读，随时直接执行）

- `tasks`：当前全部任务（默认非存档）；`tasks --status in_progress|blocked|todo|done`；`tasks --assignee 姓名`；`tasks --archived` 查存档
- `task <id>` 单条详情；`changes <id>` 改动时间线（逐字段 old→new）
- `dashboard` 看板统计（管理侧含成员负载）；`reports` 阶段总结列表
- 拉取成功后**必须立即执行「拉取即分析」**（见下），不要等用户追问。

### 2. 汇报与补充

- 提交工作日志：`worklog "今日完成…" [--date YYYY-MM-DD] [--parse]`，`--parse` 触发系统 AI 解析日志
- 补充任务进展：`set <id> --progress "进展叙述…"`；补充任务详情用 `--desc`
- 查询日志：`worklogs [--month YYYY-MM] [--user 姓名]`

### 3. 上传数据库（批量导入任务）

1. 把用户的任务来源（跟踪表 md / 表格 / 口述清单）整理为 JSON 数组文件。
2. 先 `import tasks.json --dry-run` 校验（姓名解析、枚举值），给用户过目计划；姓名有错别字时 CLI 会报错并列出候选，向用户确认后修正再导入。
3. 用户确认后执行 `import tasks.json` 真实入库，汇报创建/失败统计。

JSON 格式（`assignee_name`/`collaborator_names` 用系统成员姓名，`members` 可核对；有错别字时 CLI 会给最接近候选）：

```json
[
  {
    "title": "任务板块｜工作内容",
    "description": "协作人与备注",
    "assignee_name": "陈卓",
    "collaborator_names": ["马保俊"],
    "priority": "mid",
    "status": "in_progress",
    "due_date": "2026-10-31"
  }
]
```

《工作任务跟踪表》markdown 的状态/优先级映射规则见 references/api-reference.md。

### 4. 管理事项状态

- 新建任务：`create "标题" --assignee 姓名 [--collaborator 协作人 --desc 详情 --priority mid --due YYYY-MM-DD]`（不指定负责人时建给自己）
- `set <id> --status todo|in_progress|done|blocked`，可同时改 `--priority low|mid|high|urgent`、`--due YYYY-MM-DD`、`--assignee 姓名`、`--title`、`--desc`
- 改 `done` / `blocked` 时同步把原因或结论写进 `--progress`，不要只改状态。
- 存档管理：`archive <id>`（仅 done 可存档）、`reopen <id>`（存档重新下发），均为管理侧操作。
- staff 角色只能改自己的任务（可改 status/description/progress）。

## 拉取即分析（每次拉取必须自动执行）

基于返回 JSON 输出「关键事项分析」，分五节，每节内每条一行：
`#id 标题｜负责人｜状态/优先级｜截止｜风险点`（任务数据已附带 assignee_name，直接使用）：

1. **阻塞需协调** — status=blocked：从 description/progress 提取阻塞点，给建议解锁动作
2. **逾期未结** — due_date 早于今天且未 done，标高风险
3. **三日内到期** — 今天 ≤ due_date ≤ 今天+3 且未 done
4. **重点推进** — priority 为 urgent/high 且未 done
5. **缺进展汇报** — 未 done 但 progress 为空，提醒补充

末尾给一句总体研判（完成率、负载集中在谁）+ 1~3 条可执行建议（如「是否要我把 #12 改为 done」），等待用户确认。

## 行为约束

- 只读命令直接执行；写命令（create/set/worklog/import/archive/reopen/report-gen）执行前先用一句话复述将发生的动作，用户同意再执行。
- import 真实写入数据库；超过 20 条或涉及存量任务变更时必须先 `--dry-run`。
- staff 角色只能看/改自己的任务与日志，越权返回 403，如实告知用户。
- 所有面向用户的文案使用中文；成员以系统内姓名为准（`members` 可查）。
- 完整端点表、字段枚举、权限矩阵、跟踪表映射规则：references/api-reference.md。
