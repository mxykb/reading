from __future__ import annotations

from typing import Any

from app.domain.enums import ReadingMode
from app.domain.models import AnalysisObject


def parse_analysis_object(payload: Any, expected_mode: ReadingMode) -> AnalysisObject:
    if isinstance(payload, AnalysisObject):
        analysis = payload
    else:
        analysis = AnalysisObject.model_validate(payload)

    analysis.mode = expected_mode
    return analysis
