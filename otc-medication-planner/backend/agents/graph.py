"""메인 Agent (F3005 ~ F3012) — LangGraph

analyze → plan → execute → judge ─┬→ respond → END
                  ↑                └→ replan ─┘ (상한 MAX_REPLAN)
chat · save · 되묻기 · 치명적 실패는 analyze 에서 바로 respond 로 간다(계획 단계를 건너뜀).

모든 단계는 진입 · 종료를 이벤트로 발행하고, Tool 호출 · 결과 · 소요 시간, LLM 판단과 이유도 발행한다.
발행은 events.bus 에만 의존한다. 로깅 Agent 가 없어도 그대로 동작한다.
"""
import contextvars
import json
from concurrent.futures import ThreadPoolExecutor
import re
import time
import uuid
from datetime import date, datetime, timedelta
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

import config
from agents import judge as J
from agents import memory, prompts
from agents.llm import LLMError, chat_json, chat_text, choose_tools
from events.bus import Emitter
from store import db
from tools import registry
from tools.base import FATAL_CODES

_emitter: contextvars.ContextVar[Emitter] = contextvars.ContextVar("emitter")
WINDOW = 5                         # 한 번에 DUR 을 확인할 후보 수
BROADEN = {"해열": "진통", "두통": "진통", "치통": "진통", "생리통": "진통", "콧물": "감기", "기침": "감기",
           "인후": "감기", "가래": "감기", "코막힘": "감기", "소화": "위", "속쓰림": "위", "위산": "위",
           "설사": "정장"}
WEEKDAY = "월화수목금토일"


class State(TypedDict, total=False):
    session_id: str
    run_id: str
    message: str
    intent: str
    intent_reason: str
    conditions: dict
    changed: list
    missing: list
    fatal: dict | None
    steps: list
    results: dict            # Tool 이름 → [{args, ok, code, data?}]  (이번 실행 안에서만)
    candidates: list
    cand_offset: int
    tried_symptoms: list
    safety: dict             # item_id → data | None
    current_safety: list
    current_unknown: list
    pharmacy: dict | None    # 최근 search_pharmacies data
    radius_m: int
    tool_failures: list
    judged_drugs: list
    judged_pharmacies: list
    satisfied: bool
    replan_count: int
    replans: list
    limit_reached: bool
    exhausted: bool
    fact_results: list
    answer: str
    recommendations: list
    saved: dict | None
    notice: str | None
    search_notes: list


def emit(type_: str, stage: str | None = None, **payload):
    return _emitter.get().emit(type_, stage, **payload)


def stage(name: str):
    def deco(fn):
        def wrapper(state: State):
            emit("stage_start", name)
            t = time.time()
            try:
                out = fn(state) or {}
            except Exception as e:                       # 단계 하나가 깨져도 응답은 돌려준다
                emit("error", name, message=f"{type(e).__name__}")
                out = {"fatal": {"code": "INTERNAL", "message": "처리 중 오류가 났습니다."}}
            emit("stage_end", name, duration_ms=int((time.time() - t) * 1000),
                 **out.pop("_end", {}))
            return out
        return wrapper
    return deco


# ── Tool 호출 (F3007) ───────────────────────────────────────────
def call_tool(state: State, name: str, args: dict, purpose: str = "") -> dict:
    emit("tool_call", "execute", tool=name, args=args, purpose=purpose)
    t = time.time()
    r = registry.call(name, args)
    return _record(state, name, args, r, int((time.time() - t) * 1000))


def call_tools_parallel(state: State, name: str, args_list: list[dict], purpose: str = "") -> list[dict]:
    """서로 독립인 같은 Tool 호출을 동시에 실행한다. 이벤트는 호출 순서대로 발행한다(발행은 이 스레드에서만)."""
    if not args_list:
        return []
    for a in args_list:
        emit("tool_call", "execute", tool=name, args=a, purpose=purpose, parallel=True)

    def one(a):
        t = time.time()
        return registry.call(name, a), int((time.time() - t) * 1000)

    with ThreadPoolExecutor(max_workers=min(5, len(args_list))) as pool:
        done = list(pool.map(one, args_list))
    return [_record(state, name, a, r, ms) for a, (r, ms) in zip(args_list, done)]


