"""요청 · 응답 형식 (F3017)"""
from datetime import date
from typing import Any

from pydantic import BaseModel, Field, field_validator


def _check_time(v):
    if v is None:
        return v
    h, _, m = v.partition(":")
    if not (h.isdigit() and m.isdigit() and 0 <= int(h) < 24 and 0 <= int(m) < 60 and len(m) == 2):
        raise ValueError("시각은 HH:MM 형식이어야 합니다.")
    return f"{int(h):02d}:{m}"


# ── 대화 ────────────────────────────────────────────────────────
class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000, examples=["7살 아이가 열나는데 토요일 밤 9시에 역삼역 근처에서 살 수 있는 시럽 해열제"])
    session_id: str | None = Field(default=None, description="없으면 새 세션을 만든다")


class TraceEvent(BaseModel):
    seq: int
    ts: str
    type: str
    stage: str | None
    payload: dict[str, Any]


class ChatOut(BaseModel):
    session_id: str
    run_id: str
    answer: str
    intent: str | None
    intent_reason: str | None
    conditions: dict[str, Any]
    changed: list[str]
    missing: list[str]
    recommendations: list[dict[str, Any]]
    excluded: list[dict[str, Any]]
    pharmacies: list[dict[str, Any]]
    replan_count: int
    replans: list[dict[str, Any]]
    tool_failures: list[dict[str, Any]]
    saved: dict[str, Any] | None
    notice: str | None = Field(description="키 누락 등 사용자에게 보여 줄 안내")
    disclaimer: str
    duration_ms: int
    trace: list[TraceEvent]


# ── 계획 ────────────────────────────────────────────────────────
class PlanIn(BaseModel):
    drug_name: str = Field(min_length=1)
    item_id: str | None = None
    ingredients: list[str] = []
    plan_date: date
    start_time: str = Field(examples=["21:00"])
    end_time: str | None = Field(default=None, examples=["01:00"])
    pharmacy: str | None = None
    memo: str | None = None
    session_id: str | None = None

    _t = field_validator("start_time", "end_time")(lambda cls, v: _check_time(v))


class PlanUpdate(BaseModel):
    drug_name: str | None = None
    plan_date: date | None = None
    start_time: str | None = None
    end_time: str | None = None
    pharmacy: str | None = None
    memo: str | None = None

    _t = field_validator("start_time", "end_time")(lambda cls, v: _check_time(v))


class PlanOut(BaseModel):
    plan_id: int
    drug_name: str
    item_id: str | None
    ingredients: list[str]
    plan_date: str
    start_time: str
    end_time: str | None
    pharmacy: str | None
    memo: str | None
    session_id: str | None
    created_at: str
    updated_at: str | None


class Overlap(BaseModel):
    plan_id: int
    drug_name: str
    start_time: str
    end_time: str | None
    same_ingredients: list[str]


class PlanSaveOut(BaseModel):
    plan: PlanOut
    overlaps: list[Overlap] = Field(description="같은 날짜에 시간이 겹치는 계획 (저장은 막지 않는다)")


# ── 실행 로그 ───────────────────────────────────────────────────
class SessionSummary(BaseModel):
    session_id: str
    runs: int
    events: int
    started_at: str
    last_at: str


class LogEvent(TraceEvent):
    id: int
    session_id: str
    run_id: str


class Verdict(BaseModel):
    run_id: str
    status: str = Field(description="normal | anomaly | undecidable")
    warnings: list[dict[str, Any]]
    judged_at: str
    diagnosis: str | None = Field(description="이상 판정에만 붙는 LLM 진단 (판정과 별도)")
    diagnosis_ok: int | None


class SessionLog(BaseModel):
    session_id: str
    events: list[LogEvent]
    verdicts: list[Verdict]


class StatusOut(BaseModel):
    keys: dict[str, bool]
    rag_index_count: int
    logging_agent: bool
    disclaimer: str
