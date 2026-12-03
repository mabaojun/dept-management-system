# 大工测试服务器（43.142.109.125）

> 最后更新：2026-11-16 ｜ 状态：**SSH 免密已开通** ｜ 服务器名：**大工测试服务器** ｜ 业务：联通部门管理系统（bmms）
> 相关：[服务器清单](../服务器清单.md)、[DEPLOY.md](../../DEPLOY.md)、[server-ops 技能](../../.dsh/skills/server-ops/SKILL.md)、[项目概览](../项目概览.md)
> 最新自动快照：[dagong-test.status.md](dagong-test.status.md)

## 1. 服务器身份

| 项 | 值（2026-11-16 SSH 核实） |
|---|---|
| 公网 IP | `43.142.109.125` |
| 访问入口 | <http://43.142.109.125:8080> |
| 主机名 | `VM-0-11-ubuntu` |
| 系统 | Ubuntu 24.04.4 LTS，内核 `6.8.0-124-generic` |
| 配置 | 2 核 / 1.9 GiB 内存 / 1.9 GiB swap / 40 GB 磁盘（已用 32%，可用 26 GB） |
| 运行时长 | 63 天（截至核查时） |
| 云厂商 | 联通云（用户口述；登录网关为 `up.yd.qcloud.com`） |
| 同机其他服务 | `opt-backend`、`opt-db`、`portainer`（**非本项目，严禁误伤**） |

## 2. SSH 接入

已配置免密（2026-11-16 扫码登录后写入公钥）：

```bash
ssh -q -o BatchMode=yes -o ConnectTimeout=8 root@43.142.109.125 'hostname'
# 输出：VM-0-11-ubuntu
```

说明：

- 服务器仍会在交互式登录时打印「微信扫码安全登录」横幅和二维码 URL；`-q` 可抑制，公钥认证本身不受影响。
- 公钥位于本机 `~/.ssh/id_ed25519.pub`；如更换机器，需要重新用扫码登录写入新公钥。
- `~/.ssh/known_hosts` 在 DSH 沙箱内不可写，SSH 会提示 `hostfile_replace_entries failed`，不影响连接；主机指纹已存在。
- 不要把 root 密码、私钥、`.env` 内容写进仓库或聊天。

## 3. 容器与数据卷（核实结果）

| 容器 | 镜像 | 状态 | 端口 | 归属 |
|---|---|---|---|---|
| `bmms-frontend-1` | `bmms-frontend` | Up 4 weeks | `0.0.0.0:8080->80` | **本项目** |
| `bmms-backend-1` | `bmms-backend` | Up 4 weeks | `0.0.0.0:9000->9000` | **本项目** |
| `opt-backend-1` | `opt-backend` | Up 5 weeks (healthy) | `0.0.0.0:8000->8000` | 其他系统 |
| `portainer` | `portainer/portainer-ce:latest` | Up 5 weeks | `0.0.0.0:9443->9000` | 管理工具 |
| `opt-db-1` | `timescale/timescaledb:2.17.2-pg16` | Up 2 months (healthy) | `127.0.0.1:5432->5432` | 其他系统 |

数据卷：

| 卷 | 大小 | 说明 |
|---|---|---|
| `bmms_backend-data` | 472K | **本项目数据库**（`/data/dev.db`） |
| `dept-console_backend-data` | 88K | 旧系统残留，未挂载给当前容器，**先不要删** |
| `opt_pgdata` | 85M | 其他系统 PostgreSQL |

网络：`bmms_default`、`opt_default`、`bridge`、`host`、`none`。

2026-12-03 升级后：后端容器重建于 `2026-12-03T03:13:02Z`（本地 11:13），前端容器重建于 `2026-12-03T03:13:10Z`（本地 11:13），版本 **v0.7.2**；重启策略保持 **`unless-stopped`**。上次 v0.7.1 为 2026-11-30 11:37 部署。

## 4. 部署目录与版本