def _record(state: State, name: str, args: dict, r: dict, ms: int) -> dict:
    rec = {"args": args, "ok": r["ok"]}
    if r["ok"]:
        d = r["data"]
        summary = {k: d[k] for k in ("total", "notes", "radius_m") if isinstance(d, dict) and k in d}
        emit("tool_result", "execute", tool=name, ok=True, duration_ms=ms, summary=summary)
    else:
        rec["code"] = r["error"]["code"]
        emit("tool_result", "execute", tool=name, ok=False, duration_ms=ms, code=r["error"]["code"],
             message=r["error"]["message"])
        state.setdefault("tool_failures", []).append(
            {"tool": name, "args": args, "code": r["error"]["code"], "message": r["error"]["message"]})
        if r["error"]["code"] in FATAL_CODES:
            state["fatal"] = {"code": r["error"]["code"], "message": r["error"]["message"], "tool": name}
    state.setdefault("results", {}).setdefault(name, []).append(rec)
    return r


# ── analyze (F3005) ─────────────────────────────────────────────
def resolve_date(text: str, today: date) -> str | None:
    """'오늘/내일/모레', '(이번 주/다음 주) 토요일' → YYYY-MM-DD. 날짜 말이 없으면 None."""
    rel = {"오늘": 0, "내일": 1, "모레": 2}
    for word, n in rel.items():
        if word in text:
            return (today + timedelta(days=n)).isoformat()
    m = re.search(r"(다음\s*주\s*)?([월화수목금토일])요일", text)
    if not m:
        return None
    target = WEEKDAY.index(m.group(2))
    days = (target - today.weekday()) % 7
    if m.group(1):
        days += 7
    return (today + timedelta(days=days)).isoformat()



@stage("analyze")
def analyze(state: State):
    mem = memory.get(state["session_id"])
    today = date.today()
    try:
        out = chat_json(prompts.ANALYZE_SYSTEM.format(today=today.isoformat(), weekday=WEEKDAY[today.weekday()]),
                        prompts.ANALYZE_USER.format(memory=memory.summary(state["session_id"]),
                                                    message=state["message"]))
    except LLMError as e:
        return {"fatal": {"code": e.code, "message": e.message, "tool": "llm"}, "intent": "error",
                "_end": {"error": e.code}}
    try:                                        # F3020: 로깅 Agent 의 직전 판정을 참조한다
        prev = db.last_verdict(state["session_id"])
    except Exception:
        prev = None
    if prev and prev["status"] == "anomaly":
        emit("decision", "analyze", kind="prior_verdict", run_id=prev["run_id"],
             warnings=[w["rule"] for w in prev["warnings"]], llm=False,
             reason="직전 실행이 이상으로 판정됨 — 이번 실행은 이미 받은 결과를 재사용하고 같은 입력 반복 호출을 하지 않는다")
    intent = out.get("intent") if out.get("intent") in ("plan", "fact", "save", "chat") else "chat"
    reason = out.get("reason") or ""
    new = {k: v for k, v in (out.get("conditions") or {}).items() if v not in (None, "", [])}
    conds, changed = memory.merge_conditions(mem["conditions"], new)
    emit("decision", "analyze", kind="intent", intent=intent, reason=reason, llm=True)

    rule_date = resolve_date(state["message"], today)      # 요일 · 오늘/내일은 규칙으로 계산 (모델보다 우선)
    if rule_date:
        new["visit_date"] = rule_date
        conds["visit_date"] = rule_date
    missing = []
    if intent == "plan":
        if not conds.get("symptom"):
            missing.append("symptom")
        if out.get("child_mentioned") and conds.get("age") is None:
            missing.append("age")
        # 날짜를 말하지 않았으면 조건은 비워 둔다. 약국 Tool 이 기본값(오늘)을 적용하고 notes 에 밝힌다. (F3005)
    if intent == "fact" and not (conds.get("drug_name") or new.get("drug_name")):
        missing.append("drug_name")
    return {"intent": intent, "intent_reason": reason, "conditions": conds, "changed": changed,
            "missing": missing, "radius_m": config.RADIUS_STEPS_M[0], "cand_offset": 0, "tried_symptoms": [],
            "safety": {}, "results": {}, "tool_failures": [], "replan_count": 0, "replans": [],
            "_end": {"intent": intent, "reason": reason, "extracted": new, "changed": changed,
                     "missing": missing}}


