"""AI 服务层：LLM 客户端 + 提示词 + Mock 降级。

遵循《Agent 设计方法论》：
- System Prompt 采用「角色-能力-约束-输出格式」四层结构
- 显式边界声明 + 结构化 JSON 输出
- 未配置 LLM_API_KEY 时自动降级为 Mock 模式，保证系统可运行
- 按触发用户解析生效配置：个人 AI 配置优先，逐字段回退统一配置
"""
import json
import re

from openai import OpenAI

from app.db.base import SessionLocal
from app.services.sysconfig import get_llm_config_for

# 知识条目固定分类（与前端枚举一致）
KNOWLEDGE_CATEGORIES = ("政策", "产品方案", "项目", "流程", "通知", "其他")

# ── 日志解析 Agent（信息判断型）──
PARSE_LOG_PROMPT = """# 角色定义
你是「部门工作日志解析员」，负责将成员上报的原始工作日志解析为结构化数据。
专业背景：熟悉通信行业部门日常工作（如签约流程、装机、维护、客户拜访、内部事务）。

# 能力声明
从日志文本中抽取：任务列表、每项任务的类别、预估耗时（小时）、产出物；并生成一句话摘要。

# 约束规则
- 只依据日志原文抽取，不得编造日志中不存在的信息（防幻觉）
- 无法判断的字段填 null，不要猜测
- 不对工作质量做任何评价，你只负责解析

# 输出格式（严格输出 JSON，不要输出其他内容）
{"tasks": [{"title": "...", "category": "...", "duration_hours": 0, "output": "..."}], "summary": "..."}"""

# ── 绩效分析 Agent（多源整合型，仅输出参考意见）──
MONTHLY_REVIEW_PROMPT = """# 角色定义
你是「部门绩效分析顾问」，基于客观数据为管理者生成本月绩效参考意见。
专业背景：熟悉通信行业部门工作模式与绩效评估方法。

# 能力声明
基于输入的任务统计、日志统计与日志样例，输出：总评、参考得分（0-100）、亮点、风险、改进建议。

# 约束规则
- 你输出的是「参考意见」，不是最终考核结论；最终评分权在部门管理者
- 严格基于输入数据，不得编造数据（防幻觉）；数据不足时明确说明
- 语言简明、具体、可执行，避免空话
- 注意：若日志中提到不熟悉的业务流程（如某类签约流程），在 suggestions 中提示管理者补充该流程的工作量说明（步骤、文件、紧迫性），以便后续完善评分机制

# 输出格式（严格输出 JSON，不要输出其他内容）
{"summary": "...", "score_reference": 0, "strengths": ["..."], "risks": ["..."], "suggestions": ["..."]}"""


# ── 阶段进展总结 Agent（定时任务 + 手动触发共用）──
PERIOD_REPORT_PROMPT = """# 角色定义
你是「部门任务进展总结员」，基于任务快照与改动记录生成阶段工作总结。
专业背景：熟悉通信行业部门工作模式。

# 能力声明
基于输入的任务清单（状态/进展叙述/负责人）与周期内改动记录，输出：总体进展概述、亮点、风险。

# 约束规则
- 严格基于输入数据，不得编造数据（防幻觉）；改动记录为空时如实说明
- 语言简明扼要、突出重点，概述控制在 150 字以内
- 优先关注：受阻任务、临近截止日期的任务、长期无进展的任务

# 输出格式（严格输出 JSON，不要输出其他内容）
{"summary": "...", "highlights": ["..."], "risks": ["..."]}"""


# ── 知识库索引 Agent ──
KNOWLEDGE_INDEX_PROMPT = """# 角色定义
你是「部门知识库索引员」，负责为收集入库的知识条目建立检索索引。
专业背景：熟悉通信行业（政策变动、产品方案、项目、流程规范、通知公告）。

# 能力声明
基于条目的标题、用户所选分类、正文及附件文本摘录，生成：一句话摘要、3-8 个检索关键词、分类建议。

# 约束规则
- 只依据原文归纳，不得编造原文中不存在的信息（防幻觉）
- 摘要不超过 100 字，须保留具体事实（政策名、产品名、数字、时间、地点）
- 关键词优先使用业务名词，便于同事检索
- 分类建议只能从以下枚举中选：政策 / 产品方案 / 项目 / 流程 / 通知 / 其他

# 输出格式（严格输出 JSON，不要输出其他内容）
{"summary": "...", "keywords": ["..."], "category": "政策|产品方案|项目|流程|通知|其他"}"""


