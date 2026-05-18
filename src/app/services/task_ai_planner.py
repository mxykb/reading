from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

_PRIORITY_VALUES = {"high", "medium", "low"}
_CYCLE_VALUES = {"once", "daily", "weekly", "monthly"}
_TASK_KIND_VALUES = {"task", "goal"}
_TASK_ICON_DEFAULT = "menu_book"
_TASK_COLOR_DEFAULT = "#5f79d6"
_MISSING_FIELD_TIME = "time"
_MISSING_FIELD_DURATION = "duration"
_MISSING_FIELD_TITLE = "title"

_WEEKDAY_PATTERN = re.compile(r"每(?:周|星期|礼拜)([一二三四五六日天1-7、,\s和及]*)")
_DATE_YMD_PATTERN = re.compile(r"(?P<year>\d{4})[-/.年](?P<month>\d{1,2})[-/.月](?P<day>\d{1,2})日?")
_DATE_MD_PATTERN = re.compile(r"(?P<month>\d{1,2})月(?P<day>\d{1,2})日?")
_TIME_HHMM_PATTERN = re.compile(r"(?P<hour>[01]?\d|2[0-3])[:：](?P<minute>[0-5]\d)")
_TIME_CH_PATTERN = re.compile(
    r"(?P<period>凌晨|早上|清晨|上午|中午|下午|傍晚|晚上|夜里|夜晚)?\s*"
    r"(?P<hour>[零一二两三四五六七八九十百\d]{1,3})\s*点"
    r"(?:\s*(?P<minute>[零一二两三四五六七八九十\d]{1,2})\s*分?)?"
    r"(?P<half>半)?"
)
_DURATION_HALF_HOUR_PATTERN = re.compile(r"半个?小时")
_DURATION_HOUR_PATTERN = re.compile(
    r"(?P<hours>[零一二两三四五六七八九十百\d]+)\s*小时(?:\s*(?P<minutes>[零一二两三四五六七八九十\d]+)\s*分(?:钟)?)?"
)
_DURATION_HOUR_HALF_PATTERN = re.compile(r"(?P<hours>[零一二两三四五六七八九十百\d]+)\s*小时半")
_DURATION_MIN_PATTERN = re.compile(r"(?P<minutes>[零一二两三四五六七八九十百\d]+)\s*分(?:钟)?")
_DIGIT_PATTERN = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]+")

_TAG_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("运动", ("打球", "跑步", "骑行", "健身", "瑜伽", "拉伸", "力量训练", "运动", "散步")),
    ("读书", ("读书", "阅读", "看书", "精读", "复盘书", "书单")),
    ("写作", ("写作", "复盘", "总结", "笔记", "摘录", "创作", "写稿")),
    ("学习", ("学习", "课程", "刷题", "考试", "背诵", "练字")),
    ("工作", ("工作", "项目", "会议", "沟通", "汇报")),
    ("健康", ("睡眠", "早起", "饮食", "喝水", "体检", "健康")),
]

_ICON_BY_TAG = {
    "运动": "self_improvement",
    "读书": "menu_book",
    "写作": "edit_note",
    "学习": "auto_stories",
    "工作": "task_alt",
    "健康": "mindfulness",
}

_COLOR_BY_TAG = {
    "运动": "#2f8d46",
    "读书": "#5f79d6",
    "写作": "#c0742d",
    "学习": "#4f6fb6",
    "工作": "#6f67c9",
    "健康": "#2f8d7a",
}

_TITLE_STOPWORDS = (
    "我",
    "我们",
    "想",
    "要",
    "需要",
    "希望",
    "计划",
    "安排",
    "这个月",
    "本月",
    "今天",
    "明天",
    "后天",
    "都要",
    "都得",
    "坚持",
    "进行",
    "一下",
    "完成",
)
_GOAL_KEYWORDS = ("目标", "里程碑", "goal")


@dataclass(frozen=True)
class ParseDraftResult:
    parsed: dict[str, Any]
    template_match: dict[str, Any]
    template_draft: dict[str, Any]
    plan_draft: dict[str, Any]