def after_analyze(state: State):
    if state.get("fatal") or state.get("missing") or state["intent"] in ("chat", "save"):
        return "respond"
    return "plan"


# ── plan (F3006) ────────────────────────────────────────────────
def pharmacy_args(c: dict, radius_m: int) -> dict:
    """약국 Tool 입력은 요청 분석 결과(지역 · 날짜 · 시각)로 채운다. 방문 시각이 있으면 그 시각에 연 곳만 받는다."""
    args = {"location": c["location"], "visit_date": c.get("visit_date"), "radius_m": radius_m,
            "open_at": c.get("visit_time")}
    return {k: v for k, v in args.items() if v}



@stage("plan")
def plan(state: State):
    c = state["conditions"]
    steps = []
    if state["intent"] == "plan":
        for name in c.get("current_drugs") or []:
            steps.append({"tool": "search_drugs", "args": {"item_name": name, "limit": 1}, "purpose": "current"})
        steps.append({"tool": "search_drugs",
                      "args": {k: v for k, v in {"symptom": c["symptom"], "form": c.get("form"),
                                                 "limit": 20}.items() if v},
                      "purpose": "candidates"})
        steps.append({"tool": "get_drug_safety", "args": {"for_each": "candidates"}, "purpose": "candidates"})
        if c.get("location"):
            steps.append({"tool": "search_pharmacies",
                          "args": pharmacy_args(c, state["radius_m"]), "purpose": "pharmacy"})
        reason = "약 후보 → DUR 확인" + (" → 약국 검색(지역 있음)" if c.get("location") else " (지역 없음: 약국 생략)")
        llm = False
    else:   # fact: 모델이 Tool 을 고른다
        q = f"질문: {state['message']}\n제품명: {c.get('drug_name')}"
        try:
            picked = choose_tools(prompts.FACT_SYSTEM, q, registry.llm_schemas())
        except LLMError as e:
            return {"fatal": {"code": e.code, "message": e.message, "tool": "llm"}, "steps": []}
        for name, args in picked:
            if name == "search_drugs":          # 증상으로 고르는 Tool — 사실 질문에는 쓰지 않는다
                emit("decision", "plan", kind="drop_tool", tool=name, reason="사실 질문에는 후보 조회가 필요 없음",
                     llm=False)
                continue
            if name == "get_drug_safety" and not str(args.get("item_id", "")).isdigit():
                steps.append({"tool": "search_drugs", "args": {"item_name": c.get("drug_name"), "limit": 1},
                              "purpose": "resolve"})
                steps.append({"tool": "get_drug_safety", "args": {"for_each": "resolved"}, "purpose": "fact"})
            elif name in registry.TOOLS:
                steps.append({"tool": name, "args": args, "purpose": "fact"})
        if not steps:
            steps = [{"tool": "rag_search", "args": {"query": f"{c.get('drug_name')} {state['message']}"},
                      "purpose": "fact"}]
        reason = "모델이 질문에 맞는 Tool 을 골랐다"
        llm = True
    emit("decision", "plan", kind="plan", steps=steps, reason=reason, llm=llm)
    return {"steps": steps, "_end": {"steps": [s["tool"] for s in steps]}}