| 项 | 值 |
|---|---|
| 部署目录 | `/bumenguanli/bmms` |
| 版本 | **`VERSION=0.7.2`**（2026-12-03 升级完成） |
| 包存档 | `/bumenguanli/releases`：v0.3.0 / v0.4.0 / v0.4.1 / v0.5.0 / v0.6.0 / v0.7.0 / v0.7.1 / **v0.7.2** |
| 数据库备份 | `/bumenguanli/db-backup-*.db`：2026-09-29、2026-09-30、2026-10-13、2026-11-16、2026-11-18 17:23、2026-12-03 11:09；**完整备份 `/bumenguanli/backups/20261203-1112/`（540K DB + `.env` 600 + compose + VERSION + 附件）**，上一版 `/bumenguanli/backups/20261130-1135/` |
| `.env` | 四项：`LLM_BASE_URL` / `LLM_MODEL` / `LLM_API_KEY` + `SECRET_KEY`；LLM Key 已配置，`SECRET_KEY` 于 2026-12-03 改为随机 64 字符（值均不外显，权限 600） |
| 目录杂项 | 含 macOS `._*` AppleDouble 文件（打包时产生，无害但可清理） |

线上数据库（只读统计）：

| 表 | 记录数 |
|---|---|
| users | 5（1 管理员 + 4 成员） |
| tasks | 55（done 21 / in_progress 24 / todo 10） |
| task_change_logs | 166 |
| task_difficulty_scores | 132（AI 81 / 规则兜底 51） |
| worklogs | 1（最新 2026-09-28） |
| period_reports | 20 |
| performance_reviews | 15 |
| knowledge_items / files | 5 / 1（附件目录升级前为空，物理文件缺失，属历史遗留） |
| system_configs | 3（LLM 三项） |
| weather_reports | 34 |

最新任务更新于 `2026-11-30 03:00:01`（每日难度核算任务写入），说明系统在用，升级要选低峰并先备份。

## 5. 端口与外部暴露面

服务器监听：`22`、`8080`（bmms 前端）、`9000`（bmms 后端）、`8000`（opt-backend）、`9443`（portainer）、`127.0.0.1:5432`（opt-db）。

从本机公网探测（2026-11-16）：

| 端口 | 结果 | 说明 |
|---|---|---|
| 8080 | 200 | 本项目入口，正常 |
| 9000 | 超时 | iptables 对 9000 放行中国 IP，但公网实测仍超时，说明云安全组/上游还有一层拦截；**容器仍绑定 0.0.0.0**，不要依赖单层防护 |
| 8000 | 200 | 其他系统 `opt-backend` 对外可达 |
| 9443 | 200 | Portainer 对外可达（管理面暴露，有风险） |

- `ufw` 状态为 **inactive**，但存在 `YJ-FIREWALL-INPUT` 规则：对 `8000,8080,9000,9443` 仅放行 `china-ip` ipset 内的来源，其余 DROP。这解释了为什么**在服务器上 `curl 127.0.0.1:8080/9000` 会超时**，而公网中国 IP 访问 8080 正常；健康检查要用容器内请求或公网入口，不要用宿主机 localhost。
- 云安全组规则未在实例内可见，变更端口前必须到控制台核对。
- `8000`、`9443` 不属于本项目，**只报告不处理**；如需收敛由对应负责人决定。
- 前端日志中有外部扫描器探测记录（`ModatScanner` 等），属公网常态，建议持续观察异常请求。

## 6. 风险与待处理

