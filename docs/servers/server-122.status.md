# 122 多业务服务器（待命名） — 状态快照

> 自动生成：2026-11-16T16:24:29+0800 ｜ 服务器：`122.51.202.186` ｜ 登录：qr
> 本文件由 `scripts/server_ops.py refresh server-122` 生成，供详情文档引用。

```text
=== HOST ===
VM-0-14-ubuntu
PRETTY_NAME="Ubuntu 24.04.4 LTS"
NAME="Ubuntu"
VERSION_ID="24.04"
 16:24:29 up 37 days, 22:40,  1 user,  load average: 0.06, 0.01, 0.00
=== DISK ===
Filesystem      Size  Used Avail Use% Mounted on
/dev/vda2       266G   15G  241G   6% /
=== MEM ===
               total        used        free      shared  buff/cache   available
Mem:            15Gi       1.3Gi       5.1Gi       115Mi       9.2Gi        13Gi
Swap:          3.9Gi          0B       3.9Gi
=== DOCKER ===
NAMES              IMAGE                               STATUS                 PORTS
mediamtx-glasses   bluenviron/mediamtx:latest          Up 3 days              0.0.0.0:1935->1935/tcp, [::]:1935->1935/tcp
usr815r-relay      usr815r-relay:local                 Up 4 days (healthy)    0.0.0.0:8090->8090/tcp, [::]:8090->8090/tcp, 0.0.0.0:9100->9100/tcp, [::]:9100->9100/tcp
trout-cage-web     nginx:1.27-alpine                   Up 11 days (healthy)   0.0.0.0:8088->80/tcp, [::]:8088->80/tcp
beikao             beikao-system:latest                Up 4 weeks (healthy)   0.0.0.0:3000->3000/tcp, [::]:3000->3000/tcp
opt-backend-1      opt-backend                         Up 5 weeks (healthy)   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
opt-db-1           timescale/timescaledb:2.17.2-pg16   Up 5 weeks (healthy)   127.0.0.1:5432->5432/tcp
--- volumes ---
DRIVER    VOLUME NAME
local     opt_pgdata
--- networks ---
NETWORK ID     NAME                     DRIVER    SCOPE
fbe56ba18bde   bridge                   bridge    local
be0b5a37e580   host                     host      local
f72886bd3fa5   none                     null      local
867650469d78   opt_default              bridge    local
42be2b1ad294   shuatixiton_default      bridge    local
ff9786aee905   trout-cage-web_default   bridge    local
e67a0d23761f   usr815r-relay_default    bridge    local
=== PORTS ===
State  Recv-Q Send-Q Local Address:Port  Peer Address:PortProcess                                                  
LISTEN 0      4096         0.0.0.0:1935       0.0.0.0:*    users:(("docker-proxy",pid=3553137,fd=7))               
LISTEN 0      4096         0.0.0.0:22         0.0.0.0:*    users:(("sshd",pid=12560,fd=3),("systemd",pid=1,fd=210))
LISTEN 0      4096         0.0.0.0:9100       0.0.0.0:*    users:(("docker-proxy",pid=2192148,fd=7))               
LISTEN 0      4096       127.0.0.1:5432       0.0.0.0:*    users:(("docker-proxy",pid=27500,fd=7))                 
LISTEN 0      4096       127.0.0.1:45951      0.0.0.0:*    users:(("containerd",pid=21644,fd=14))                  
LISTEN 0      4096         0.0.0.0:3000       0.0.0.0:*    users:(("docker-proxy",pid=44209,fd=7))                 
LISTEN 0      4096   127.0.0.53%lo:53         0.0.0.0:*    users:(("systemd-resolve",pid=480,fd=15))               
LISTEN 0      4096         0.0.0.0:8000       0.0.0.0:*    users:(("docker-proxy",pid=727398,fd=7))                
LISTEN 0      4096         0.0.0.0:8088       0.0.0.0:*    users:(("docker-proxy",pid=199161,fd=7))                
LISTEN 0      4096         0.0.0.0:8090       0.0.0.0:*    users:(("docker-proxy",pid=2192121,fd=7))               
LISTEN 0      4096      127.0.0.54:53         0.0.0.0:*    users:(("systemd-resolve",pid=480,fd=17))               
LISTEN 0      4096            [::]:1935          [::]:*    users:(("docker-proxy",pid=3553145,fd=7))               
LISTEN 0      4096            [::]:22            [::]:*    users:(("sshd",pid=12560,fd=4),("systemd",pid=1,fd=211))
LISTEN 0      4096            [::]:9100          [::]:*    users:(("docker-proxy",pid=2192154,fd=7))               
LISTEN 0      4096            [::]:3000          [::]:*    users:(("docker-proxy",pid=44216,fd=7))                 
LISTEN 0      4096            [::]:8000          [::]:*    users:(("docker-proxy",pid=727405,fd=7))                
LISTEN 0      4096            [::]:8088          [::]:*    users:(("docker-proxy",pid=199167,fd=7))                
LISTEN 0      4096            [::]:8090          [::]:*    users:(("docker-proxy",pid=2192128,fd=7))
```