# ── execute (F3007) ─────────────────────────────────────────────
@stage("execute")
def execute(state: State):
    st = dict(state)
    st.setdefault("results", {})
    st.setdefault("tool_failures", [])
    resolved = []
    for step in st.get("steps", []):
        if st.get("fatal") and st["intent"] == "plan":   # 계획은 앞 결과가 다음 입력이라 멈춘다. 사실 질문은 다른 Tool 로 계속
            break
        tool, args, purpose = step["tool"], step["args"], step.get("purpose")
        if tool == "get_drug_safety" and "for_each" in args:
            src = resolved if args["for_each"] == "resolved" else \
                st.get("candidates", [])[st.get("cand_offset", 0): st.get("cand_offset", 0) + WINDOW]
            todo = []
            for cand in src:
                if cand["item_id"] in st["safety"]:          # 재사용: 이미 조회한 약은 다시 부르지 않는다
                    emit("decision", "execute", kind="reuse", tool=tool, item_id=cand["item_id"], llm=False)
                else:
                    todo.append({"item_id": cand["item_id"], "item_name": cand["name"]})
            for args_i, r in zip(todo, call_tools_parallel(st, tool, todo, purpose)):   # 후보끼리는 독립 → 동시에
                st["safety"][args_i["item_id"]] = r["data"] if r["ok"] else None
            continue
        r = call_tool(st, tool, args, purpose)
        if not r["ok"]:
            continue                                         # 실패는 기록하고 다음 단계로
        d = r["data"]
        if tool == "search_drugs" and purpose == "current":
            cur = d["items"][0]
            s = call_tool(st, "get_drug_safety", {"item_id": cur["item_id"], "item_name": cur["name"]}, "current")
            if s["ok"]:
                st.setdefault("current_safety", []).append(s["data"])
            else:
                st.setdefault("current_unknown", []).append(args["item_name"])
        elif tool == "search_drugs" and purpose == "resolve":
            resolved = d["items"][:1]
        elif tool == "search_drugs":
            seen = {c["item_id"] for c in st.get("candidates", [])}
            st["candidates"] = st.get("candidates", []) + [c for c in d["items"] if c["item_id"] not in seen]
            st["search_notes"] = d.get("notes", [])
        elif tool == "search_pharmacies":
            st["pharmacy"] = d
        else:
            st.setdefault("fact_results", []).append({"tool": tool, "data": d})
    # 이번 단계에서 못 찾은 '지금 먹는 약'도 기록
    for s in st.get("steps", []):
        if s.get("purpose") == "current" and s["tool"] == "search_drugs":
            name = s["args"]["item_name"]
            known = [x.get("item_name") for x in st.get("current_safety", [])]
            if not any(name in (k or "") for k in known) and name not in st.get("current_unknown", []):
                st.setdefault("current_unknown", []).append(name)
    keys = ["results", "tool_failures", "candidates", "safety", "current_safety", "current_unknown",
            "pharmacy", "fact_results", "fatal", "search_notes"]
    out = {k: st[k] for k in keys if k in st}
    out["_end"] = {"tool_calls": sum(len(v) for v in st["results"].values()),
                   "failures": len(st["tool_failures"])}
    return out


def after_execute(state: State):
    return "respond" if state["intent"] != "plan" or state.get("fatal") else "judge"


# ── judge (F3008) ───────────────────────────────────────────────
@stage("judge")
def judge(state: State):
    c = state["conditions"]
    window = state.get("candidates", [])[: state.get("cand_offset", 0) + WINDOW]
    drugs = [J.judge_drug(cand, state["safety"].get(cand["item_id"]), c, state.get("current_safety", []))
             for cand in window if cand["item_id"] in state["safety"]]
    pharms = []
    if state.get("pharmacy"):
        pharms = [J.judge_pharmacy(p, c.get("visit_time")) for p in state["pharmacy"]["pharmacies"]]
    drug_ok = sum(d["passed"] for d in drugs)
    ph_ok = sum(p["passed"] for p in pharms)
    need_ph = bool(c.get("location"))
    satisfied = drug_ok > 0 and (not need_ph or ph_ok > 0)
    calc = {"drugs_judged": len(drugs), "drugs_passed": drug_ok, "pharmacies_judged": len(pharms),
            "pharmacies_passed": ph_ok, "visit_time": c.get("visit_time"),
            "travel_buffer_min": config.TRAVEL_BUFFER_MIN, "satisfied": satisfied}
    emit("decision", "judge", kind="constraint", llm=False, **calc)
    return {"judged_drugs": drugs, "judged_pharmacies": pharms, "satisfied": satisfied, "_end": calc}


