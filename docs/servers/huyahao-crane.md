# 胡业浩吊车系统服务器（82.157.64.189）

> 最后更新：2026-11-16 ｜ 状态：**暂不接入（用户暂缓，2026-11-16）** ｜ 业务：胡业浩吊车系统
> 相关：[服务器清单](../服务器清单.md)、[server-ops 技能](../../.dsh/skills/server-ops/SKILL.md)

## 1. 服务器身份

| 项 | 值 | 状态 |
|---|---|---|
| 名称 | 胡业浩吊车系统服务器 | 用户提供 |
| 地址 | `82.157.64.189` | 已知 |
| 业务 | 胡业浩吊车系统 | 用户提供 |
| 登录方式 | SSH 密钥 | 用户提供 |
| 用户 | `root`（待确认） | 待确认 |
| 部署目录 | 待确认 | 未接入 |
| 域名/入口 | 待确认 | 未接入 |

## 2. 接入状态

2026-11-16 用本机默认公钥探测：

```text
ssh root@82.157.64.189
→ Permission denied (publickey,password)
```

结论：本机 `~/.ssh/id_ed25519` 未被该服务器授权，且没有可用的免密别名/私钥路径。**尚未登录，未做任何变更。**

## 3. 后续接入所需（暂缓）

用户已确认暂不接入；恢复时任选其一：

1. **提供已授权的私钥路径**（例如 `~/.ssh/huyahao_ed25519`），我把它写入 `servers/registry.json` 的 `identity`，再 `check`；
2. 把本机公钥加入该服务器：
   ```
   ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAINucGqLdmeeWkSdjw/Zv/+McHonkFMIGriP4hLL3YzCw goofy@ackerman-ugv
   ```
   然后 `./scripts/server_ops.py check huyahao-crane`；
3. 提供 SSH 别名（`~/.ssh/config` 中已有的 Host），我改用别名接入。

> 不要把 root 密码明文发到聊天；优先密钥。

## 4. 接入后要采集

- [ ] `hostname` / OS / 配置 / 磁盘 / 内存
- [ ] 全部容器、卷、监听端口、compose 项目
- [ ] 吊车系统部署目录、版本、启动方式、反向代理/域名
- [ ] 同机其他服务与端口占用
- [ ] 备份方式与现有备份
- [ ] 开机自启策略（restart policy / systemd）
- [ ] 写入本文件与 `servers/registry.json`

## 5. 红线

- 未确认业务容器前，不 stop/restart/rm 任何容器。
- 不执行 `docker compose down -v`、`docker volume rm`、`docker system prune -a`。
- 部署/升级前必须备份，并先获得用户确认。
- 不把密钥、密码、`.env` 写入仓库或聊天。

## 6. 变更记录

<!-- CHANGE_LOG -->

| 时间 | 事项 |
|---|---|
| 2026-11-16 | 用户确认暂不接入；保留待接入状态，后续提供密钥/公钥后再启用 |
| 2026-11-16 | 建立文档；默认公钥探测失败，等待密钥/公钥授权 |
