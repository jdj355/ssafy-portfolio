"""라우터: 대화 · 계획 · 실행 로그 · 상태 (F3017). 경로를 서로 나눈다."""
from fastapi import APIRouter, HTTPException, Response

import config
from agents import graph
from agents.logging_agent import logging_agent
from api.schemas import (ChatIn, ChatOut, PlanIn, PlanOut, PlanSaveOut, PlanUpdate, SessionLog,
                         SessionSummary, StatusOut)
from store import db
from tools.registry import catalog

# ── 대화 ────────────────────────────────────────────────────────
chat_router = APIRouter(prefix="/api/chat", tags=["chat"])


@chat_router.post("", response_model=ChatOut)
def chat(body: ChatIn):
    return graph.run(body.message, body.session_id)


# ── 계획 (F3015, F3016) ─────────────────────────────────────────
plan_router = APIRouter(prefix="/api/plans", tags=["plans"])
PLAN_404 = "그런 복약 계획이 없습니다."


@plan_router.get("", response_model=list[PlanOut])
def list_plans(plan_date: str | None = None):
    return db.list_plans(plan_date)


@plan_router.post("", response_model=PlanSaveOut, status_code=201)
def create_plan(body: PlanIn):
    data = body.model_dump()
    data["plan_date"] = body.plan_date.isoformat()
    plan, overlaps = db.create_plan(data)
    return {"plan": plan, "overlaps": overlaps}


@plan_router.get("/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: int):
    p = db.get_plan(plan_id)
    if not p:
        raise HTTPException(404, PLAN_404)
    return p


@plan_router.put("/{plan_id}", response_model=PlanSaveOut)
def update_plan(plan_id: int, body: PlanUpdate):
    changes = body.model_dump(exclude_unset=True)
    if "plan_date" in changes and changes["plan_date"]:
        changes["plan_date"] = changes["plan_date"].isoformat()
    plan, overlaps = db.update_plan(plan_id, changes)
    if not plan:
        raise HTTPException(404, PLAN_404)
    return {"plan": plan, "overlaps": overlaps}


@plan_router.delete("/{plan_id}", status_code=204)
def delete_plan(plan_id: int):
    if not db.delete_plan(plan_id):
        raise HTTPException(404, PLAN_404)
    return Response(status_code=204)


# ── 실행 로그 (F3014) — 목록 · 상세 · 삭제만. 수정 API 는 두지 않는다 ──
log_router = APIRouter(prefix="/api/logs", tags=["logs"])


@log_router.get("", response_model=list[SessionSummary])
def list_logs():
    return db.list_sessions()


@log_router.get("/{session_id}", response_model=SessionLog)
def get_log(session_id: str, run_id: str | None = None):
    events = db.session_events(session_id, run_id)
    if not events:
        raise HTTPException(404, "그 세션의 실행 로그가 없습니다.")
    return {"session_id": session_id, "events": events, "verdicts": db.get_verdicts(session_id)}


@log_router.delete("/{session_id}", status_code=204)
def delete_log(session_id: str):
    if db.delete_session(session_id) == 0:
        raise HTTPException(404, "그 세션의 실행 로그가 없습니다.")
    return Response(status_code=204)


# ── 상태 · Tool 목록 ────────────────────────────────────────────
meta_router = APIRouter(prefix="/api", tags=["meta"])


@meta_router.get("/status", response_model=StatusOut)
def status():
    from rag import index
    return {"keys": {name: bool(config.key(name)) for name in
                     (config.GMS_KEY_NAME, config.DATA_GO_KR_KEY_NAME, config.KAKAO_KEY_NAME)},
            "rag_index_count": index.count(), "logging_agent": config.LOGGING_ENABLED,
            "disclaimer": config.DISCLAIMER}


@meta_router.get("/tools")
def tools():
    return catalog()