def after_judge(state: State):
    if state["satisfied"] or state.get("fatal"):
        return "respond"
    if state.get("replan_count", 0) >= config.MAX_REPLAN:
        return "respond"
    return "replan"


# ── replan (F3009) ──────────────────────────────────────────────
@stage("replan")
def replan(state: State):
    c = state["conditions"]
    steps, why, out = [], [], {}
    drug_ok = any(d["passed"] for d in state.get("judged_drugs", []))
    ph_ok = any(p["passed"] for p in state.get("judged_pharmacies", []))

    if not drug_ok:
        offset = state.get("cand_offset", 0) + WINDOW
        tried = state.get("tried_symptoms", []) + [c["symptom"]]
        if offset < len(state.get("candidates", [])):
            out["cand_offset"] = offset
            steps.append({"tool": "get_drug_safety", "args": {"for_each": "candidates"}, "purpose": "candidates"})
            why.append(f"조건을 통과한 약이 없어 다음 후보 {WINDOW}개를 확인 (이미 확인한 약은 재사용)")
        elif BROADEN.get(c["symptom"]) and BROADEN[c["symptom"]] not in tried:
            new_sym = BROADEN[c["symptom"]]
            out.update(cand_offset=len(state.get("candidates", [])), tried_symptoms=tried,
                       conditions={**c, "symptom_broadened": new_sym})
            steps += [{"tool": "search_drugs", "args": {"symptom": new_sym, "limit": 20}, "purpose": "candidates"},
                      {"tool": "get_drug_safety", "args": {"for_each": "candidates"}, "purpose": "candidates"}]
            why.append(f"'{c['symptom']}' 후보가 모두 제외되어 효능을 '{new_sym}'(으)로 넓혀 다시 찾음")
    ph_fail = [f for f in state.get("tool_failures", []) if f["tool"] == "search_pharmacies"]
    # 위치를 못 찾았거나(NOT_FOUND) 여러 곳이면(AMBIGUOUS) 반경을 넓혀도 같다 → 재계획하지 않고 되묻는다
    location_bad = bool(ph_fail) and ph_fail[-1]["code"] in ("NOT_FOUND", "AMBIGUOUS", "BAD_ARGUMENT")
    if location_bad:
        emit("decision", "replan", kind="skip_pharmacy_replan", code=ph_fail[-1]["code"], llm=False,
             reason="위치 문제는 반경을 넓혀도 해결되지 않아 사용자에게 되묻는다")
    if c.get("location") and not ph_ok and not location_bad:
        bigger = [r for r in config.RADIUS_STEPS_M if r > state.get("radius_m", 0)]
        if bigger:
            out["radius_m"] = bigger[0]
            steps.append({"tool": "search_pharmacies",
                          "args": pharmacy_args(c, bigger[0]), "purpose": "pharmacy"})
            why.append(f"방문 시각에 열린 약국이 없어 반경을 {state.get('radius_m')}m → {bigger[0]}m 로 넓힘")

    n = state.get("replan_count", 0) + 1
    if not steps:
        emit("decision", "replan", kind="replan_stop", reason="더 넓힐 대안이 없음", llm=False)
        return {"exhausted": True, "_end": {"exhausted": True}}
    emit("replan", "replan", count=n, reasons=why, steps=steps)
    emit("decision", "replan", kind="plan", steps=steps, reason=" / ".join(why), llm=False)
    rec = {"count": n, "reasons": why}
    return {**out, "steps": steps, "replan_count": n, "replans": state.get("replans", []) + [rec],
            "_end": {"count": n, "reasons": why}}


def after_replan(state: State):
    return "respond" if state.get("exhausted") else "execute"


# ── respond (F3011) ─────────────────────────────────────────────
def _interval_hours(usage: str | None):
    m = re.search(r"(\d+)\s*(?:~|-)?\s*\d*\s*시간\s*(?:이상\s*)?(?:간격|마다)", usage or "")
    return int(m.group(1)) if m else None


