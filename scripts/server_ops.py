#!/usr/bin/env python3
"""多服务器接入 / 状态刷新 / 变更记录（DSH 用）。

服务器清单：servers/registry.json
每台服务器详情：docs/servers/<id>.md
状态快照：docs/servers/<id>.status.md（refresh 生成）

用法：
  ./scripts/server_ops.py list
  ./scripts/server_ops.py check <id|name|ip>
  ./scripts/server_ops.py status <id|name|ip>
  ./scripts/server_ops.py inventory <id|name|ip>
  ./scripts/server_ops.py logs <id> <container> [lines]
  ./scripts/server_ops.py refresh <id>
  ./scripts/server_ops.py record <id> "变更说明"
  ./scripts/server_ops.py qr <id>        # 扫码登录 → 安装公钥 → 自动 refresh
  ./scripts/server_ops.py shell <id>

原则：默认只读；部署/重启/改配置必须由用户确认后，按该服务器详情文档执行并 record。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "servers" / "registry.json"
STATUS_DIR = ROOT / "docs" / "servers"
QR_DIR = ROOT / ".dev"
PUBKEY = (Path.home() / ".ssh" / "id_ed25519.pub")
QR_RE = re.compile(r"https://up\.yd\.qcloud\.com/qr/\S+")


def now() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")


def load() -> dict:
    if not REGISTRY.exists():
        sys.exit(f"找不到服务器清单：{REGISTRY}")
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def save(data: dict) -> None:
    data["updated_at"] = now()
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def find(data: dict, key: str) -> dict:
    key_l = key.lower()
    for s in data["servers"]:
        if key_l in {s["id"].lower(), s["name"].lower(), s["host"].lower()}:
            return s
    matches = [s for s in data["servers"] if key_l in s["name"].lower() or key_l in s["id"].lower()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        sys.exit("匹配到多台服务器：" + "、".join(s["id"] for s in matches))
    sys.exit(f"未知服务器：{key}（用 list 查看）")


def ssh_base(server: dict) -> list[str]:
    args = [
        "ssh", "-q",
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=10",
        "-o", "UpdateHostKeys=no",
        "-p", str(server.get("port", 22)),
    ]
    ident = (server.get("identity") or "").strip()
    if ident and not ident.startswith("待"):
        path = Path(ident).expanduser()
        if path.exists():
            args += ["-i", str(path)]
    args.append(f"{server.get('user', 'root')}@{server['host']}")
    return args


def run_ssh(server: dict, remote: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(ssh_base(server) + [remote], capture_output=True, text=True, timeout=timeout)


def require_ssh(server: dict) -> None:
    p = run_ssh(server, "echo SSH_OK; hostname", timeout=20)
    if p.returncode != 0 or "SSH_OK" not in p.stdout:
        hint = "扫码登录：./scripts/server_ops.py qr " + server["id"] if server.get("auth") == "qr" else "检查密钥/身份文件，或把本机公钥加入该服务器"
        sys.exit(f"SSH 不可用：{server['name']} ({server['host']})\n{hint}\n{p.stderr.strip()}")


def base_inventory(server: dict) -> str:
    return r'''
echo "=== HOST ==="; hostname; cat /etc/os-release 2>/dev/null | head -3; uptime
echo "=== DISK ==="; df -h / 2>/dev/null
echo "=== MEM ==="; free -h 2>/dev/null
echo "=== DOCKER ==="
if command -v docker >/dev/null 2>&1; then
  docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"
  echo "--- volumes ---"; docker volume ls
  echo "--- networks ---"; docker network ls
else
  echo "docker: 未安装"
fi
echo "=== PORTS ==="; (ss -tlnp 2>/dev/null || netstat -tlnp 2>/dev/null) | head -25
'''


def cmd_list(_: argparse.Namespace) -> None:
    data = load()
    print(f"{'ID':<16} {'名称':<24} {'地址':<18} {'登录':<6} {'版本':<8} {'最后核查':<22} 业务")
    for s in data["servers"]:
        print(f"{s['id']:<16} {s['name']:<24} {s['host']:<18} {s.get('auth',''):<6} {str(s.get('version') or '待确认'):<8} {str(s.get('last_checked') or '未核查'):<22} {s.get('business','')}")


def cmd_show(args: argparse.Namespace) -> None:
    s = find(load(), args.key)
    print(json.dumps(s, ensure_ascii=False, indent=2))


def cmd_check(args: argparse.Namespace) -> None:
    s = find(load(), args.key)
    p = run_ssh(s, "echo SSH_OK; hostname; id", timeout=25)
    if p.returncode == 0 and "SSH_OK" in p.stdout:
        print(p.stdout.strip())
        print("SSH：OK")
        return
    hint = "./scripts/server_ops.py qr " + s["id"] if s.get("auth") == "qr" else "需要可用密钥或把本机公钥加入服务器"
    print(p.stderr.strip())
    sys.exit(f"SSH 不可用：{s['name']}；{hint}")


def cmd_status(args: argparse.Namespace) -> None:
    s = find(load(), args.key)
    require_ssh(s)
    remote = base_inventory(s)
    status_cmd = (s.get("status_cmd") or "").strip()
    if status_cmd:
        remote += f"\necho '=== BUSINESS ==='; {status_cmd}\n"
    p = run_ssh(s, remote, timeout=90)
    print(p.stdout)
    if p.returncode != 0:
        print(p.stderr, file=sys.stderr)
        sys.exit(p.returncode)


def cmd_inventory(args: argparse.Namespace) -> None:
    cmd_status(args)


def cmd_logs(args: argparse.Namespace) -> None:
    s = find(load(), args.key)
    require_ssh(s)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", args.container):
        sys.exit("容器名不合法")
    lines = max(1, min(int(args.lines), 500))
    p = run_ssh(s, f"docker logs {args.container} --tail {lines} 2>&1", timeout=60)
    print(p.stdout)
    sys.exit(p.returncode)


def write_snapshot(server: dict, content: str) -> Path:
    STATUS_DIR.mkdir(parents=True, exist_ok=True)
    path = STATUS_DIR / f"{server['id']}.status.md"
    stamp = now()
    body = (
        f"# {server['name']} — 状态快照\n\n"
        f"> 自动生成：{stamp} ｜ 服务器：`{server['host']}` ｜ 登录：{server.get('auth')}\n"
        f"> 本文件由 `scripts/server_ops.py refresh {server['id']}` 生成，供详情文档引用。\n\n"
        "```text\n" + content.strip() + "\n```\n"
    )
    path.write_text(body, encoding="utf-8")
    return path


def cmd_refresh(args: argparse.Namespace) -> None:
    data = load()
    s = find(data, args.key)
    require_ssh(s)
    remote = base_inventory(s)
    status_cmd = (s.get("status_cmd") or "").strip()
    if status_cmd:
        remote += f"\necho '=== BUSINESS ==='; {status_cmd}\n"
    p = run_ssh(s, remote, timeout=90)
    if p.returncode != 0:
        print(p.stderr, file=sys.stderr)
        sys.exit(p.returncode)
    path = write_snapshot(s, p.stdout)
    s["last_checked"] = now()
    s["status_snapshot"] = str(path.relative_to(ROOT))
    s["notes"] = (s.get("notes") or "").strip()
    save(data)
    print(p.stdout)
    print(f"\n已更新：{path.relative_to(ROOT)}；registry.last_checked={s['last_checked']}")


def cmd_record(args: argparse.Namespace) -> None:
    data = load()
    s = find(data, args.key)
    doc = ROOT / s["status_doc"]
    if not doc.exists():
        sys.exit(f"详情文档不存在：{doc}")
    lines = doc.read_text(encoding="utf-8").splitlines()
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    row = f"| {stamp} | {args.message.strip()} |"
    marker = "<!-- CHANGE_LOG -->"
    if marker in lines:
        idx = lines.index(marker)
        # 找到 marker 之后的表格分隔行，插在分隔行之后
        insert_at = None
        for i in range(idx + 1, min(idx + 8, len(lines))):
            if lines[i].strip().startswith("|---") or lines[i].strip().startswith("| ---"):
                insert_at = i + 1
                break
        if insert_at is None:
            insert_at = idx + 1
            lines[insert_at:insert_at] = ["", "| 时间 | 事项 |", "|---|---|", row]
        else:
            lines.insert(insert_at, row)
    else:
        lines += ["", "## 变更记录", "", marker, "", "| 时间 | 事项 |", "|---|---|", row]
    doc.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"已记录到 {doc.relative_to(ROOT)}：{args.message}")


def cmd_qr(args: argparse.Namespace) -> None:
    data = load()
    s = find(data, args.key)
    if s.get("auth") != "qr":
        sys.exit(f"{s['name']} 不是扫码登录（auth={s.get('auth')}）")
    try:
        key = PUBKEY.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        sys.exit(f"找不到公钥：{PUBKEY}")
    remote = (
        "mkdir -p /root/.ssh && chmod 700 /root/.ssh && "
        "touch /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys && "
        f"(grep -qF '{key}' /root/.ssh/authorized_keys || echo '{key}' >> /root/.ssh/authorized_keys) && "
        "echo KEY_INSTALLED; echo '=== HOST ==='; hostname; id; "
        "echo '=== OS ==='; cat /etc/os-release 2>/dev/null | head -3; "
        "echo '=== DOCKER ==='; docker ps -a --format 'table {{.Names}}\\t{{.Image}}\\t{{.Status}}\\t{{.Ports}}' 2>&1; "
        "echo '=== DIRS ==='; ls -la /root /opt /data 2>&1 | head -40"
    )
    cmd = [
        "ssh", "-tt", "-o", "ConnectTimeout=10",
        "-o", "PreferredAuthentications=keyboard-interactive",
        "-o", "NumberOfPasswordPrompts=1",
        f"{s.get('user', 'root')}@{s['host']}", remote,
    ]
    print(f"开始扫码登录：{s['name']} ({s['host']})", flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    url = None
    out_lines: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        out_lines.append(line)
        if url is None:
            m = QR_RE.search(line)
            if m:
                url = m.group(0)
                QR_DIR.mkdir(parents=True, exist_ok=True)
                img = QR_DIR / f"qr-{s['id']}.png"
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
                    img.write_bytes(urllib.request.urlopen(req, timeout=10).read())
                    print(f"QR_URL={url}", flush=True)
                    print(f"QR_IMAGE={img}", flush=True)
                except Exception as exc:  # noqa: BLE001
                    print(f"二维码下载失败：{exc}；请手动打开 {url}", flush=True)
    rc = proc.wait()
    print("".join(out_lines[-40:]))
    if rc != 0:
        sys.exit(f"扫码登录失败/超时（exit {rc}）")
    print("扫码登录成功，公钥已安装。")
    cmd_refresh(argparse.Namespace(key=s["id"]))



def cmd_db(args: argparse.Namespace) -> None:
    s = find(load(), args.key)
    require_ssh(s)
    container = (s.get("db_container") or "").strip()
    db_path = (s.get("db_path") or "").strip()
    if not container or not db_path:
        sys.exit(f"{s['name']} 未配置 db_container/db_path")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", container):
        sys.exit("容器名不合法")
    remote = (
        f"docker exec -i {container} python - <<'PY'\n"
        "import sqlite3\n"
        f"c = sqlite3.connect('file:{db_path}?mode=ro', uri=True)\n"
        "for t in ('users','tasks','task_change_logs','worklogs','period_reports','performance_reviews','knowledge_items','knowledge_files','system_configs','user_ai_configs','weather_reports'):\n"
        "    try:\n"
        "        print(t + ':', c.execute('select count(*) from ' + t).fetchone()[0])\n"
        "    except Exception as exc:\n"
        "        print(t, 'ERR', exc)\n"
        "print('tasks_by_status:', c.execute('select status,count(*) from tasks group by status').fetchall())\n"
        "print('latest_task:', c.execute('select max(updated_at) from tasks').fetchone()[0])\n"
        "PY\n"
    )
    p = run_ssh(s, remote, timeout=60)
    print(p.stdout)
    if p.returncode != 0:
        print(p.stderr, file=sys.stderr)
        sys.exit(p.returncode)


def cmd_backup(args: argparse.Namespace) -> None:
    data = load()
    s = find(data, args.key)
    cmd = (s.get("backup_cmd") or "").strip()
    if not cmd:
        sys.exit(f"{s['name']} 未配置 backup_cmd")
    if not args.yes:
        sys.exit("备份会写入服务器，请确认后加 --yes：" + f"./scripts/server_ops.py backup {s['id']} --yes")
    require_ssh(s)
    p = run_ssh(s, cmd, timeout=300)
    print(p.stdout)
    if p.returncode != 0:
        print(p.stderr, file=sys.stderr)
        sys.exit(p.returncode)
    cmd_record(argparse.Namespace(key=s["id"], message="执行数据库备份（server_ops.py backup）"))
    cmd_refresh(argparse.Namespace(key=s["id"]))


def cmd_shell(args: argparse.Namespace) -> None:
    s = find(load(), args.key)
    os_exec = ["ssh", "-t", "-o", "ConnectTimeout=10", "-o", "UpdateHostKeys=no"]
    ident = (s.get("identity") or "").strip()
    if ident and not ident.startswith("待"):
        path = Path(ident).expanduser()
        if path.exists():
            os_exec += ["-i", str(path)]
    os_exec += ["-p", str(s.get("port", 22)), f"{s.get('user', 'root')}@{s['host']}"]
    raise SystemExit(subprocess.call(os_exec))


def main() -> None:
    parser = argparse.ArgumentParser(description="多服务器接入与状态管理")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list"); p.set_defaults(func=cmd_list)
    p = sub.add_parser("show"); p.add_argument("key"); p.set_defaults(func=cmd_show)
    p = sub.add_parser("check"); p.add_argument("key"); p.set_defaults(func=cmd_check)
    p = sub.add_parser("status"); p.add_argument("key"); p.set_defaults(func=cmd_status)
    p = sub.add_parser("inventory"); p.add_argument("key"); p.set_defaults(func=cmd_inventory)
    p = sub.add_parser("logs"); p.add_argument("key"); p.add_argument("container"); p.add_argument("lines", nargs="?", default="80"); p.set_defaults(func=cmd_logs)
    p = sub.add_parser("refresh"); p.add_argument("key"); p.set_defaults(func=cmd_refresh)
    p = sub.add_parser("record"); p.add_argument("key"); p.add_argument("message"); p.set_defaults(func=cmd_record)
    p = sub.add_parser("db"); p.add_argument("key"); p.set_defaults(func=cmd_db)
    p = sub.add_parser("backup"); p.add_argument("key"); p.add_argument("--yes", action="store_true"); p.set_defaults(func=cmd_backup)
    p = sub.add_parser("qr"); p.add_argument("key"); p.set_defaults(func=cmd_qr)
    p = sub.add_parser("shell"); p.add_argument("key"); p.set_defaults(func=cmd_shell)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