@dataclass
class TaskAiConversationMemory:
    user_id: str
    thread_id: str
    history: list[dict[str, Any]]
    parsed: dict[str, Any]
    template_decision: dict[str, Any]
    template_draft: dict[str, Any]
    task_list: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    def append_event(self, event: str, payload: dict[str, Any] | None = None) -> None:
        self.history.append(
            {
                "event": event,
                "payload": payload or {},
                "at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self.updated_at = datetime.now(timezone.utc)

    @classmethod
    def create(cls, *, user_id: str, thread_id: str) -> "TaskAiConversationMemory":
        now = datetime.now(timezone.utc)
        return cls(
            user_id=user_id,
            thread_id=thread_id,
            history=[],
            parsed={},
            template_decision={},
            template_draft={},
            task_list=[],
            created_at=now,
            updated_at=now,
        )


def build_task_ai_draft(
    *,
    text: str,
    templates: list[dict[str, Any]],
    today: date | None = None,
) -> ParseDraftResult:
    current_day = today or date.today()
    normalized_text = str(text or "").strip()
    parsed = _parse_task_text(normalized_text, current_day)
    matched = _match_template(parsed=parsed, templates=templates)
    template_draft = _build_template_draft(parsed=parsed, template_match=matched)
    plan_draft = _build_plan_draft(parsed=parsed, template_match=matched, template_draft=template_draft)
    return ParseDraftResult(
        parsed=parsed,
        template_match=matched,
        template_draft=template_draft,
        plan_draft=plan_draft,
    )


def build_task_plan_list(
    *,
    parsed: dict[str, Any],
    template_draft: dict[str, Any],
    template_id: str = "",
) -> list[dict[str, Any]]:
    kind = str(parsed.get("kind") or "task").strip().lower()
    if kind not in _TASK_KIND_VALUES:
        kind = "task"
    cycle = str(parsed.get("cycle") or "once")
    if cycle not in _CYCLE_VALUES:
        cycle = "once"
    duration = parsed.get("duration")
    if kind == "goal":
        duration_value = 0
    else:
        duration_value = duration if isinstance(duration, int) and duration > 0 else int(template_draft.get("duration") or 30)
    task = {
        "id": f"draft-{datetime.now(timezone.utc).strftime('%H%M%S%f')}",
        "selected": True,
        "title": str(parsed.get("title") or template_draft.get("title") or "待命名任务"),
        "startDate": str(parsed.get("startDate") or date.today().isoformat()),
        "time": parsed.get("time"),
        "kind": kind,
        "cycle": cycle,
        "duration": duration_value,
        "priority": str(parsed.get("priority") or template_draft.get("priority") or "medium"),
        "tag": str(parsed.get("tag") or template_draft.get("tag") or "未分类"),
        "icon": str(template_draft.get("icon") or _TASK_ICON_DEFAULT),
        "color": str(template_draft.get("color") or _TASK_COLOR_DEFAULT),
        "note": str(parsed.get("note") or ""),
        "templateId": template_id,
    }
    return [task]


def decide_template_strategy_with_llm(
    *,
    llm: Any,
    text: str,
    parsed: dict[str, Any],
    templates: list[dict[str, Any]],
    memory: TaskAiConversationMemory | None = None,
) -> dict[str, Any]:
    fallback = _fallback_template_decision(parsed=parsed, templates=templates)
    model = getattr(llm, "model", None)
    invoke = getattr(model, "invoke", None) if model is not None else None
    if not callable(invoke):
        return fallback

    template_rows: list[dict[str, Any]] = []
    for item in templates[:40]:
        if not isinstance(item, dict):
            continue
        template_rows.append(
            {
                "id": str(item.get("id") or ""),
                "title": str(item.get("title") or ""),
                "tag": str(item.get("tag") or ""),
                "duration": int(item.get("duration") or 30),
                "priority": str(item.get("priority") or "medium"),
                "note": str(item.get("note") or ""),
            }
        )
    prompt = build_template_decision_prompt(
        text=text,
        parsed=parsed,
        template_rows=template_rows,
        memory=memory,
    )
    try:
        raw = invoke(prompt)
        parsed_result = _parse_llm_template_decision_output(getattr(raw, "content", raw), fallback=fallback)
        return parsed_result
    except Exception:
        return fallback


def build_template_decision_prompt(
    *,
    text: str,
    parsed: dict[str, Any],
    template_rows: list[dict[str, Any]],
    memory: TaskAiConversationMemory | None = None,
) -> str:
    memory_payload = {"history": []}
    if memory is not None:
        memory_payload = {
            "history": memory.history[-8:],
            "last_parsed": memory.parsed,
            "last_decision": memory.template_decision,
            "last_task_list": memory.task_list,
        }

    return (
        "你是任务中心的模板匹配助手。目标是判断是否应该复用已有模板，还是建议新建模板。\n"
        "请严格输出一个 JSON 对象，不要输出 markdown，不要输出额外解释。\n\n"
        "【当前用户输入】\n"
        f"{text}\n\n"
        "【规则解析结果】\n"
        f"{json.dumps(parsed, ensure_ascii=False)}\n\n"
        "【可选模板列表】\n"
        f"{json.dumps(template_rows, ensure_ascii=False)}\n\n"
        "【会话记忆（最近步骤）】\n"
        f"{json.dumps(memory_payload, ensure_ascii=False)}\n\n"
        "输出格式：\n"
        "{\n"
        '  "need_new_template": true,\n'
        '  "decision_reason": "简要说明为什么建议新建或复用",\n'
        '  "candidates": [\n'
        "    {\n"
        '      "template_id": "模板ID",\n'
        '      "template_title": "模板标题",\n'
        '      "match_score": 0.0,\n'
        '      "reason": "匹配原因"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "约束：\n"
        "1) candidates 只返回最相关的 0~5 条，按 match_score 降序。\n"
        "2) match_score 范围 [0,1]。\n"
        "3) 如果最优候选分数 >= 0.72，通常应复用；若都低于 0.58，建议新建。\n"
    )


def _parse_task_text(text: str, today: date) -> dict[str, Any]:
    # MVP 阶段使用可解释的规则解析，把一句话先转成“可编辑结构化草稿”。
    warnings: list[str] = []
    cycle = _extract_cycle(text)
    if _contains_multi_weekday(text):
        warnings.append("检测到多个星期几，当前计划结构仅支持单个每周循环，请确认是否拆分。")

    start_date = _extract_start_date(text=text, today=today)
    parsed_time = _extract_time(text)
    title = _extract_title(text)
    kind = _infer_task_kind(text=text, title=title)
    duration = _extract_duration_minutes(text)
    if kind == "goal":
        duration = 0
    tag = _infer_tag(text=text, title=title)
    priority = _infer_priority(text)
    note = f"来自一句话创建：{text}" if text else "来自一句话创建"
    missing_fields: list[str] = []
    # 缺失字段不会在后端补默认落库值，而是显式返回前端要求用户确认补全。
    if not title or title == "待命名任务":
        missing_fields.append(_MISSING_FIELD_TITLE)
    if not parsed_time:
        missing_fields.append(_MISSING_FIELD_TIME)
    if kind != "goal" and not duration:
        missing_fields.append(_MISSING_FIELD_DURATION)

    return {
        "title": title or "待命名任务",
        "tag": tag,
        "kind": kind,
        "cycle": cycle,
        "time": parsed_time,
        "duration": duration,
        "priority": priority,
        "startDate": start_date.isoformat(),
        "note": note,
        "missingFields": missing_fields,
        "warnings": warnings,
    }


def _extract_cycle(text: str) -> str:
    if "每天" in text or "每日" in text or "天天" in text:
        return "daily"
    if "每周" in text or "每星期" in text or "每礼拜" in text:
        return "weekly"
    if "每月" in text or "每个月" in text:
        return "monthly"
    return "once"


def _contains_multi_weekday(text: str) -> bool:
    match = _WEEKDAY_PATTERN.search(text)
    if not match:
        return False
    weekdays = re.findall(r"[一二三四五六日天1-7]", match.group(1) or "")
    return len(set(weekdays)) >= 2


def _extract_start_date(*, text: str, today: date) -> date:
    if "明天" in text:
        return today + timedelta(days=1)
    if "后天" in text:
        return today + timedelta(days=2)
    ymd = _DATE_YMD_PATTERN.search(text)
    if ymd:
        year = int(ymd.group("year"))
        month = int(ymd.group("month"))
        day = int(ymd.group("day"))
        parsed = _safe_date(year, month, day)
        if parsed:
            return parsed
    md = _DATE_MD_PATTERN.search(text)
    if md:
        month = int(md.group("month"))
        day = int(md.group("day"))
        parsed = _safe_date(today.year, month, day)
        if parsed:
            return parsed
    return today


def _extract_time(text: str) -> str | None:
    hhmm = _TIME_HHMM_PATTERN.search(text)
    if hhmm:
        hour = int(hhmm.group("hour"))
        minute = int(hhmm.group("minute"))
        return f"{hour:02d}:{minute:02d}"

    ch = _TIME_CH_PATTERN.search(text)
    if not ch:
        return None
    hour = _parse_numeric_token(ch.group("hour"))
    if hour is None:
        return None
    minute_token = ch.group("minute")
    minute = _parse_numeric_token(minute_token) if minute_token else 0
    if ch.group("half"):
        minute = 30
    if minute is None or minute < 0 or minute > 59:
        minute = 0

    period = ch.group("period") or ""
    if period in {"下午", "傍晚", "晚上", "夜里", "夜晚"} and 1 <= hour <= 11:
        hour += 12
    if period == "中午" and 1 <= hour <= 10:
        hour += 12
    if period in {"凌晨", "早上", "清晨", "上午"} and hour == 12:
        hour = 0
    if hour < 0 or hour > 23:
        return None
    return f"{hour:02d}:{minute:02d}"


def _extract_duration_minutes(text: str) -> int | None:
    if _DURATION_HALF_HOUR_PATTERN.search(text):
        return 30

    hour_half = _DURATION_HOUR_HALF_PATTERN.search(text)
    if hour_half:
        hours = _parse_numeric_token(hour_half.group("hours"))
        if hours and hours > 0:
            return hours * 60 + 30

    hour_match = _DURATION_HOUR_PATTERN.search(text)
    if hour_match:
        hours = _parse_numeric_token(hour_match.group("hours"))
        minutes = _parse_numeric_token(hour_match.group("minutes")) if hour_match.group("minutes") else 0
        if hours is not None and hours >= 0 and minutes is not None:
            total = hours * 60 + minutes
            if total > 0:
                return total

    minute_match = _DURATION_MIN_PATTERN.search(text)
    if minute_match:
        minutes = _parse_numeric_token(minute_match.group("minutes"))
        if minutes and minutes > 0:
            return minutes
    return None


def _extract_title(text: str) -> str:
    if not text:
        return "待命名任务"
    cleaned = text
    cleaned = _TIME_HHMM_PATTERN.sub(" ", cleaned)
    cleaned = _TIME_CH_PATTERN.sub(" ", cleaned)
    cleaned = _DURATION_HOUR_PATTERN.sub(" ", cleaned)
    cleaned = _DURATION_HOUR_HALF_PATTERN.sub(" ", cleaned)
    cleaned = _DURATION_MIN_PATTERN.sub(" ", cleaned)
    cleaned = _DURATION_HALF_HOUR_PATTERN.sub(" ", cleaned)
    cleaned = re.sub(r"每(?:天|日|周|星期|礼拜|月|个月)[一二三四五六日天1-7、,\s和及]*", " ", cleaned)
    cleaned = re.sub(r"[，。,.!！?？;；、]", " ", cleaned)
    for stop in _TITLE_STOPWORDS:
        cleaned = cleaned.replace(stop, " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    pieces = [item for item in _DIGIT_PATTERN.findall(cleaned) if item]
    if pieces:
        pieces = sorted(pieces, key=len, reverse=True)
        for item in pieces:
            candidate = item.strip()
            if 2 <= len(candidate) <= 16:
                return candidate
    fallback = re.sub(r"\s+", "", text)
    if len(fallback) >= 2:
        return fallback[:16]
    return "待命名任务"


def _infer_tag(*, text: str, title: str) -> str:
    corpus = f"{text} {title}"
    for tag, keywords in _TAG_RULES:
        if any(keyword in corpus for keyword in keywords):
            return tag
    return "未分类"


def _infer_task_kind(*, text: str, title: str) -> str:
    corpus = f"{text} {title}".lower()
    if any(keyword in corpus for keyword in _GOAL_KEYWORDS):
        return "goal"
    return "task"


def _infer_priority(text: str) -> str:
    if any(word in text for word in ("必须", "务必", "紧急", "马上", "一定要", "优先")):
        return "high"
    if any(word in text for word in ("有空", "尽量", "偶尔", "可选", "随缘")):
        return "low"
    return "medium"


def _match_template(*, parsed: dict[str, Any], templates: list[dict[str, Any]]) -> dict[str, Any]:
    title = str(parsed.get("title") or "")
    tag = str(parsed.get("tag") or "")
    best_score = 0.0
    best_template: dict[str, Any] | None = None
    for template in templates:
        if not isinstance(template, dict):
            continue
        template_title = str(template.get("title") or "").strip()
        if not template_title:
            continue
        # 标题相似度为主，标签/时长为辅，优先给出“可复用模板”建议而不是直接落库。
        score = _text_similarity(title, template_title) * 0.82
        template_tag = str(template.get("tag") or "").strip()
        if tag and tag != "未分类" and template_tag == tag:
            score += 0.14
        parsed_duration = parsed.get("duration")
        template_duration = template.get("duration")
        if parsed.get("kind") != "goal" and isinstance(parsed_duration, int) and isinstance(template_duration, int):
            if abs(parsed_duration - template_duration) <= 10:
                score += 0.06
        if score > best_score:
            best_score = score
            best_template = template

    if best_template is None or best_score < 0.58:
        return {
            "matched": False,
            "templateId": "",
            "templateTitle": "",
            "score": 0.0,
            "reason": "未找到匹配模板，将建议新建模板。",
        }
    return {
        "matched": True,
        "templateId": str(best_template.get("id") or ""),
        "templateTitle": str(best_template.get("title") or ""),
        "score": round(best_score, 3),
        "reason": "已根据标题与标签匹配到相似模板。",
        "template": best_template,
    }


def _build_template_draft(*, parsed: dict[str, Any], template_match: dict[str, Any]) -> dict[str, Any]:
    matched_template = template_match.get("template") if isinstance(template_match, dict) else None
    title = str(parsed.get("title") or "待命名任务")
    tag = str(parsed.get("tag") or "未分类")
    kind = str(parsed.get("kind") or "task")
    duration = parsed.get("duration")
    if kind == "goal":
        duration_value = 0
    else:
        duration_value = duration if isinstance(duration, int) and duration > 0 else 30
    priority = str(parsed.get("priority") or "medium")
    if priority not in _PRIORITY_VALUES:
        priority = "medium"
    icon = _ICON_BY_TAG.get(tag, _TASK_ICON_DEFAULT)
    color = _COLOR_BY_TAG.get(tag, _TASK_COLOR_DEFAULT)

    if isinstance(matched_template, dict):
        return {
            "title": str(matched_template.get("title") or title),
            "tag": str(matched_template.get("tag") or tag),
            "duration": int(matched_template.get("duration") or duration_value),
            "priority": str(matched_template.get("priority") or priority),
            "icon": str(matched_template.get("icon") or icon),
            "note": str(matched_template.get("note") or f"根据“{title}”自动匹配"),
            "color": str(matched_template.get("color") or color),
        }
    return {
        "title": title,
        "tag": tag,
        "duration": duration_value,
        "priority": priority,
        "icon": icon,
        "note": f"根据“一句话创建”自动生成：{title}",
        "color": color,
    }


def _build_plan_draft(
    *,
    parsed: dict[str, Any],
    template_match: dict[str, Any],
    template_draft: dict[str, Any],
) -> dict[str, Any]:
    kind = str(parsed.get("kind") or "task").strip().lower()
    if kind not in _TASK_KIND_VALUES:
        kind = "task"
    duration = parsed.get("duration")
    if kind == "goal":
        duration_value = 0
    else:
        duration_value = duration if isinstance(duration, int) and duration > 0 else int(template_draft.get("duration") or 30)
    priority = str(parsed.get("priority") or template_draft.get("priority") or "medium")
    if priority not in _PRIORITY_VALUES:
        priority = "medium"
    cycle = str(parsed.get("cycle") or "once")
    if cycle not in _CYCLE_VALUES:
        cycle = "once"
    return {
        "title": str(parsed.get("title") or template_draft.get("title") or "待命名任务"),
        "startDate": str(parsed.get("startDate") or date.today().isoformat()),
        "time": parsed.get("time"),
        "kind": kind,
        "cycle": cycle,
        "duration": duration_value,
        "priority": priority,
        "tag": str(parsed.get("tag") or template_draft.get("tag") or "未分类"),
        "icon": str(template_draft.get("icon") or _TASK_ICON_DEFAULT),
        "color": str(template_draft.get("color") or _TASK_COLOR_DEFAULT),
        "note": str(parsed.get("note") or ""),
        "templateId": str(template_match.get("templateId") or ""),
    }


def _fallback_template_decision(*, parsed: dict[str, Any], templates: list[dict[str, Any]]) -> dict[str, Any]:
    title = str(parsed.get("title") or "")
    tag = str(parsed.get("tag") or "")
    scored: list[dict[str, Any]] = []
    for item in templates:
        if not isinstance(item, dict):
            continue
        template_title = str(item.get("title") or "").strip()
        template_id = str(item.get("id") or "").strip()
        if not template_title or not template_id:
            continue
        score = _text_similarity(title, template_title) * 0.82
        if tag and tag != "未分类" and str(item.get("tag") or "").strip() == tag:
            score += 0.14
        duration_left = parsed.get("duration")
        duration_right = item.get("duration")
        if parsed.get("kind") != "goal" and isinstance(duration_left, int) and isinstance(duration_right, int):
            if abs(duration_left - duration_right) <= 10:
                score += 0.06
        scored.append(
            {
                "template_id": template_id,
                "template_title": template_title,
                "match_score": round(max(0.0, min(1.0, score)), 3),
                "reason": "基于标题/标签/时长的规则匹配结果。",
            }
        )
    scored.sort(key=lambda row: row["match_score"], reverse=True)
    candidates = scored[:5]
    top_score = candidates[0]["match_score"] if candidates else 0.0
    need_new = top_score < 0.72
    return {
        "need_new_template": need_new,
        "decision_reason": "未发现高置信度模板，建议新建模板。" if need_new else "存在高匹配模板，建议优先复用。",
        "candidates": candidates,
    }


def _parse_llm_template_decision_output(raw: Any, *, fallback: dict[str, Any]) -> dict[str, Any]:
    if isinstance(raw, dict):
        payload = raw
    elif isinstance(raw, str):
        payload = _extract_json_obj(raw)
    else:
        payload = _extract_json_obj(str(raw))

    candidates_payload = payload.get("candidates")
    candidates_rows = candidates_payload if isinstance(candidates_payload, list) else []
    normalized_candidates: list[dict[str, Any]] = []
    for item in candidates_rows[:5]:
        if not isinstance(item, dict):
            continue
        template_id = str(item.get("template_id") or "").strip()
        title = str(item.get("template_title") or "").strip()
        if not template_id or not title:
            continue
        score = item.get("match_score")
        try:
            score_value = float(score)
        except (TypeError, ValueError):
            score_value = 0.0
        normalized_candidates.append(
            {
                "template_id": template_id,
                "template_title": title,
                "match_score": round(max(0.0, min(1.0, score_value)), 3),
                "reason": str(item.get("reason") or "模型返回了候选模板。"),
            }
        )

    decision_reason = str(payload.get("decision_reason") or "").strip() or fallback["decision_reason"]
    need_new_value = payload.get("need_new_template")
    need_new = bool(need_new_value) if isinstance(need_new_value, bool) else fallback["need_new_template"]
    if normalized_candidates:
        top_score = normalized_candidates[0]["match_score"]
        if top_score >= 0.72:
            need_new = False
        elif top_score < 0.58:
            need_new = True
    return {
        "need_new_template": need_new,
        "decision_reason": decision_reason,
        "candidates": normalized_candidates or fallback["candidates"],
    }


def _extract_json_obj(text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S | re.I)
    if fenced:
        try:
            parsed = json.loads(fenced.group(1))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    first = text.find("{")
    last = text.rfind("}")
    if first >= 0 and last > first:
        parsed = json.loads(text[first : last + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("llm output did not contain a JSON object")


def _text_similarity(left: str, right: str) -> float:
    a = (left or "").strip()
    b = (right or "").strip()
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.88
    a_set = set(a)
    b_set = set(b)
    union = a_set | b_set
    if not union:
        return 0.0
    return len(a_set & b_set) / len(union)


def _parse_numeric_token(token: str | None) -> int | None:
    if token is None:
        return None
    text = str(token).strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    number_map = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if text == "十":
        return 10
    if "十" in text:
        left, right = text.split("十", 1)
        tens = number_map.get(left, 1 if left == "" else -1)
        if tens < 0:
            return None
        ones = number_map.get(right, 0) if right else 0
        return tens * 10 + ones
    if "百" in text:
        left, right = text.split("百", 1)
        hundreds = number_map.get(left, -1)
        if hundreds < 0:
            return None
        tail = _parse_numeric_token(right) or 0
        return hundreds * 100 + tail
    if text in number_map:
        return number_map[text]
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None