FATAL_NOTICE = {
    "INVALID_KEY": "외부 API 키가 설정되지 않았거나 올바르지 않습니다. 관리자에게 .env 설정(공공데이터포털 · 카카오 키)을 확인해 달라고 해 주세요.",
    "NO_KEY": "LLM 키(GMS_KEY)가 설정되지 않았습니다. .env 설정을 확인해 주세요.",
}
MISSING_Q = {"symptom": "어떤 증상(예: 열, 기침, 콧물, 소화불량)에 먹을 약을 찾으시나요?",
             "age": "약을 먹을 아이의 나이(만 나이)를 알려 주세요. 나이에 따라 먹으면 안 되는 약이 있어요.",
             "drug_name": "어떤 약(제품명)에 대해 궁금하신가요?"}


@stage("respond")
def respond(state: State):
    c = state.get("conditions") or {}
    sid = state["session_id"]
    recs, saved, notice = [], None, None

    has_facts = state["intent"] == "fact" and (state.get("fact_results") or any(state.get("safety", {}).values()))
    if state.get("fatal") and not has_facts:
        f = state["fatal"]
        notice = FATAL_NOTICE.get(f["code"], "일시적인 오류로 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.")
        answer = notice
    elif state.get("missing"):
        answer = " ".join(MISSING_Q[m] for m in state["missing"])
    elif state["intent"] == "chat":
        try:
            answer = chat_text(state["message"], system=prompts.CHAT_SYSTEM)
        except LLMError:
            answer = "증상 · 나이 · 지금 먹는 약 · 지역 · 방문 시각을 알려 주시면 맞는 약과 약국을 찾아 계획을 세워 드려요."
    elif state["intent"] == "save":
        answer, saved = _save(state)
    elif state["intent"] == "fact":
        facts = state.get("fact_results", [])
        safety = [v for v in state.get("safety", {}).values() if v]
        fails = state.get("tool_failures", [])
        if not facts and not safety:
            codes = {f["code"] for f in fails}
            answer = ("아직 의약품 문서 색인을 만들지 않아 답할 수 없습니다." if "NO_INDEX" in codes
                      else "질문에 답할 근거를 Tool 로 확인하지 못했습니다.")
        else:
            payload = json.dumps({"facts": facts, "dur": safety}, ensure_ascii=False)[:8000]
            try:
                answer = chat_text(f"[질문]\n{state['message']}\n\n[Tool 결과]\n{payload}",
                                   system=prompts.FACT_RESPOND_SYSTEM)
            except LLMError:
                answer = "근거는 찾았지만 답변을 만들지 못했습니다. 아래 근거를 확인해 주세요."
    else:
        answer, recs = _plan_answer(state)

    if state["intent"] in ("plan", "fact") and notice is None:
        answer = f"{answer}\n\n> ⚠️ {config.DISCLAIMER}"

    last_recs = [{"no": r["no"], "name": r["name"], "item_id": r["item_id"], "ingredients": r["ingredients"],
                  "interval_h": r.get("interval_h"), "pharmacy": (r.get("pharmacy") or {}).get("name")}
                 for r in recs] if recs else None
    memory.remember(sid, conditions=c, last_recs=last_recs, user=state["message"], answer=answer)
    return {"answer": answer, "recommendations": recs, "saved": saved, "notice": notice,
            "_end": {"answer_chars": len(answer), "recommendations": len(recs)}}


