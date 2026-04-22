from __future__ import annotations

import json
import re
from typing import Any

from app.domain.enums import ReadingMode
from app.domain.models import AnalysisObject


def _first_str(payload: dict[str, Any], keys: list[str]) -> str | None:
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _to_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _to_str_list(value: Any) -> list[str]:
    result: list[str] = []
    for item in _to_list(value):
        if isinstance(item, str):
            text = item.strip()
            if text:
                result.append(text)
        elif item is not None:
            text = str(item).strip()
            if text:
                result.append(text)
    return result


def _normalize_key_concepts(value: Any) -> list[dict[str, str]]:
    concepts: list[dict[str, str]] = []
    for item in _to_list(value):
        if isinstance(item, dict):
            term = (
                item.get("term")
                or item.get("name")
                or item.get("concept")
                or item.get("title")
                or ""
            )
            explanation = (
                item.get("explanation")
                or item.get("definition")
                or item.get("desc")
                or item.get("description")
                or ""
            )
            term_text = str(term).strip()
            explanation_text = str(explanation).strip()
            if term_text or explanation_text:
                concepts.append(
                    {
                        "term": term_text or "关键概念",
                        "explanation": explanation_text or "待补充",
                    }
                )
        elif isinstance(item, str) and item.strip():
            concepts.append({"term": item.strip(), "explanation": "待补充"})
    return concepts


def _normalize_micro_action(value: Any) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict):
        task = value.get("task") or value.get("action") or value.get("todo")
        deadline = value.get("time_limit") or value.get("deadline")
        if task and deadline:
            return f"{task}（时限：{deadline}）"
        if task:
            return str(task).strip()
    if value is not None:
        text = str(value).strip()
        if text:
            return text
    return "今天完成一个 10 分钟以内的微行动，并记录结果。"


def _extract_json_obj(text: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except Exception:
        pass

    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S | re.I)
    if fenced:
        try:
            data = json.loads(fenced.group(1))
            if isinstance(data, dict):
                return data
        except Exception:
            pass

    first = text.find("{")
    last = text.rfind("}")
    if first >= 0 and last > first:
        candidate = text[first : last + 1]
        data = json.loads(candidate)
        if isinstance(data, dict):
            return data

    raise ValueError("Could not parse a JSON object from model output.")


def _normalize_analysis_payload(
    payload: dict[str, Any],
    expected_mode: ReadingMode,
) -> dict[str, Any]:
    mode_raw = payload.get("mode")
    mode = expected_mode.value
    if isinstance(mode_raw, str):
        normalized_mode = mode_raw.strip().lower()
        if normalized_mode in {item.value for item in ReadingMode}:
            mode = normalized_mode

    summary = (
        _first_str(payload, ["summary", "interpretation", "content_summary", "analysis"])
        or "已完成本轮阅读分析。"
    )
    reason = (
        _first_str(payload, ["reason", "rationale", "why", "conclusion_reason"])
        or "结论依据来自输入文本、上下文记忆与关键概念抽取结果。"
    )
    card_title = (
        _first_str(payload, ["card_title", "title", "growth_card_title"])
        or f"{expected_mode.value} 成长卡片"
    )
    card_summary = (
        _first_str(payload, ["card_summary", "summary_for_card", "insight_summary"])
        or summary
    )

    core_points = _to_str_list(
        payload.get("core_points")
        or payload.get("key_points")
        or payload.get("points")
    )
    key_quotes = _to_str_list(
        payload.get("key_quotes") or payload.get("quotes") or payload.get("quote")
    )
    growth_themes = _to_str_list(
        payload.get("growth_themes") or payload.get("growth_theme") or payload.get("themes")
    )
    reflection_questions = _to_str_list(
        payload.get("reflection_questions")
        or payload.get("questions")
        or payload.get("thinking_questions")
    )
    key_concepts = _normalize_key_concepts(
        payload.get("key_concepts")
        or payload.get("concepts")
        or payload.get("important_concepts")
    )
    micro_action = _normalize_micro_action(
        payload.get("micro_action") or payload.get("action") or payload.get("next_action")
    )

    if not core_points:
        core_points = ["提炼一个核心观点", "关联到个人处境", "形成可执行下一步"]
    if not growth_themes:
        growth_themes = ["主动反思", "行动闭环"]
    if not reflection_questions:
        reflection_questions = ["这条观点和我当前问题有什么关系？", "我今天先做哪一个最小行动？"]
    if not key_concepts:
        key_concepts = [{"term": "核心观点", "explanation": "当前文本最值得实践的洞察"}]

    return {
        "mode": mode,
        "card_title": card_title,
        "card_summary": card_summary,
        "summary": summary,
        "reason": reason,
        "core_points": core_points,
        "key_concepts": key_concepts,
        "key_quotes": key_quotes,
        "growth_themes": growth_themes,
        "reflection_questions": reflection_questions,
        "micro_action": micro_action,
    }


def parse_analysis_object(payload: Any, expected_mode: ReadingMode) -> AnalysisObject:
    """Parse model payload into AnalysisObject with tolerant normalization."""
    if isinstance(payload, AnalysisObject):
        analysis = payload
        analysis.mode = expected_mode
        return analysis

    if isinstance(payload, str):
        payload_dict = _extract_json_obj(payload)
    elif isinstance(payload, dict):
        payload_dict = payload
    else:
        payload_dict = AnalysisObject.model_validate(payload).model_dump(mode="json")

    normalized = _normalize_analysis_payload(payload_dict, expected_mode)
    analysis = AnalysisObject.model_validate(normalized)
    analysis.mode = expected_mode
    return analysis

