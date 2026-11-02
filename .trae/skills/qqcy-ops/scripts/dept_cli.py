#!/usr/bin/env python3
"""部门管理系统 CLI 客户端 — 零第三方依赖（仅 Python 3 标准库）。

供 AI 工具（Trae / Claude Code / Cursor 等）通过终端直接操作部门管理系统，
无需打开前端界面。所有输出为 UTF-8 JSON。

默认连接线上系统 http://43.142.109.125:8080（API 经 Nginx 暴露）；
本机开发调试用 --base-url http://localhost:9000。

配置优先级（高 → 低）：
  1. 命令行参数 --base-url / --username / --password
  2. 环境变量 DEPT_BASE_URL / DEPT_USERNAME / DEPT_PASSWORD
  3. 已缓存登录态 ~/.dept-copilot/auth.json（token）
  4. 配置文件 ~/.dept-copilot/config.json（login 成功后自动写入并 chmod 600，
     含 base_url/username/password，一次配置长期可用，也可手工维护）

示例：
  python3 dept_cli.py login
  python3 dept_cli.py health
  python3 dept_cli.py tasks --status in_progress
  python3 dept_cli.py set 12 --status done --progress "已通过验收"
  python3 dept_cli.py worklog "今日完成等保测评初测" --parse
  python3 dept_cli.py import tasks.json --dry-run
"""

from __future__ import annotations

import argparse
import difflib
import getpass
import json
import os
import stat
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

API_PREFIX = "/api"
CONFIG_DIR = Path.home() / ".dept-copilot"
AUTH_FILE = CONFIG_DIR / "auth.json"  # 登录态缓存（含 token，自动 0600）
CONFIG_FILE = CONFIG_DIR / "config.json"

STATUS = ("todo", "in_progress", "done", "blocked")
PRIORITY = ("low", "mid", "high", "urgent")