def _plan_answer(state: State):
    c = state["conditions"]
    drugs = state.get("judged_drugs", [])
    passed = [d for d in drugs if d["passed"]][:3]
    pharms = [p for p in state.get("judged_pharmacies", []) if p["passed"]][:3]
    cand_by_id = {x["item_id"]: x for x in state.get("candidates", [])}
    recs = []
    for i, d in enumerate(passed, 1):
        cand = cand_by_id.get(d["item_id"], {})
        recs.append({"no": i, **d, "usage": cand.get("usage"), "efficacy": cand.get("efficacy"),
                     "interval_h": _interval_hours(cand.get("usage")),
                     "pharmacy": pharms[0] if pharms else None, "evidence": ["search_drugs", "get_drug_safety"]})
    excluded = [{"name": d["name"], "reasons": d["reasons"]} for d in drugs if not d["passed"]]
    limit = (not state.get("satisfied")) and (state.get("replan_count", 0) >= config.MAX_REPLAN
                                               or state.get("exhausted"))
    facts = {
        "conditions": {k: v for k, v in c.items() if v not in (None, "", [])},
        "recommended": [{"no": r["no"], "name": r["name"], "efficacy": (r.get("efficacy") or "")[:120],
                         "checks": r["checks"], "usage": (r["usage"] or "")[:180]} for r in recs],
        "unchecked": [label for key, label in (("age", "나이"), ("pregnant", "임신 여부"), ("current_drugs", "지금 먹는 약"))
                      if c.get(key) in (None, [], "")],
        "excluded": excluded[:8],
        "pharmacies": [{"name": p["name"], "address": p["address"], "distance_m": p["distance_m"],
                        "open": p["open"], "close": p["close"], "latest_arrival": p["latest_arrival"]}
                       for p in pharms],
        "pharmacies_excluded": [{"name": p["name"], "reason": p["reason"]}
                                for p in state.get("judged_pharmacies", []) if not p["passed"]][:5],
        "replans": state.get("replans", []),
        "replan_limit_reached": limit,
        "tool_failures": [{"tool": f["tool"], "code": f["code"]} for f in state.get("tool_failures", [])],
        "current_drugs_unknown": state.get("current_unknown", []),
        "notes": (state.get("search_notes") or []) + ((state.get("pharmacy") or {}).get("notes") or []),
    }
    ph_fail = [f for f in state.get("tool_failures", []) if f["tool"] == "search_pharmacies"]
    if ph_fail and ph_fail[-1]["code"] in ("NOT_FOUND", "AMBIGUOUS"):
        facts["location_problem"] = ph_fail[-1]["message"]
        facts["instruction"] = ("약국 검색은 위치 문제로 실패했다. 약 추천은 그대로 보여 주고, "
                                "위치를 더 정확히(역 이름 · 구 이름) 알려 달라고 되물어라.")
    elif limit or not recs:
        facts["instruction"] = ("조건을 모두 만족하는 결과를 찾지 못했다. 재계획을 몇 번 했고 왜 실패했는지 밝히고, "
                                "어떤 조건(지역 · 방문 시각 · 제형 등)을 바꾸면 찾을 수 있을지 되물어라.")
    try:
        text = chat_text(json.dumps(facts, ensure_ascii=False), system=prompts.RESPOND_SYSTEM)
    except LLMError:
        text = _fallback_text(facts)
    if recs and facts["unchecked"]:      # 확인하지 못한 조건 안내는 코드가 붙인다 (모델이 문구를 바꾸지 않게)
        text += (f"\n\n💡 {' · '.join(facts['unchecked'])}도 알려 주시면 "
                 "먹으면 안 되는 약을 더 정확히 거를 수 있어요.")
    return text, recs


def _fallback_text(f: dict) -> str:
    lines = ["**추천 약**"] + [f"- {r['no']}. {r['name']} — {'; '.join(r['checks'])}" for r in f["recommended"]]
    lines += ["**약국**"] + [f"- {p['name']} ({p['distance_m']}m, {p['open']}~{p['close']}, 늦어도 {p['latest_arrival']} 도착)"
                           for p in f["pharmacies"]]
    lines += ["**제외**"] + [f"- {e['name']}: {'; '.join(e['reasons'])}" for e in f["excluded"]]
    return "\n".join(lines)


