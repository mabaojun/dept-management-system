---
name: server-ops
description: 多服务器接入与运维总入口：大工测试服务器（43.142.109.125，bmms）、胡业浩吊车系统服务器（82.157.64.189，密钥登录）、122 服务器（122.51.202.186，扫码登录）。负责按服务器清单解析目标、密钥/扫码接入、每次连接刷新状态、盘点容器与端口、查看日志、记录部署/变更，避免多服务器多业务混淆。当用户说「连服务器 / 看下线上 / 盘点容器 / 扫码登录 / 部署到某台 / 更新某业务 / 开机自启 / 服务器状态」时使用。bmms 打包发版细节走 dept-release，本地开发走 dept-dev。
---

# server-ops — 多服务器接入与运维

统一清单：[docs/服务器清单.md](../../../docs/服务器清单.md) ｜ 机器可读注册表：`servers/registry.json` ｜ CLI：`scripts/server_ops.py`
每台服务器详情在 `docs/servers/<id>.md`；自动状态快照在 `docs/servers/<id>.status.md`。

**铁律：先查清单确认名字+IP+业务，再连；每次连接后 `refresh`；每次变更后 `record`。** 服务器多、业务多，禁止凭记忆或“大概那台”。

## 一、当前服务器

| ID | 名称 | 地址 | 业务 | 登录 | 状态 |
|---|---|---|---|---|---|
| `dagong-test` | 大工测试服务器 | `43.142.109.125` | 部门协同效能管理平台（bmms） | key（已配置） | 在线，v0.7.0，自启已开 |
| `huyahao-crane` | 胡业浩吊车系统服务器 | `82.157.64.189` | 胡业浩吊车系统 | key（暂不接入） | 暂不接入 |
| `server-122` | 大工高性能服务器 | `122.51.202.186` | 多业务（5 套） | 扫码（已接入） | 在线 |

新增服务器：改 `servers/registry.json` + 新建 `docs/servers/<id>.md`，流程见清单文档第 4 节。

## 二、每次连接的标准流程

```bash
./scripts/server_ops.py list                 # 1. 解析目标（id/name/ip）
./scripts/server_ops.py check <id>           # 2. 连通性
./scripts/server_ops.py refresh <id>         # 3. 刷新状态 → 写快照 + last_checked
```

- `check` 失败：
  - `auth=key` → 让用户提供已授权私钥路径或把本机公钥加入服务器；不要猜密码。
  - `auth=qr` → 走下面的扫码流程。
- `refresh` 成功后，把详情文档里变化了的事实（版本、容器、端口、磁盘）同步更新；没有变化也要保留快照时间。
- 会话结束前若连接过服务器，确认 `last_checked` 已更新。

## 三、扫码登录流程（122 等）

1. 在 DSH 中用后台任务启动：
   ```bash
   ./scripts/server_ops.py qr <id>
   ```
2. 从输出中读取：
   ```
   QR_IMAGE=/.../.dev/qr-<id>.png
   QR_URL=https://up.yd.qcloud.com/qr/...
   ```
3. 用 `present` 把 `QR_IMAGE` 作为文件卡片弹给用户，并附上 `QR_URL` 兜底；提示“约 1–3 分钟内扫码并在手机确认”。
4. 保持后台任务运行；用户扫码成功后，命令会自动安装公钥并执行 `refresh`。
5. 检查输出出现 `扫码登录成功，公钥已安装`；若超时，重新执行 `qr` 生成新码。
6. 扫码成功后 `auth` 仍记为 `qr`，但本机公钥已可免密；日常用 `check`/`refresh` 即可。

注意：二维码有时效，不要在生成后隔很久才展示；展示用文件卡片比纯文本可靠。不要把二维码 URL 当作长期凭据。

## 四、状态刷新与记录

```bash
./scripts/server_ops.py status <id>          # 即时查看（不落盘）
./scripts/server_ops.py inventory <id>       # 容器/卷/端口
./scripts/server_ops.py refresh <id>         # 落盘快照 + 更新 registry
./scripts/server_ops.py record <id> "说明"   # 追加到详情文档的变更记录
```

**每次部署/重启/改配置后必须**：
1. 先备份（按该服务器详情文档的方式）；
2. 执行变更；
3. 验证（版本、容器、健康、关键接口/页面）；
4. `record <id> "版本/变更内容/结果"`；
5. `refresh <id>`；
6. 更新详情文档的“版本/部署/风险”表。

## 五、按服务器操作

### 大工测试服务器（dagong-test）

- 业务：部门协同效能管理平台（bmms），部署目录 `/bumenguanli/bmms`，容器 `bmms-backend-1` / `bmms-frontend-1`，入口 <http://43.142.109.125:8080>。
- 当前 v0.7.0；同机还有 `opt-backend-1`(8000)、`opt-db-1`(127.0.0.1:5432)、`portainer`(9443)，**一律不碰**。
- 部署/升级：打包与升级步骤走 `dept-release`；本技能负责连接、状态、记录。升级前必须用 `./scripts/server_ops.py record` 留痕，并备份 `/data/dev.db`。
- 坑：`YJ-FIREWALL-INPUT` geo 规则导致宿主机 `curl 127.0.0.1:8080/9000` 超时；健康检查用容器内请求或公网 8080。
- 开机自启：`restart: unless-stopped` 已于 2026-11-16 生效（backend/frontend 均核实）。

### 胡业浩吊车系统服务器（huyahao-crane）

- 82.157.64.189，密钥登录，业务“胡业浩吊车系统”。
- 当前本机默认公钥未被授权，**未接入**；需要用户提供私钥路径，或把本机公钥加入该服务器。
- 接入后先只读盘点，再确认部署目录/容器/域名；不要动同机其他服务。

### 大工高性能服务器（server-122）

- 122.51.202.186，微信扫码，已接入并安装公钥；名称由用户确认为“大工高性能服务器”。
- 同机 5 套业务、6 个容器：大桥浮基定位（opt，8000/5432）、鳟鱼网箱（8088）、815R 继电器（8090/9100）、备考刷题（3000）、眼镜 RTMP（1935）。
- 各业务 compose 目录：`/opt`、`/opt/trout-cage-web`、`/opt/usr815r-relay`、`/shuatixiton`、`/opt/mediamtx`；变更前确认归属，不要整机重启。

## 六、红线

- 只操作目标服务器上**已确认属于该业务**的容器/目录；其他容器不 stop/restart/down/rm。
- 不执行 `docker compose down -v`、`docker volume rm`、`docker system prune -a`。
- 不在没有备份的情况下升级/改库；不在同一轮里既盘点又变更。
- 不把密码、私钥、`.env`、AI Key 写入仓库或聊天。
- 生产变更必须用户明确确认并选低峰；不确定就停下问。
- 不重启整机或 Docker daemon（同机可能还有其他业务）。

## 七、与其他技能的边界

| 需求 | 技能 |
|---|---|
| 本地 9000/5174、dev.db、依赖 | `dept-dev` |
| 大工测试服务器上 bmms 的打包/升级/回滚 | `dept-release` |
| 任何服务器的接入、状态、盘点、日志、变更记录 | `server-ops`（本技能） |
| 通过业务 API 操作任务/成员 | `dept-system-ops` / `qqcy-ops` |