class ApiError(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.detail = detail
        super().__init__(f"{status or '网络'}：{detail}")


def die(msg: str, code: int = 1):
    print(f"错误：{msg}", file=sys.stderr)
    sys.exit(code)


def out(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except Exception as e:  # noqa: BLE001
        die(f"读取 {path} 失败：{e}")


def save_auth(data: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    AUTH_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        AUTH_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)  # 0600
    except OSError:
        pass


def save_credentials(cfg: dict) -> None:
    """登录成功后把连接信息与凭据合入 config.json（0600），一次配置长期可用。"""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    existing = load_json(CONFIG_FILE)
    existing.update({k: cfg[k] for k in ("base_url", "username", "password") if cfg.get(k)})
    CONFIG_FILE.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        CONFIG_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)  # 0600
    except OSError:
        pass


def prompt_missing_credentials(cfg: dict) -> dict:
    """在终端交互运行时补齐缺失的账号密码（首次运行场景）。"""
    if sys.stdin.isatty():
        if not cfg.get("username"):
            cfg["username"] = input("系统登录用户名：").strip()
        if not cfg.get("password"):
            cfg["password"] = getpass.getpass("系统登录密码：")
    return cfg


def resolve_config(args) -> dict:
    cfg = load_json(CONFIG_FILE)
    return {
        "base_url": (
            getattr(args, "base_url", None)
            or os.environ.get("DEPT_BASE_URL")
            or cfg.get("base_url")
            or "http://43.142.109.125:8080"
        ).rstrip("/"),
        "username": getattr(args, "username", None)
        or os.environ.get("DEPT_USERNAME")
        or cfg.get("username"),
        "password": getattr(args, "password", None)
        or os.environ.get("DEPT_PASSWORD")
        or cfg.get("password"),
    }


# ── HTTP ────────────────────────────────────────────────────────


def http(method: str, url: str, token: str | None = None, body: dict | list | None = None):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            detail = json.loads(raw).get("detail", raw)
        except Exception:  # noqa: BLE001
            detail = raw
        raise ApiError(e.code, detail)
    except urllib.error.URLError as e:
        raise ApiError(None, f"无法连接 {url}（{e.reason}）")


class Client:
    """携带登录态的 API 客户端；token 失效且已缓存密码时自动重登一次。"""

    def __init__(self, args):
        self.cfg = resolve_config(args)
        self.base_url = self.cfg["base_url"]
        auth = load_json(AUTH_FILE)
        self.token = auth.get("access_token") if auth.get("base_url") == self.base_url else None
        self.user = auth.get("user") if self.token else None

    def request(self, method: str, path: str, body: dict | list | None = None, _retry: bool = True):
        if not self.token:
            self._login()
        try:
            _, data = http(method, self.base_url + API_PREFIX + path, self.token, body)
            return data
        except ApiError as e:
            if e.status == 401 and _retry:
                self.token = None
                return self.request(method, path, body, _retry=False)
            raise

    def _login(self) -> None:
        self.cfg = prompt_missing_credentials(self.cfg)
        username, password = self.cfg.get("username"), self.cfg.get("password")
        if not username or not password:
            raise ApiError(
                401,
                "尚未登录且缺少账号密码。请在终端执行一次 login（会提示输入账号密码并自动保存，"
                "长期可用），或提供 --username/--password、环境变量 DEPT_USERNAME/DEPT_PASSWORD，"
                "或写入 " + str(CONFIG_FILE),
            )
        _, data = http(
            "POST",
            self.base_url + API_PREFIX + "/auth/login",
            None,
            {"username": username, "password": password},
        )
        self.token = data["access_token"]
        self.user = data["user"]
        save_auth(
            {
                "base_url": self.base_url,
                "access_token": self.token,
                "user": self.user,
                "saved_at": datetime.now().isoformat(timespec="seconds"),
            }
        )
        save_credentials(self.cfg)

    def users(self) -> list:
        """成员清单；staff 无权限列成员时退化为仅自己。"""
        try:
            return self.request("GET", "/users")
        except ApiError as e:
            if e.status == 403 and self.user:
                return [self.user]
            raise

    def enrich_tasks(self, tasks: list) -> list:
        """任务附上 assignee_name / creator_name，拉取即可确认负责人与协作人。"""
        names = {u["id"]: u["name"] for u in self.users()}
        for t in tasks:
            t["assignee_name"] = names.get(t["assignee_id"], str(t["assignee_id"]))
            t["creator_name"] = names.get(t["creator_id"], str(t["creator_id"]))
        return tasks


def resolve_name(users: list, name: str) -> int:
    """姓名解析：精确（姓名/用户名全拼）→ 模糊纠错。

    模糊匹配不自动采用——避免把错别字写进负责人/协作人字段；
    未精确命中时抛 LookupError 并列出最接近的候选，由调用方向用户确认。
    """
    stripped = (name or "").strip()
    by_name = {u["name"]: u["id"] for u in users}
    if stripped in by_name:
        return by_name[stripped]
    for u in users:
        if u["username"] == stripped:  # 用户名（姓名全拼）兜底
            return u["id"]
    close = difflib.get_close_matches(stripped, list(by_name), n=3, cutoff=0.5)
    hint = f"，最接近的成员：{'、'.join(close)}" if close else "（无相似姓名）"
    raise LookupError(f"找不到成员「{name}」{hint}")


# ── 子命令 ──────────────────────────────────────────────────────


def cmd_health(args):
    try:
        _, data = http("GET", resolve_config(args)["base_url"] + API_PREFIX + "/health")
        out({"ok": True, "backend": data})
    except ApiError as e:
        die(f"后端不可达：{e.detail}")


def cmd_login(args):
    cfg = prompt_missing_credentials(resolve_config(args))
    if not cfg["username"] or not cfg["password"]:
        die(
            "缺少账号或密码。请在终端运行 login（会提示输入并自动保存，长期可用），"
            "或用 --username/--password、环境变量 DEPT_USERNAME/DEPT_PASSWORD，或写入 " + str(CONFIG_FILE)
        )
    try:
        _, data = http(
            "POST",
            cfg["base_url"] + API_PREFIX + "/auth/login",
            None,
            {"username": cfg["username"], "password": cfg["password"]},
        )
    except ApiError as e:
        die(f"登录失败（{e.status}）：{e.detail}")
    save_auth(
        {
            "base_url": cfg["base_url"],
            "access_token": data["access_token"],
            "user": data["user"],
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }
    )
    save_credentials(cfg)
    out({"ok": True, "base_url": cfg["base_url"], "user": data["user"], "saved": str(CONFIG_FILE)})


def cmd_whoami(args):
    out(Client(args).request("GET", "/auth/me"))


def cmd_members(args):
    out(Client(args).request("GET", "/users"))


def cmd_tasks(args):
    c = Client(args)
    qs = []
    if args.status:
        if args.status not in STATUS:
            die(f"无效状态 {args.status}，可选：{'/'.join(STATUS)}")
        qs.append(f"status={args.status}")
    if args.archived:
        qs.append("archived=true")
    tasks = c.request("GET", "/tasks" + ("?" + "&".join(qs) if qs else ""))
    if args.assignee:
        try:
            uid = resolve_name(c.users(), args.assignee)
        except LookupError as e:
            die(str(e))
        tasks = [t for t in tasks if t["assignee_id"] == uid]
    out(c.enrich_tasks(tasks))


def cmd_task(args):
    c = Client(args)
    tasks = c.request("GET", "/tasks")
    for t in tasks:
        if t["id"] == args.id:
            out(c.enrich_tasks([t])[0])
            return
    die(f"任务 #{args.id} 不存在或不在当前可见范围（存档任务请加 --archived 查询）")


def cmd_changes(args):
    out(Client(args).request("GET", f"/tasks/{args.id}/changes"))


def cmd_archive(args):
    out(Client(args).request("POST", f"/tasks/{args.id}/archive"))


def cmd_reopen(args):
    out(Client(args).request("POST", f"/tasks/{args.id}/reopen"))


def cmd_set(args):
    c = Client(args)
    body: dict = {}
    if args.status:
        if args.status not in STATUS:
            die(f"无效状态 {args.status}，可选：{'/'.join(STATUS)}")
        body["status"] = args.status
    if args.priority:
        if args.priority not in PRIORITY:
            die(f"无效优先级 {args.priority}，可选：{'/'.join(PRIORITY)}")
        body["priority"] = args.priority
    if args.progress is not None:
        body["progress"] = args.progress
    if args.desc is not None:
        body["description"] = args.desc
    if args.title:
        body["title"] = args.title
    if args.due:
        body["due_date"] = args.due
    if args.assignee:
        try:
            body["assignee_id"] = resolve_name(c.users(), args.assignee)
        except LookupError as e:
            die(str(e))
    if not body:
        die("未提供要修改的字段（--status/--priority/--progress/--desc/--title/--due/--assignee 至少一个）")
    out(c.request("PATCH", f"/tasks/{args.id}", body))


def cmd_worklog(args):
    c = Client(args)
    body = {"log_date": args.date or datetime.now().strftime("%Y-%m-%d"), "content": args.content}
    log = c.request("POST", "/worklogs", body)
    if args.parse:
        log = c.request("POST", f"/worklogs/{log['id']}/parse")
    out(log)


def cmd_worklogs(args):
    c = Client(args)
    qs = []
    if args.month:
        qs.append(f"month={args.month}")
    if args.user:
        try:
            uid = resolve_name(c.users(), args.user)
        except LookupError as e:
            die(str(e))
        qs.append(f"user_id={uid}")
    out(c.request("GET", "/worklogs" + ("?" + "&".join(qs) if qs else "")))


def cmd_create(args):
    c = Client(args)
    users = c.users()
    if args.assignee:
        try:
            aid = resolve_name(users, args.assignee)
        except LookupError as e:
            die(str(e))
    else:
        if not c.user:
            die("无法确定负责人，请用 --assignee 指定")
        aid = c.user["id"]  # 默认建给自己
    if args.priority and args.priority not in PRIORITY:
        die(f"无效优先级 {args.priority}，可选：{'/'.join(PRIORITY)}")
    body = {
        "title": args.title,
        "description": args.desc or "",
        "assignee_id": aid,
        "priority": args.priority or "mid",
        "due_date": args.due,
    }
    if args.collaborator:
        try:
            cids = [resolve_name(users, n) for n in args.collaborator]
        except LookupError as e:
            die(f"协作人{e}")
        body["collaborator_ids"] = [x for x in cids if x != aid]
    out(c.request("POST", "/tasks", body))


def cmd_import(args):
    c = Client(args)
    try:
        items = json.loads(Path(args.file).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        die(f"读取 {args.file} 失败：{e}")
    if not isinstance(items, list):
        die("导入文件顶层必须是 JSON 数组")
    users = c.users()

    plan = []
    for i, it in enumerate(items, start=1):
        title = (it.get("title") or "").strip()
        if not title:
            die(f"第 {i} 条缺少 title")
        try:
            aid = resolve_name(users, it.get("assignee_name") or "")
        except LookupError as e:
            die(f"第 {i} 条负责人：{e}")
        status = it.get("status") or "todo"
        priority = it.get("priority") or "mid"
        if status not in STATUS:
            die(f"第 {i} 条 status 非法：{status}，可选：{'/'.join(STATUS)}")
        if priority not in PRIORITY:
            die(f"第 {i} 条 priority 非法：{priority}，可选：{'/'.join(PRIORITY)}")
        try:
            cids = [resolve_name(users, n) for n in it.get("collaborator_names", [])]
        except LookupError as e:
            die(f"第 {i} 条协作人：{e}")
        cids = [x for x in cids if x != aid]  # 协作人去重且不与负责人重复
        plan.append(
            {
                "title": title,
                "description": it.get("description") or "",
                "assignee_id": aid,
                "collaborator_ids": cids,
                "priority": priority,
                "due_date": it.get("due_date"),
                "status": status,
            }
        )

    if args.dry_run:
        out({"ok": True, "mode": "dry-run", "count": len(plan), "plan": plan})
        return

    created, failed = [], []
    for p in plan:
        body = {k: v for k, v in p.items() if k != "status"}
        try:
            # API 按负责人+协作人各建一条，返回数组
            for t in c.request("POST", "/tasks", body):
                if p["status"] != "todo":  # 创建接口不收 status，创建后补改
                    t = c.request("PATCH", f"/tasks/{t['id']}", {"status": p["status"]})
                created.append(
                    {"id": t["id"], "title": t["title"], "assignee_id": t["assignee_id"], "status": t["status"]}
                )
        except ApiError as e:
            failed.append({"title": p["title"], "error": str(e)})
    out(
        {
            "ok": not failed,
            "created": len(created),
            "failed": failed,
            "items": created,
        }
    )


def cmd_dashboard(args):
    out(Client(args).request("GET", "/dashboard/summary"))


def cmd_reports(args):
    out(Client(args).request("GET", "/reports"))


def cmd_report_gen(args):
    if args.kind not in ("weekly", "midweek"):
        die("kind 只能是 weekly 或 midweek")
    out(Client(args).request("POST", "/reports/generate", {"kind": args.kind}))


# ── 参数解析 ────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="部门管理系统 CLI 客户端（免前端操作）")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--base-url", help="后端地址，默认线上 http://43.142.109.125:8080")
    common.add_argument("--username", help="登录用户名")
    common.add_argument("--password", help="登录密码")

    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, func, help_text):
        sp = sub.add_parser(name, parents=[common], help=help_text)
        sp.set_defaults(func=func)
        return sp

    add("health", cmd_health, "探测后端是否可达（免登录）")
    add("login", cmd_login, "登录并缓存 token")
    add("whoami", cmd_whoami, "查看当前登录身份")
    add("members", cmd_members, "成员清单（姓名 → id）")
    add("dashboard", cmd_dashboard, "看板汇总统计")
    add("reports", cmd_reports, "阶段总结列表")
    add("changes", cmd_changes, "任务改动时间线").add_argument("id", type=int)
    add("archive", cmd_archive, "已完成任务移入存档（仅 done，管理者）").add_argument("id", type=int)
    add("reopen", cmd_reopen, "存档任务重新下发为待开始（管理者）").add_argument("id", type=int)
    add("task", cmd_task, "单条任务详情").add_argument("id", type=int)
    sp = add("create", cmd_create, "新建任务（默认负责人为自己）")
    sp.add_argument("title")
    sp.add_argument("--assignee", help="负责人姓名（管理侧）")
    sp.add_argument("--collaborator", action="append", help="协作人姓名，可多次")
    sp.add_argument("--desc", help="任务详情")
    sp.add_argument("--priority", choices=PRIORITY)
    sp.add_argument("--due", help="截止日期 YYYY-MM-DD")
    add("report-gen", cmd_report_gen, "生成阶段总结（管理者）").add_argument(
        "--kind", required=True, choices=["weekly", "midweek"]
    )

    sp = add("tasks", cmd_tasks, "拉取任务清单（默认非存档）")
    sp.add_argument("--status", choices=STATUS)
    sp.add_argument("--assignee", help="按负责人姓名过滤")
    sp.add_argument("--archived", action="store_true", help="查看存档区")

    sp = add("set", cmd_set, "修改任务字段（状态/优先级/进展等）")
    sp.add_argument("id", type=int)
    sp.add_argument("--status", choices=STATUS)
    sp.add_argument("--priority", choices=PRIORITY)
    sp.add_argument("--progress", help="进展叙述（补充汇报）")
    sp.add_argument("--desc", help="任务详情")
    sp.add_argument("--title")
    sp.add_argument("--due", help="截止日期 YYYY-MM-DD")
    sp.add_argument("--assignee", help="改派负责人（姓名）")

    sp = add("worklog", cmd_worklog, "提交工作日志/汇报")
    sp.add_argument("content")
    sp.add_argument("--date", help="日志日期 YYYY-MM-DD，默认今天")
    sp.add_argument("--parse", action="store_true", help="提交后触发系统 AI 解析")

    sp = add("worklogs", cmd_worklogs, "查询工作日志")
    sp.add_argument("--month", help="按月过滤 YYYY-MM")
    sp.add_argument("--user", help="按成员姓名过滤（管理侧）")

    sp = add("import", cmd_import, "批量导入任务到数据库（JSON 数组文件）")
    sp.add_argument("file")
    sp.add_argument("--dry-run", action="store_true", help="只校验并打印计划，不写入")

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except ApiError as e:
        die(str(e))


if __name__ == "__main__":
    main()