def _save(state: State):
    mem = memory.get(state["session_id"])
    c = state["conditions"]
    recs = mem.get("last_recs") or []
    pick = c.get("pick") or 1
    rec = next((r for r in recs if r["no"] == pick), None)
    if not rec:
        return "저장할 추천이 없습니다. 먼저 증상과 조건을 말씀해 주세요.", None
    start = c.get("visit_time") or datetime.now().strftime("%H:%M")
    end = None
    if rec.get("interval_h"):
        end = J.to_hhmm(J.to_min(start) + rec["interval_h"] * 60)
    plan = {"drug_name": rec["name"], "item_id": rec["item_id"], "ingredients": rec["ingredients"],
            "plan_date": c.get("visit_date") or date.today().isoformat(), "start_time": start, "end_time": end,
            "pharmacy": rec.get("pharmacy"), "memo": f"대화에서 저장 ({pick}번 추천)", "session_id": state["session_id"]}
    saved, overlaps = db.create_plan(plan)
    emit("decision", "respond", kind="save", plan_id=saved["plan_id"], overlaps=len(overlaps), llm=False)
    msg = (f"{saved['plan_date']} {saved['start_time']}" + (f"~{saved['end_time']}" if saved["end_time"] else "")
           + f" '{saved['drug_name']}' 복약 계획을 저장했습니다. (계획 #{saved['plan_id']})")
    if overlaps:
        msg += "\n\n⚠️ 같은 날짜에 시간이 겹치는 계획이 있습니다:\n" + "\n".join(
            f"- #{o['plan_id']} {o['drug_name']} {o['start_time']}" + (f"~{o['end_time']}" if o["end_time"] else "")
            + (f" — **같은 성분: {', '.join(o['same_ingredients'])}** (중복 복용 주의)" if o["same_ingredients"] else "")
            for o in overlaps)
    return msg, {"plan": saved, "overlaps": overlaps}


# ── 그래프 ──────────────────────────────────────────────────────
def build_graph():
    g = StateGraph(State)
    for name, fn in [("analyze", analyze), ("plan", plan), ("execute", execute), ("judge", judge),
                     ("replan", replan), ("respond", respond)]:
        g.add_node(name, fn)
    g.add_edge(START, "analyze")
    g.add_conditional_edges("analyze", after_analyze, {"plan": "plan", "respond": "respond"})
    g.add_conditional_edges("plan", lambda s: "execute" if s.get("steps") and not s.get("fatal") else "respond",
                            {"execute": "execute", "respond": "respond"})
    g.add_conditional_edges("execute", after_execute, {"judge": "judge", "respond": "respond"})
    g.add_conditional_edges("judge", after_judge, {"replan": "replan", "respond": "respond"})
    g.add_conditional_edges("replan", after_replan, {"execute": "execute", "respond": "respond"})
    g.add_edge("respond", END)
    return g.compile()


GRAPH = build_graph()


def run(message: str, session_id: str | None = None) -> dict[str, Any]:
    session_id = session_id or uuid.uuid4().hex[:12]
    run_id = uuid.uuid4().hex[:12]
    em = Emitter(session_id, run_id)
    token = _emitter.set(em)
    t = time.time()
    try:
        em.emit("run_start", None, message=message)
        final = GRAPH.invoke({"session_id": session_id, "run_id": run_id, "message": message},
                             {"recursion_limit": 40})
        em.emit("run_end", None, duration_ms=int((time.time() - t) * 1000), intent=final.get("intent"),
                replan_count=final.get("replan_count", 0))
    finally:
        _emitter.reset(token)
    return {
        "session_id": session_id, "run_id": run_id, "answer": final.get("answer", ""),
        "intent": final.get("intent"), "intent_reason": final.get("intent_reason"),
        "conditions": final.get("conditions") or {}, "changed": final.get("changed") or [],
        "missing": final.get("missing") or [], "recommendations": final.get("recommendations") or [],
        "excluded": [{"name": d["name"], "reasons": d["reasons"]}
                     for d in final.get("judged_drugs", []) if not d["passed"]],
        "pharmacies": final.get("judged_pharmacies") or [],
        "replan_count": final.get("replan_count", 0), "replans": final.get("replans") or [],
        "tool_failures": [{"tool": f["tool"], "code": f["code"], "message": f["message"]}
                          for f in final.get("tool_failures", [])],
        "saved": final.get("saved"), "notice": final.get("notice"),
        "disclaimer": config.DISCLAIMER, "duration_ms": int((time.time() - t) * 1000), "trace": em.trace,
    }
