"""로깅 서브 Agent (F3013, F3020)

- 수집 · 저장: 이벤트를 받는 즉시 세션 단위 실행 로그(SQLite)에 발생 순서대로 덧붙인다. LLM 을 쓰지 않는다.
- 이상 징후 판정(F3020): 실행이 끝나면(run_end) 규칙으로 판정한다. LLM 을 쓰지 않는다.
- 원인 진단(F3020): 이상으로 판정한 실행에만 LLM 으로 3문장 이내 진단. 판정과 따로 저장한다.
  진단이 실패해도 판정과 실행 로그는 그대로 남는다.
"""
import json

import config
from events import bus
from store import db

UNDECIDABLE, NORMAL, ANOMALY = "undecidable", "normal", "anomaly"
REPEAT_LIMIT = 1          # 같은 Tool · 같은 입력은 한 번이면 충분하다 → 2회 이상이면 경고


class LoggingAgent:
    def __init__(self, diagnose: bool = True):
        self.diagnose_enabled = diagnose
        self.llm_calls = 0           # 수집 · 저장 · 판정에서는 늘지 않아야 한다 (4.3 확인)
        self.store_failures = 0

    # ── 구독 콜백 ─────────────────────────────────────────────────
    def on_event(self, e: dict):
        try:
            db.append_event(e)
        except Exception:
            self.store_failures += 1     # 저장 실패해도 대화는 계속된다
        if e["type"] == "run_end":
            try:
                self.judge_run(e["session_id"], e["run_id"])
            except Exception:
                pass

    def attach(self):
        bus.subscribe(self.on_event)

    def detach(self):
        bus.unsubscribe(self.on_event)

    # ── F3020 규칙 판정 ───────────────────────────────────────────
    @staticmethod
    def rule_check(events: list[dict]) -> tuple[str, list[dict]]:
        plans = [e for e in events if e["type"] == "decision" and e["payload"].get("kind") == "plan"]
        calls = [e for e in events if e["type"] == "tool_call"]
        if not events or not plans:
            return UNDECIDABLE, [{"rule": "no_evidence", "detail": "판정 근거(계획 이벤트)가 없습니다."}]

        warnings = []
        seen: dict[str, int] = {}
        for c in calls:
            sig = c["payload"]["tool"] + json.dumps(c["payload"].get("args"), sort_keys=True, ensure_ascii=False)
            seen[sig] = seen.get(sig, 0) + 1
        for sig, n in seen.items():
            if n > REPEAT_LIMIT:
                warnings.append({"rule": "repeated_call", "detail": f"같은 입력으로 {n}회 호출: {sig[:120]}"})

        replans = [e for e in events if e["type"] == "replan"]
        if len(replans) >= config.MAX_REPLAN:
            warnings.append({"rule": "excessive_replan", "detail": f"재계획 {len(replans)}회 (상한 {config.MAX_REPLAN})"})

        planned = set()
        for p in plans:
            planned.update(s["tool"] for s in p["payload"].get("steps", []))
        for c in calls:
            if c["payload"]["tool"] not in planned:
                warnings.append({"rule": "unplanned_call",
                                 "detail": f"계획에 없던 Tool 호출: {c['payload']['tool']} (seq {c['seq']})"})
        return (ANOMALY if warnings else NORMAL), warnings

    def judge_run(self, session_id: str, run_id: str) -> dict:
        events = db.session_events(session_id, run_id)
        status, warnings = self.rule_check(events)
        db.save_verdict(run_id, session_id, status, warnings)
        if status == ANOMALY and self.diagnose_enabled:
            self._diagnose(run_id, events, warnings)
        return {"run_id": run_id, "status": status, "warnings": warnings}

    def _diagnose(self, run_id, events, warnings):
        from agents.llm import chat_text, LLMError
        lines = [f"{e['seq']}. {e['type']} {e['stage'] or ''} {json.dumps(e['payload'], ensure_ascii=False)[:300]}"
                 for e in events]
        prompt = (
            "너는 Agent 실행 기록을 점검하는 엔지니어다. 아래 규칙 경고와 실행 기록을 읽고, "
            "원인이 메인 Agent의 어느 단계(분석/계획/실행/판단/재계획) 쪽 문제인지와 무엇을 고치면 되는지 "
            "세 문장 이내 한국어로 진단하라. 기록에 없는 사실은 지어내지 마라.\n\n"
            f"[경고]\n{json.dumps(warnings, ensure_ascii=False)}\n\n[실행 기록]\n" + "\n".join(lines[:120]))
        try:
            self.llm_calls += 1
            text = chat_text(prompt, max_tokens=400)
            db.save_diagnosis(run_id, text.strip(), True)
        except LLMError:
            db.save_diagnosis(run_id, None, False)


logging_agent = LoggingAgent()