| 优先级 | 事项 | 建议 |
|---|---|---|
| 已完成 | JWT 密钥加固 | 2026-12-03 线上 `SECRET_KEY` 由默认 `change-me` 改为随机 64 字符并重建 backend；用旧密钥伪造的 token 已返回 401，成员需重新登录一次 |
| 已完成 | v0.7.2 已部署 | 2026-12-03 升级完成；修复管理侧新建任务 500（难度变量遮蔽）、建任务单事务、前端提交防重；公网实测非默认难度建任务 201 并留 manual 难度记录；数据完整保留 |
| 已完成 | v0.7.1 已部署 | 2026-11-30 升级完成；品牌更名、系统头像、专业科技风 UI、移动端卡片流；数据与 API 配置完整保留 |
| 已完成 | v0.7.0 已部署 | 2026-11-18 升级完成；46 项任务全部 AI 难度核算；毕泗欣账号已清理、任务转邱金宝 |
| 已完成 | 开机自启 | `restart: unless-stopped` 已生效（backend/frontend 均核实） |
| 中 | 9000 绑定 0.0.0.0 | 建议 compose 改为 `127.0.0.1:9000:9000` 或仅内网，减少暴露面（需确认） |
| 中 | 8000 / 9443 对外可达 | 非本项目，提醒负责人收敛安全组；不要擅自改 |
| 中 | 内存 1.9G、磁盘余量 26G | 前端构建可能吃内存；升级时避免并行构建其他项目 |
| 低 | 旧卷 `dept-console_backend-data` | 确认无回滚需求后再清理，**不要擅自删** |
| 低 | `._*` 杂项、过期安装包 | 可整理，但不影响运行 |

## 7. 允许的管理动作

默认只读；变更（升级、重启、改 compose、备份恢复）必须先获得用户明确同意。

```bash
# 只读状态（推荐走封装脚本）
./scripts/server_ops.py check dagong-test
./scripts/server_ops.py status dagong-test
./scripts/server_ops.py inventory dagong-test

# 等价原始命令
ssh -q root@43.142.109.125 'cd /bumenguanli/bmms && cat VERSION && docker compose ps'
ssh -q root@43.142.109.125 'cd /bumenguanli/bmms && docker compose exec -T backend python -c "import urllib.request;print(urllib.request.urlopen(\"http://127.0.0.1:9000/api/health\",timeout=5).read().decode())"'

# 容器/卷/端口盘点
ssh -q root@43.142.109.125 'docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"; docker volume ls; ss -tlnp | head -20'

# 日志
ssh -q root@43.142.109.125 'cd /bumenguanli/bmms && docker compose logs backend --tail 80'
ssh -q root@43.142.109.125 'cd /bumenguanli/bmms && docker compose logs frontend --tail 40'

# 数据库只读统计
ssh -q root@43.142.109.125 'cd /bumenguanli/bmms && docker compose exec -T backend python -c "import sqlite3;c=sqlite3.connect(\"file:/data/dev.db?mode=ro\",uri=True);print(c.execute(\"select count(*) from tasks\").fetchone())"'

# 备份（变更，执行前确认目标文件名）
ssh -q root@43.142.109.125 'docker run --rm -v bmms_backend-data:/data:ro -v /bumenguanli:/backup python:3.12-slim cp /data/dev.db /backup/db-backup-$(date +%Y%m%d-%H%M).db'
```

日常只读盘点优先用 `./scripts/server_ops.py`（check / status / inventory / logs / db），避免手工命令差异。升级流程见 [DEPLOY.md](../../DEPLOY.md) 与 `dept-release` 技能。

## 8. 红线

- 不执行 `docker compose down -v`、`docker volume rm bmms_backend-data`、`docker system prune -a`。
- 不对 `opt-backend` / `opt-db` / `portainer` 做 stop/restart/down/rm。
- 不把新版本解压到第二目录并行运行；不改 compose 项目名。
- 不在同一次操作里既盘点又变更；先只读报告，再单独确认变更。
- 不把密码、私钥、`.env` 内容写入文档或聊天。
- 不凭“应该没影响”去重启整机或 Docker daemon（会影响同机其他系统）。

## 9. 待办

- [x] v0.7.2 升级（完整备份 → 上传 → 解压 → 恢复 `.env` → 重建 → 验证，2026-12-03 完成）
- [x] `SECRET_KEY` 安全加固（2026-12-03，随机 64 字符，旧 token 全部失效）
- [x] v0.7.1 升级（完整备份 → 上传 → 解压 → 恢复 `.env` → 重建 → 验证，2026-11-30 完成）
- [x] v0.7.0 升级（备份 → 上传 → 解压 → 重建 → 验证，2026-11-18 完成）
- [x] 清理毕泗欣账号，任务转移至邱金宝（2026-11-18）
- [x] 46 项任务首轮 AI 难度核算（2026-11-18，0 失败）
- [x] 评估 `restart: unless-stopped` 并生效（2026-11-16）
- [ ] 评估 9000 端口收敛到 127.0.0.1 / 内网
- [ ] 提醒负责人收敛 8000 / 9443 的外网暴露
- [ ] 清理旧卷与 `._*` 文件（确认后）
- [x] 升级前备份 `db-backup-20261118-1723.db`（340K）