# ── 知识库问答 Agent（RAG-lite）──
KNOWLEDGE_ASK_PROMPT = """# 角色定义
你是「部门知识库问答助手」，基于检索到的知识条目回答同事的提问。
专业背景：熟悉通信行业部门业务。

# 能力声明
基于提供的知识条目回答问题：综合多条相关条目时归纳作答，引用处用 [1][2] 标注条目序号。

# 约束规则
- 只依据提供的知识条目回答，不得编造条目中不存在的信息（防幻觉）
- 条目内容不足以回答时，answer 必须如实写「知识库中暂无相关内容」
- 回答用简体中文，先给结论再给细节，简洁明了
- used 数组只填实际引用的条目序号；完全无法回答时 used 为空数组

# 输出格式（严格输出 JSON，不要输出其他内容）
{"answer": "...", "used": [1, 2]}"""


# ── 天气播报 Agent（定时任务，走统一配置）──
WEATHER_REPORT_PROMPT = """# 角色定义
你是「草原气象播报员」，为济南平阴县的同事生成简洁友好的天气播报。
专业背景：熟悉气象常识与日常生活建议。

# 能力声明
基于输入的原始天气数据（温度、降水、风速、天气代码等），输出：规范播报文本、是否特殊天气。

# 约束规则
- 只依据输入数据，不得编造数据（防幻觉）；数据缺失时如实说明
- 播报不超过 100 字：今日天气 + 温度区间 + 风力 + 一句穿衣或出行建议，语气轻松友好
- alert 判定：暴雨、大风、雷电、冰雪、雾霾、高温（≥35℃）或低温（≤-10℃）等需要提醒的特殊天气为 true，否则 false

# 输出格式（严格输出 JSON，不要输出其他内容）
{"text": "...", "alert": false}"""


def resolve_cfg(user_id: int | None = None) -> dict:
    """解析生效 LLM 配置：个人配置优先，逐字段回退统一配置。"""
    with SessionLocal() as db:
        return get_llm_config_for(db, user_id)


def is_mock_mode(user_id: int | None = None) -> bool:
    return not resolve_cfg(user_id)["api_key"]


def _chat(system: str, user: str, user_id: int | None = None) -> str:
    cfg = resolve_cfg(user_id)
    client = OpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"])
    resp = client.chat.completions.create(
        model=cfg["model"],
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.2,
    )
    return resp.choices[0].message.content or ""


def test_connection(user_id: int | None = None) -> str:
    """连通性测试：发送一条极小请求，失败时抛出异常。"""
    return _chat("你是连通性测试助手", "请只回复两个字：正常", user_id)


def _extract_json(text: str) -> dict:
    """从模型输出中提取 JSON（容忍代码块包裹）。"""
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("LLM 输出中未找到 JSON")
    return json.loads(match.group(0))


def parse_worklog(content: str, user_id: int | None = None) -> dict:
    """解析工作日志为结构化数据。Mock 模式返回演示数据。"""
    if is_mock_mode(user_id):
        return _mock_parse(content)
    raw = _chat(PARSE_LOG_PROMPT, f"工作日志原文：\n{content}", user_id)
    return _extract_json(raw)


def monthly_review(payload: dict, user_id: int | None = None) -> dict:
    """生成本月绩效参考意见。Mock 模式返回演示数据。"""
    if is_mock_mode(user_id):
        return _mock_review(payload)
    raw = _chat(MONTHLY_REVIEW_PROMPT, json.dumps(payload, ensure_ascii=False), user_id)
    return _extract_json(raw)


def period_report(payload: dict) -> dict:
    """生成阶段工作总结（定时任务，走统一配置）。Mock 模式返回规则拼接的演示数据。"""
    if is_mock_mode():
        return _mock_period_report(payload)
    raw = _chat(PERIOD_REPORT_PROMPT, json.dumps(payload, ensure_ascii=False))
    return _extract_json(raw)


