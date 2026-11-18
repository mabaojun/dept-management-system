# DSH 工作台：在本项目里怎么用 DSH 管开发

> 最后更新：2026-11-16 ｜ 适用：DeepSeek Harness（DSH）Desktop / Web，工作目录为本仓库根目录
> 目标：打开一个会话就能接手开发，不靠记忆端口、命令和红线。

## 1. 三层配置（已经建好）

| 层 | 位置 | 作用 | 生效方式 |
|---|---|---|---|
| 项目指令 | [`AGENTS.md`](../AGENTS.md) | 项目速览、固定命令、端口、红线、改代码套路 | 新会话/进入目录时自动注入；改文件后下一轮刷新 |
| 项目技能 | `.dsh/skills/` | 按需加载的操作手册（开发、发版、系统操作、晨会…） | DSH 自动发现，目录出现在会话里；热更新，无需重启 |
| 运行时脚本 | `scripts/dev.sh` | 真正启停服务、查日志、验健康 | 在会话里用 `bash` 调用 |

`.dsh/skills` 的优先级高于用户级 `~/.dsh/skills`，同名技能以项目内为准。既有 `.trae/skills/` 不改目录结构，通过符号链接接入 DSH，Trae 与 DSH 共用一份内容。

线上服务器管理单独走 `server-ops`：默认只读盘点，变更/发版走 `dept-release`。SSH 准入状态见 [服务器清单](服务器清单.md)。

## 2. 技能清单与触发方式

| 技能 | 什么时候用 | 典型说法 |
|---|---|---|
| `dept-dev` | 本地环境、启停、日志、数据库、排障、冒烟 | “本地跑起来”“9000 连不上”“改完验一下” |
| `dept-release` | 打包、发版、升级服务器、回滚 | “打包”“升级线上”“回滚到上个版本” |
| `server-ops` | 多服务器接入（密钥/扫码）、状态刷新、盘点、变更记录 | “连服务器”“盘点容器”“扫码登录”“某台服务器” |
| `dept-system-ops` | 通过 API 增删成员/任务、查看看板 | “建个任务”“把某成员加进来” |
| `qqcy-ops` | 免前端 CLI 拉任务、汇报、批量导入 | “拉一下任务”“汇报今天工作” |
| `import-tracking-table` | 跟踪表 Markdown 批量入系统 | “把这周跟踪表同步进去” |
| `weekly-standup-prep` | 周一晨会数据准备 | “准备下晨会” |
| `monthly-performance-review` | 月度绩效参考意见 | “看下这个月大家绩效” |
| `period-report-fetch` | 抓取周二/周五阶段总结并推送 | “抓一下最新周报” |

模型会在任务匹配时自动加载对应技能；也可以直接点名，例如“用 dept-dev 看下为什么起不来”。

## 3. 推荐工作流

### 3.1 第一次接手（新会话）

```text
读 AGENTS.md 和 docs/README.md，确认当前版本、本地环境是否在跑；
用 dept-dev 做一次 doctor + verify，报告结果，不要改代码。
```

### 3.2 日常开发

```text
1. ./scripts/dev.sh status          # 先看是不是已经跑着
2. 改代码（后端 app/api + main.py 注册；前端 views + router + api）
3. ./scripts/dev.sh verify          # 接口冒烟
4. cd frontend && npm run build     # 类型 + 构建
5. 浏览器巡检改动页面（含窄屏、权限）
6. 更新 docs / AGENTS.md（如有环境或流程变化）
```

### 3.3 发版

```text
用 dept-release 走：改 VERSION → 写升级文档 → verify + build → package.sh
→ 备份数据库 → 解压覆盖 → compose up -d --build → 验证 → 保留回滚包
```

未经明确授权，不连线上服务器执行变更；先在会话里给出命令和验证表。

## 4. 长驻服务怎么管

DSH 的 `bash` 是一次性命令，前台起 uvicorn/vite 会占住会话。正确做法：

```bash
./scripts/dev.sh start     # 后台拉起，pid/日志在 .dev/
./scripts/dev.sh status
./scripts/dev.sh logs backend -f     # 需要持续看时再用，注意别阻塞其他工作
./scripts/dev.sh stop
```

- 不要把 `nohup`/`&` 散写在会话里；统一走脚本，避免端口占用和孤儿进程。
- `.dev/` 已 gitignore；换会话后先 `status`，不要重复启动。
- 需要真正的后台任务/长任务编排时，用 DSH 的后台 job 能力，并记录 job id；任务结束记得收尾。
- 线上服务器只读盘点用 `./scripts/server_ops.py`（`status` / `inventory` / `logs` / `db`），不要用宿主机 `curl 127.0.0.1:9000`（会被 geo 防火墙 DROP）；变更走 `dept-release` 并先获确认。
- 多服务器统一入口：[服务器清单](服务器清单.md)；扫码/密钥接入、状态刷新、变更记录都走 `server-ops` 技能。

## 5. 文件、审批与安全

- 当前会话策略是 **workspace-write**：只能改本仓库（及平台临时目录）；写工作区外、访问某些网络资源会弹审批。
- 被拒绝时不要换路径绕过，先说明目的再重试或请用户授权。
- 不把 `.env`、AI Key、`backend/dev.db`、上传文件、安装包提交或贴到聊天；文档里只写变量名与获取方式。
- 线上操作（SSH、Docker、数据卷）默认不做；需要时由用户提供凭据并逐条确认。

## 6. 会话示例（可直接复制）

```text
# 接手核对
读 AGENTS.md、docs/项目概览.md、docs/开发环境.md，然后跑
./scripts/dev.sh doctor && ./scripts/dev.sh verify，把结果和风险列出来。

# 排查起不来
用 dept-dev 排查：后端 9000 起不来，看 .dev/logs/backend.log，给出原因和修复命令。

# 改一个接口
在任务列表接口新增按优先级过滤，改完跑 verify 和 npm run build，并更新 docs/API.md。

# 发版
用 dept-release 出一版 0.6.1：先写升级文档，打包，给我服务器升级命令和验证表，不要自己连服务器。
```

## 7. 事实边界

- DSH 的项目指令/技能是**提示上下文**，不是权限系统；真正的权限仍由代码（JWT/角色）和 DSH 文件沙箱决定。
- 技能里的命令要按当前环境核对后再执行；文档中的版本、端口、服务器路径以本仓库文件为准。
- 本工作台不替代 [开发规范](开发规范.md) 与 [DEPLOY.md](../DEPLOY.md)；冲突时以那两份为准。