## 10. 变更记录

<!-- CHANGE_LOG -->

| 时间 | 事项 |
|---|---|
| 2026-12-03 11:19 | 安全加固：线上 SECRET_KEY 由默认 change-me 改为随机 64 字符（写服务器 .env，600），重建 backend；验证旧密钥伪造 token 返回 401、新 token 200，公网 health ok；加固前 .env 备份 /bumenguanli/backups/20261203-1118/env-before-secret；成员需重新登录一次 |
| 2026-12-03 11:14 | 升级 v0.7.2 并部署（包 bmms-v0.7.2-20261203.tar.gz）：升级前完整备份 /bumenguanli/backups/20261203-1112（dev.db 540K + .env + compose + VERSION + 附件）；解压后恢复线上 .env（SHA256 与备份一致，600）；docker compose up -d --build 重建 backend/frontend；公网 /api/health ok、VERSION=0.7.2、容器内代码已含 difficulty_values 修复；容器内实测管理侧非默认难度建任务返回 201 且留 manual 难度记录（测试任务已删）；数据核对 users 5 / tasks 62 / reports 22 / knowledge 5 / performance 15 / change_logs 183 / difficulty 170 与升级前一致 |
| 2026-12-03 11:09 | 排查新建任务 500 并清理重复数据：根因为 create_task 局部变量 difficulty 遮蔽同名模块（管理侧设非 3 分难度必 500）；删除 21 条重复任务「FDE 培训」（id 64–84，保留 85）及其 21 条难度留痕，删前完整备份 db-backup-20261203-1109.db；代码修复仅在本地，未部署线上 |
| 2026-11-30 11:38 | v0.7.1 部署完成：公网 8080 健康、标题为新名称、头像/favicon 200；DB 完整性 ok，users 5 / tasks 55 / logs 166 / reports 20 / knowledge 5 全部保留；.env SHA256 与备份一致（600）；容器均 Up。 |
| 2026-11-30 11:37 | 升级 v0.7.1 并部署（包 bmms-v0.7.1-20261130.tar.gz）；升级前完整备份 `/bumenguanli/backups/20261130-1135`；恢复线上 `.env`（SHA256 与备份一致，600）；DB 完整性 ok；users 5 / tasks 55 / logs 166 / reports 20 / knowledge 5 全部保留；公网健康、标题、头像、favicon 验证通过 |
| 2026-11-30 11:35 | 2026-11-30 升级 v0.7.1 前备份完成：/bumenguanli/backups/20261130-1135（dev.db 464K、.env 600、compose、uploads）；DB integrity ok；users 5 / tasks 55 / knowledge 5。升级内容：品牌更名、系统头像、专业科技风 UI、移动端卡片流。 |
| 2026-11-18 17:42 | 升级 v0.7.0 并部署（包 bmms-v0.7.0-20261118.tar.gz，备份 db-backup-20261118-1723.db）；46 项任务全部 AI 难度初评；清理毕泗欣账号、任务转邱金宝；KPI 排除管理员验证通过 |
| 2026-11-16 16:12 | 升级 v0.6.0（包 bmms-v0.6.0-20261116.tar.gz）；启用 restart: unless-stopped；备份 db-backup-20261116-1604.db；验证健康/KPI 路由/数据 42 条全部保留 |
| 2026-11-16 16:04 | 执行数据库备份（server_ops.py backup），生成 db-backup-20261116-1604.db |
| 2026-11-16 | 扫码登录后写入公钥，SSH 免密打通；完成容器/版本/数据库/端口只读盘点；确认线上 v0.5.0 |