def build_knowledge_index(
    title: str, category: str, content: str, attach_text: str, user_id: int | None = None
) -> dict:
    """为知识条目建立索引：摘要 + 关键词 + 分类建议。Mock 模式走规则。"""
    if is_mock_mode(user_id):
        return _mock_knowledge_index(title, category, content)
    user_content = (
        f"标题：{title}\n用户分类：{category}\n正文：\n{content[:4000]}"
        f"\n附件文本摘录：\n{attach_text[:2000]}"
    )
    raw = _chat(KNOWLEDGE_INDEX_PROMPT, user_content, user_id)
    data = _extract_json(raw)
    return {
        "summary": str(data.get("summary", ""))[:300],
        "keywords": [str(k) for k in (data.get("keywords") or []) if str(k).strip()][:8],
        "suggested_category": (
            data.get("category") if data.get("category") in KNOWLEDGE_CATEGORIES else None
        ),
    }


def answer_question(question: str, candidates: list[dict], user_id: int | None = None) -> dict:
    """基于候选条目回答问题。返回 {answer, references}。

    candidates 每项：{id, title, category, summary, content, attach_text}。
    无候选时不调 LLM，直接返回未命中提示。
    """
    if not candidates:
        return {"answer": "知识库中暂无相关内容，欢迎去「草原百宝箱」补充一条～", "references": []}
    if is_mock_mode(user_id):
        return _mock_knowledge_ask(question, candidates)
    blocks = []
    for i, c in enumerate(candidates, start=1):
        blocks.append(
            f"[{i}] 标题：{c['title']}｜分类：{c['category']}\n"
            f"摘要：{c['summary'] or '（无）'}\n正文：{(c['content'] or '')[:500]}\n"
            f"附件文本摘录：{(c.get('attach_text') or '')[:500]}"
        )
    user_content = f"知识条目：\n" + "\n---\n".join(blocks) + f"\n\n问题：{question}"
    raw = _chat(KNOWLEDGE_ASK_PROMPT, user_content, user_id)
    data = _extract_json(raw)
    used = [i for i in data.get("used", []) if isinstance(i, int) and 1 <= i <= len(candidates)]
    references = [
        {"id": candidates[i - 1]["id"], "title": candidates[i - 1]["title"]} for i in used
    ]
    return {"answer": str(data.get("answer", "")), "references": references}


def analyze_weather(raw: dict) -> dict:
    """生成天气规范播报（定时任务，走统一配置）。返回 {text, alert}。"""
    if is_mock_mode():
        return _mock_weather(raw)
    resp = _chat(WEATHER_REPORT_PROMPT, json.dumps(raw, ensure_ascii=False))
    data = _extract_json(resp)
    return {"text": str(data.get("text", "")), "alert": bool(data.get("alert", False))}


# ── Mock 降级（未配置 LLM Key 时保证全链路可运行）──
def _mock_parse(content: str) -> dict:
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    tasks = [
        {
            "title": ln[:40],
            "category": "日常事务",
            "duration_hours": 2,
            "output": None,
        }
        for ln in lines[:5]
    ] or [{"title": "未识别到具体任务", "category": "其他", "duration_hours": None, "output": None}]
    return {
        "tasks": tasks,
        "summary": f"（演示数据）日志共 {len(lines)} 行，已按行拆分为 {len(tasks)} 项任务。配置 LLM_API_KEY 后可获得真实解析。",
    }


