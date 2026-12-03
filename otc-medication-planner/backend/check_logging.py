"""4.3 · 4.6(F3020) 확인 — 로깅 Agent 분리, LLM 미사용, 이상 징후 판정 · 진단.

실행 (backend 폴더에서):  python check_logging.py
별도 DB(data/check_logging.db)를 쓴다.
"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
os.environ["DB_PATH"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "check_logging.db")

import config  # noqa: E402
from agents.logging_agent import LoggingAgent  # noqa: E402
from events.bus import Emitter  # noqa: E402
from store import db  # noqa: E402

lines = []


def log(s=""):
    print(s)
    lines.append(s)


def fake_run(agent, sid, name, build):
    """메인 Agent 가 낼 법한 이벤트를 직접 발행해 한 실행을 만든다."""
    em = Emitter(sid, f"{name}")
    em.emit("run_start", None, message=name)
    build(em)
    em.emit("run_end", None)
    v = db.get_verdicts(sid)
    v = next(x for x in v if x["run_id"] == name)
    return v


def main():
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()
    db.init()
    log(f"# 로깅 Agent · 이상 징후 확인 ({datetime.now():%Y-%m-%d %H:%M})\n")

    # 1) 로깅 Agent 없이 메인 Agent 실행 (발행이 구독자에 의존하지 않음)
    from agents import graph
    log("## 1. 로깅 Agent 를 연결하지 않고 메인 Agent 실행")
    r = graph.run("안녕! 넌 뭘 할 수 있어?", "no-logger")
    log(f"- 응답 정상: {bool(r['answer'])}, 화면용 trace 이벤트 {len(r['trace'])}개, "
        f"저장된 로그 {len(db.session_events('no-logger'))}개 (구독자가 없으니 0)")

    # 2) 로깅 Agent 연결: 수집 · 저장에 LLM 미사용, 세션 분리
    agent = LoggingAgent(diagnose=True)
    agent.attach()
    log("\n## 2. 로깅 Agent 연결 후 실행 — 수집 · 저장 · 판정에는 LLM 을 쓰지 않는다")
    before = agent.llm_calls
    ra = graph.run("안녕!", "session-A")
    rb = graph.run("어린이부루펜시럽 보관법 알려 줘", "session-B")
    ea, eb = db.session_events("session-A"), db.session_events("session-B")
    log(f"- session-A 이벤트 {len(ea)}개, session-B 이벤트 {len(eb)}개, 섞임: "
        f"{any(e['session_id'] != 'session-A' for e in ea) or any(e['session_id'] != 'session-B' for e in eb)}")
    log(f"- 저장 순서 = 발생 순서: {[e['seq'] for e in eb] == sorted(e['seq'] for e in eb)}")
    log(f"- 정상 실행 판정: A={db.last_verdict('session-A')['status']}, B={db.last_verdict('session-B')['status']}")
    log(f"- 로깅 Agent LLM 호출 수: {agent.llm_calls - before} (정상 · 판정 불가 실행에는 0이어야 함)")

    # 3) F3020 이상 징후 — 일부러 만든 실행들
    log("\n## 3. 이상 징후 판정 (규칙) — 일부러 만든 실행")
    sid = "anomaly-test"

    def repeated(em):
        em.emit("decision", "plan", kind="plan", steps=[{"tool": "search_drugs"}])
        for _ in range(3):
            em.emit("tool_call", "execute", tool="search_drugs", args={"symptom": "해열"})

    def over_replan(em):
        em.emit("decision", "plan", kind="plan", steps=[{"tool": "search_pharmacies"}])
        for i in range(config.MAX_REPLAN):
            em.emit("replan", "replan", count=i + 1, reasons=["반경 확대"])
            em.emit("tool_call", "execute", tool="search_pharmacies", args={"location": "역삼역", "radius_m": 1000 * (i + 2)})

    def unplanned(em):
        em.emit("decision", "plan", kind="plan", steps=[{"tool": "search_drugs"}])
        em.emit("tool_call", "execute", tool="search_drugs", args={"symptom": "기침"})
        em.emit("tool_call", "execute", tool="search_pharmacies", args={"location": "강남역"})

    def no_evidence(em):
        pass

    def normal(em):
        em.emit("decision", "plan", kind="plan", steps=[{"tool": "search_drugs"}, {"tool": "get_drug_safety"}])
        em.emit("tool_call", "execute", tool="search_drugs", args={"symptom": "해열"})
        em.emit("tool_call", "execute", tool="get_drug_safety", args={"item_id": "1"})
        em.emit("tool_call", "execute", tool="get_drug_safety", args={"item_id": "2"})

    for name, fn in [("repeated_call", repeated), ("excessive_replan", over_replan), ("unplanned_call", unplanned),
                     ("no_evidence", no_evidence), ("normal_run", normal)]:
        before = agent.llm_calls
        v = fake_run(agent, sid, name, fn)
        log(f"- **{name}** → 판정 `{v['status']}` · 경고 {[w['rule'] for w in v['warnings']]} · "
            f"LLM 진단 호출 {agent.llm_calls - before}회")
        if v["diagnosis"]:
            log(f"  - 진단(판정과 별도 저장): {v['diagnosis']}")
        elif v["status"] == "anomaly":
            log(f"  - 진단 실패(diagnosis_ok={v['diagnosis_ok']}) — 판정과 로그는 그대로 남음")

    log("\n## 4. 메인 Agent 가 참조하는 형식")
    log(f"- db.last_verdict('{sid}') → {db.last_verdict(sid)}")

    out = config.PROJECT_ROOT / "docs" / "verification"
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"logging_{datetime.now():%Y%m%d_%H%M}.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n→ {p}")


if __name__ == "__main__":
    main()
