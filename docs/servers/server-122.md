# 大工高性能服务器（122.51.202.186）

> 最后更新：2026-11-16 16:25 ｜ 状态：**已接入（扫码 + 公钥）** ｜ 名称：**大工高性能服务器** ｜ 业务：多业务混合
> 相关：[服务器清单](../服务器清单.md)、[server-ops 技能](../../.dsh/skills/server-ops/SKILL.md)
> 最新自动快照：[server-122.status.md](server-122.status.md)

## 1. 服务器身份

| 项 | 值 |
|---|---|
| 名称 | **大工高性能服务器**（2026-11-16 用户确认） |
| 地址 | `122.51.202.186` |
| 主机名 | `VM-0-14-ubuntu` |
| 系统 | Ubuntu 24.04.4 LTS |
| 配置 | 15 GiB 内存 / 266 GB 磁盘（已用 6%）/ 3.9 GiB swap |
| 登录 | 微信扫码（2026-11-16 已完成，公钥已写入 `/root/.ssh/authorized_keys`） |
| 用户 | `root` |
| 运行时长 | 37 天（截至接入时） |

日常接入：

```bash
./scripts/server_ops.py check server-122
./scripts/server_ops.py refresh server-122
./scripts/server_ops.py inventory server-122
```

## 2. 业务与容器（2026-11-16 只读盘点）

| 业务 | 容器 | 端口 | 部署目录 / 项目 | 说明 |
|---|---|---|---|---|
| 大桥浮基定位系统 | `opt-backend-1`、`opt-db-1` | 8000；5432 仅本机 | `/opt`（compose 项目 `opt`） | 后端 + TimescaleDB；`/opt/docker-compose.yml`，日志 max 20m×5 |
| 鳟鱼网箱 web | `trout-cage-web` | 8088→80 | `/opt/trout-cage-web`（项目 `trout-cage-web`） | Nginx 静态站，挂载 `dist/` |
| 815R 四路继电器 Web | `usr815r-relay` | 8090（Web/API）、9100（网关 TCP） | `/opt/usr815r-relay`（项目 `usr815r-relay`） | USR-G815R TCP Client → Modbus RTU；含 `deploy.sh`、`.env`、`data/` |
| 备考 / 刷题系统 | `beikao` | 3000 | `/shuatixiton`（compose 项目 `shuatixiton`） | 镜像 `beikao-system:latest`；数据 `/shuatixiton/data`；默认 `ADMIN_PASSWORD`/`JWT_SECRET` 需确认已改 |
| 眼镜 RTMP 推流 | `mediamtx-glasses` | 1935 | `/opt/mediamtx` | `bluenviron/mediamtx:latest`，纯 RTMP 转发，配置 `mediamtx.yml` |

所有容器 `restart=unless-stopped`。数据卷：`opt_pgdata`（85M 级）；其他业务用 bind mount（`/opt/usr815r-relay/data`、`/shuatixiton/data`、`/opt/trout-cage-web/dist`）。

网络：`opt_default`、`trout-cage-web_default`、`usr815r-relay_default`、`shuatixiton_default`、`bridge`、`host`、`none`。

## 3. 目录速览

```
/opt/
  docker-compose.yml          # 大桥浮基定位系统（opt）
  backend/ frontend/ collector/
  trout-cage-web/             # 鳟鱼网箱静态站
  usr815r-relay/              # 815R 继电器服务（app/data/deploy.sh/.env）
  mediamtx/mediamtx.yml       # 眼镜 RTMP 推流
  backup/                     # 备份目录
  float-deploy-v1.00*.tar.gz  # 历史部署包
/shuatixiton/                 # 备考/刷题系统（beikao 容器）
```

## 4. 风险与注意

| 风险 | 说明 |
|---|---|
| 多业务混布 | 6 个容器分属 5 套业务/项目；任何变更前先按容器名/项目确认归属 |
| `opt-backend` / `opt-db` | 与大工测试服务器同名，可能是同系统复制或另一套；**不要跨服务器假设是同一实例** |
| 815R 网关 9100 | 设备主动连入的 TCP 端口，重启 relay 会断设备连接，需先确认 |
| 推流 1935 | 眼镜端可能正在推流，重启 mediamtx 会中断，需确认 |
| 备考系统凭据 | `ADMIN_PASSWORD` / `JWT_SECRET` 在 compose 有默认值，需确认实际 `.env` 是否已改（不要打印值） |
| 历史部署包 | `/opt/float-deploy-*.tar.gz`、`/shuatixiton/beikao-deploy-*.tar.gz` 保留用于回滚，不要随意删 |
| 公网暴露 | 8000/8088/8090/9100/3000/1935 均监听 0.0.0.0，实际是否可达取决于云安全组；变更前确认 |

## 5. 红线

- 未确认业务归属前，不 stop/restart/rm 任何容器。
- 不执行 `docker compose down -v`、`docker volume rm`、`docker system prune -a`。
- 不重启整机或 Docker daemon（多业务会一起中断）。
- 不打印/外传 `.env`、`ADMIN_PASSWORD`、`JWT_SECRET`、推流 token。
- 部署/升级前必须备份，并先获得用户确认。

## 6. 变更记录

<!-- CHANGE_LOG -->

| 时间 | 事项 |
|---|---|
| 2026-11-16 16:28 | 用户确认服务器名称：大工高性能服务器；多业务清单已写入详情文档 |
| 2026-11-16 16:25 | 用户确认名称为“大工高性能服务器” |
| 2026-11-16 16:24 | 扫码登录成功，公钥已安装；完成首次只读盘点（6 容器 / 5 套业务） |