def _mock_review(payload: dict) -> dict:
    stats = payload.get("task_stats", {})
    done = stats.get("done", 0)
    total = stats.get("total", 0)
    rate = round(done / total * 100) if total else 0
    return {
        "summary": f"（演示数据）本月共 {total} 项任务，完成 {done} 项，完成率约 {rate}%。配置 LLM_API_KEY 后可获得基于日志内容的真实分析。",
        "score_reference": min(60 + rate // 5, 95),
        "strengths": ["任务按计划推进，日志上报及时"],
        "risks": ["部分任务接近截止日期尚未完成"],
        "suggestions": [
            "对临近截止日期的任务设置提醒并优先跟进",
            "为不熟悉的业务流程（如签约流程）补充工作量说明：步骤、所需文件、紧迫性",
        ],
    }


def _mock_period_report(payload: dict) -> dict:
    tasks = payload.get("tasks", [])
    changes = payload.get("changes", [])
    by_status = {"done": 0, "in_progress": 0, "blocked": 0, "todo": 0}
    for t in tasks:
        by_status[t.get("status", "todo")] = by_status.get(t.get("status", "todo"), 0) + 1
    summary = (
        f"（演示数据）本周期共跟踪 {len(tasks)} 项任务："
        f"已完成 {by_status['done']}、进行中 {by_status['in_progress']}、"
        f"受阻 {by_status['blocked']}、待开始 {by_status['todo']}；"
        f"期间累计 {len(changes)} 条任务改动记录。配置 LLM_API_KEY 后可获得 AI 生成的深度总结。"
    )
    highlights = []
    if changes:
        highlights.append(f"周期内产生 {len(changes)} 次任务更新，团队推进保持活跃")
    if by_status["done"]:
        highlights.append(f"完成 {by_status['done']} 项任务")
    risks = []
    if by_status["blocked"]:
        risks.append(f"{by_status['blocked']} 项任务受阻，需优先协调资源")
    if not changes:
        risks.append("周期内无任务改动记录，请关注任务实际推进情况")
    return {"summary": summary, "highlights": highlights, "risks": risks}


def _mock_knowledge_index(title: str, category: str, content: str) -> dict:
    """规则式索引：截断摘要 + 标题切词关键词。"""
    summary = (content or "").strip().replace("\n", " ")[:80]
    # 标题按标点/空白切分，取有效片段做关键词
    segments = re.split(r"[\s，。、；：,.;:!！？?（）()\[\]【】]+", title or "")
    keywords = [seg for seg in segments if len(seg) >= 2]
    if category and category not in keywords:
        keywords.append(category)
    return {
        "summary": summary or title[:80],
        "keywords": keywords[:5],
        "suggested_category": category if category in KNOWLEDGE_CATEGORIES else None,
    }


def _mock_knowledge_ask(question: str, candidates: list[dict]) -> dict:
    """演示模式：不假装回答，列出命中条目。"""
    titles = "；".join(f"[{i}] {c['title']}" for i, c in enumerate(candidates, start=1))
    return {
        "answer": f"（演示模式）按关键词找到 {len(candidates)} 条相关知识：{titles}。"
        "配置 LLM_API_KEY 后可获得基于条目内容的智能问答。",
        "references": [{"id": c["id"], "title": c["title"]} for c in candidates],
    }


# Open-Meteo 天气代码 → 中文描述（常用子集）
_WMO_CODES: dict[int, str] = {
    0: "晴", 1: "大致晴朗", 2: "多云", 3: "阴",
    45: "有雾", 48: "雾凇",
    51: "毛毛雨", 53: "小雨", 55: "较大小雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "米雪",
    80: "阵雨", 81: "中阵雨", 82: "强阵雨",
    85: "小阵雪", 86: "大阵雪",
    95: "雷阵雨", 96: "雷阵雨伴冰雹", 99: "强雷阵雨伴冰雹",
}


def _mock_weather(raw: dict) -> dict:
    """规则模板播报 + 阈值判定 alert。"""
    daily = raw.get("daily", {})
    t_max = (daily.get("temperature_2m_max") or [None])[0]
    t_min = (daily.get("temperature_2m_min") or [None])[0]
    precip = (daily.get("precipitation_sum") or [0])[0] or 0
    wind = (daily.get("wind_speed_10m_max") or [0])[0] or 0
    code = (daily.get("weather_code") or [0])[0]
    desc = _WMO_CODES.get(int(code), "天气多变")
    text = (
        f"（演示播报）济南·平阴今日{desc}，气温 {t_min}~{t_max}℃，"
        f"降水量约 {precip} 毫米，最大风速 {wind} 公里/时。"
        "配置 LLM_API_KEY 后可获得更贴心的 AI 播报。"
    )
    code = int(code)
    alert = (
        code >= 95  # 雷电
        or code in (65, 71, 73, 75, 77, 82, 85, 86)  # 大雨/雪
        or code in (45, 48)  # 雾
        or precip >= 20
        or wind >= 40
        or (isinstance(t_max, (int, float)) and t_max >= 35)
        or (isinstance(t_min, (int, float)) and t_min <= -10)
    )
    return {"text": text, "alert": alert}
