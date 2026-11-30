# 大工测试服务器 — 状态快照

> 自动生成：2026-11-30T11:38:38+0800 ｜ 服务器：`43.142.109.125` ｜ 登录：key
> 本文件由 `scripts/server_ops.py refresh dagong-test` 生成，供详情文档引用。

```text
=== HOST ===
VM-0-11-ubuntu
PRETTY_NAME="Ubuntu 24.04.4 LTS"
NAME="Ubuntu"
VERSION_ID="24.04"
 11:38:38 up 77 days, 6 min,  1 user,  load average: 0.63, 0.52, 0.21
=== DISK ===
Filesystem      Size  Used Avail Use% Mounted on
/dev/vda2        40G   13G   25G  34% /
=== MEM ===
               total        used        free      shared  buff/cache   available
Mem:           1.9Gi       922Mi       521Mi        40Mi       755Mi       1.0Gi
Swap:          1.9Gi       306Mi       1.6Gi
=== DOCKER ===
NAMES             IMAGE                               STATUS                  PORTS
bmms-frontend-1   bmms-frontend                       Up About a minute       0.0.0.0:8080->80/tcp, [::]:8080->80/tcp
bmms-backend-1    bmms-backend                        Up About a minute       0.0.0.0:9000->9000/tcp, [::]:9000->9000/tcp
opt-backend-1     opt-backend                         Up 7 weeks (healthy)    0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
portainer         portainer/portainer-ce:latest       Up 7 weeks              8000/tcp, 9443/tcp, 0.0.0.0:9443->9000/tcp, [::]:9443->9000/tcp
opt-db-1          timescale/timescaledb:2.17.2-pg16   Up 2 months (healthy)   127.0.0.1:5432->5432/tcp
--- volumes ---
DRIVER    VOLUME NAME
local     bmms_backend-data
local     dept-console_backend-data
local     opt_pgdata
--- networks ---
NETWORK ID     NAME           DRIVER    SCOPE
cabdb4240796   bmms_default   bridge    local
1604a280997f   bridge         bridge    local
c8d01badb451   host           host      local
82c5eff5be3a   none           null      local
d026b8f951d3   opt_default    bridge    local
=== PORTS ===
State  Recv-Q Send-Q Local Address:Port  Peer Address:PortProcess                                                 
LISTEN 0      4096   127.0.0.53%lo:53         0.0.0.0:*    users:(("systemd-resolve",pid=573,fd=15))              
LISTEN 0      4096         0.0.0.0:8080       0.0.0.0:*    users:(("docker-proxy",pid=3583711,fd=7))              
LISTEN 0      4096      127.0.0.54:53         0.0.0.0:*    users:(("systemd-resolve",pid=573,fd=17))              
LISTEN 0      4096         0.0.0.0:8000       0.0.0.0:*    users:(("docker-proxy",pid=2957026,fd=7))              
LISTEN 0      4096       127.0.0.1:5432       0.0.0.0:*    users:(("docker-proxy",pid=19733,fd=7))                
LISTEN 0      4096         0.0.0.0:9000       0.0.0.0:*    users:(("docker-proxy",pid=3583606,fd=7))              
LISTEN 0      4096         0.0.0.0:9443       0.0.0.0:*    users:(("docker-proxy",pid=2205668,fd=7))              
LISTEN 0      4096       127.0.0.1:39461      0.0.0.0:*    users:(("containerd",pid=8939,fd=13))                  
LISTEN 0      4096         0.0.0.0:22         0.0.0.0:*    users:(("sshd",pid=3341,fd=3),("systemd",pid=1,fd=114))
LISTEN 0      4096            [::]:8080          [::]:*    users:(("docker-proxy",pid=3583717,fd=7))              
LISTEN 0      4096            [::]:8000          [::]:*    users:(("docker-proxy",pid=2957031,fd=7))              
LISTEN 0      4096            [::]:9000          [::]:*    users:(("docker-proxy",pid=3583612,fd=7))              
LISTEN 0      4096            [::]:9443          [::]:*    users:(("docker-proxy",pid=2205674,fd=7))              
LISTEN 0      4096            [::]:22            [::]:*    users:(("sshd",pid=3341,fd=4),("systemd",pid=1,fd=117))
=== BUSINESS ===
VERSION: 0.7.1
NAME              IMAGE           COMMAND                  SERVICE    CREATED              STATUS              PORTS
bmms-backend-1    bmms-backend    "/app/docker-entrypo…"   backend    About a minute ago   Up About a minute   0.0.0.0:9000->9000/tcp, [::]:9000->9000/tcp
bmms-frontend-1   bmms-frontend   "/docker-entrypoint.…"   frontend   About a minute ago   Up About a minute   0.0.0.0:8080->80/tcp, [::]:8080->80/tcp
```
