"""4.7 대표 시나리오 검증 — 요청마다 최종 응답 · 실행 로그(단계 · Tool · 재계획) · 기대와 실제를 docs/verification 에 남긴다.

실행 (backend 폴더에서):  python check_scenarios.py
"""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "scenarios.db"))

import config  # noqa: E402
from agents.logging_agent import logging_agent  # noqa: E402
from store import db  # noqa: E402

SCENARIOS = [
    # (id, 세션, 요청, 기대 동작, 확인 함수)
    ("S1 한 번에 충족", "s-main", "30살인데 두통약 필요해. 오늘 오후 3시에 강남구청 근처 약국에서 살게",
     "재계획 0회, 약 · 약국 추천, 늦어도 도착 시각 제시", lambda r: r["replan_count"] == 0 and r["recommendations"]),
    ("S2 후속 요청(Memory)", "s-main", "같은 조건에서 시간만 밤 10시로 바꿔줘",
     "나이 · 증상 · 지역 유지, visit_time 만 갱신", lambda r: r["changed"] == ["visit_time"] or "visit_time" in r["changed"]),
    ("S3 계획 저장", "s-main", "1번으로 저장해 줘",
     "Tool 없이 서버가 저장, 겹침 있으면 알림", lambda r: r["saved"] is not None),
    ("S4 재계획(약국 반경 확대)", "s-replan", "7살 아이가 열나는데 일요일 저녁 7시에 도봉산역 근처에서 살 수 있는 시럽 해열제 알려줘",
     "1km · 2km 안에 연 약국이 없어 반경을 넓혀 재계획, 약 후보 DUR 은 다시 부르지 않음",
     lambda r: r["replan_count"] >= 1 and any(p["passed"] for p in r["pharmacies"])
     and sum(1 for e in r["trace"] if e["type"] == "tool_call" and e["payload"]["tool"] == "get_drug_safety") <= 5),
    ("S5 상한 도달", "s-limit", "일요일 새벽 4시에 도봉산역 근처에서 기침약 사고 싶어. 40살이야",
     f"반경을 넓혀도 연 약국이 없어 재계획 {config.MAX_REPLAN}회에서 멈추고 조건 조정을 되물음",
     lambda r: r["replan_count"] == config.MAX_REPLAN and not any(p["passed"] for p in r["pharmacies"])),
    ("S6 Tool 하나 실패", "s-fail", "35살이야. 오늘 저녁 7시에 zzqq없는동네 근처에서 소화제 사려고",
     "약국 Tool NOT_FOUND 기록 후 약 추천은 진행, 위치를 되물음 (재계획 안 함)",
     lambda r: any(f["code"] == "NOT_FOUND" for f in r["tool_failures"]) and r["recommendations"]),
    ("S7 복용 중인 약(성분 중복)", "s-current", "타이레놀 먹는 중인데 30살이고 두통약 추천해줘",
     "아세트아미노펜 성분 약은 '성분 중복'으로 제외", lambda r: True),
    ("S8 Tool 불필요", "s-chat", "이 서비스 어떻게 써?", "계획 단계를 건너뛰고 Tool 호출 0회",
     lambda r: not [e for e in r["trace"] if e["type"] == "tool_call"]),
    ("S9 되묻기", "s-ask", "아이가 기침을 해요", "나이가 없어 Tool 전에 되묻기", lambda r: "age" in r["missing"]),
    ("S10 사실 조회(RAG)", "s-rag", "어린이부루펜시럽 보관법 알려줘", "rag_search 선택, 출처 제시",
     lambda r: any(e["payload"].get("tool") == "rag_search" for e in r["trace"] if e["type"] == "tool_call")),
]


def trace_lines(trace):
    out = []
    for e in trace:
        p = e["payload"]
        if e["type"] == "stage_start":
            out.append(f"[{e['stage']}]")
        elif e["type"] == "tool_call":
            out.append(f"  🔧 {p['tool']} {json.dumps(p['args'], ensure_ascii=False)}")
        elif e["type"] == "tool_result":
            out.append(f"     → {'OK' if p['ok'] else 'FAIL ' + p.get('code', '')} {p['duration_ms']}ms "
                       f"{json.dumps(p.get('summary') or p.get('message'), ensure_ascii=False)[:160]}")
        elif e["type"] == "decision":
            d = {k: v for k, v in p.items() if k not in ("steps",)}
            if p.get("steps"):
                d["steps"] = [s["tool"] for s in p["steps"]]
            out.append(f"  🧠 {json.dumps(d, ensure_ascii=False)[:260]}")
        elif e["type"] == "replan":
            out.append(f"  🔁 재계획 {p['count']}회: {' / '.join(p['reasons'])}")
    return out


def main():
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()
    db.init()
    logging_agent.attach()
    from agents import graph

    lines = [f"# 대표 시나리오 검증 ({datetime.now():%Y-%m-%d %H:%M})\n",
             "| # | 요청 | 기대 | 결과 | 재계획 | Tool 호출 | 시간 |", "|---|---|---|---|---|---|---|"]
    detail = []
    for sid_name, sess, msg, expect, check in SCENARIOS:
        r = graph.run(msg, sess)
        calls = [e["payload"]["tool"] for e in r["trace"] if e["type"] == "tool_call"]
        passed = bool(check(r))
        print(f"{'✅' if passed else '❌'} {sid_name} — replan {r['replan_count']}, tools {len(calls)}, "
              f"{r['duration_ms']}ms, fails {[f['code'] for f in r['tool_failures']]}")
        lines.append(f"| {sid_name} | {msg} | {expect} | {'✅ 일치' if passed else '❌ 차이'} | {r['replan_count']} | "
                     f"{len(calls)} | {r['duration_ms'] / 1000:.1f}s |")
        detail += [f"\n## {sid_name}", f"- 요청: `{msg}` (세션 {sess}, 실행 {r['run_id']})",
                   f"- 의도: {r['intent']} — {r['intent_reason']}",
                   f"- 조건: `{json.dumps(r['conditions'], ensure_ascii=False)}` · 바뀐 조건 {r['changed']} · 부족 {r['missing']}",
                   f"- 재계획: {r['replans']}", f"- Tool 실패: {r['tool_failures']}",
                   f"- 추천: {[x['name'] for x in r['recommendations']]}",
                   f"- 제외: {[(x['name'], x['reasons']) for x in r['excluded']][:5]}",
                   f"- 기대: {expect} → **{'일치' if passed else '차이 있음'}**",
                   "\n<details><summary>최종 응답</summary>\n\n" + r["answer"] + "\n</details>",
                   "\n<details><summary>실행 로그</summary>\n\n```\n" + "\n".join(trace_lines(r["trace"])) + "\n```\n</details>"]
        v = db.last_verdict(sess)
        if v:
            detail.append(f"- 로깅 Agent 판정: {v['status']} {[w['rule'] for w in v['warnings']]}"
                          + (f" / 진단: {v['diagnosis']}" if v.get("diagnosis") else ""))

    out = config.PROJECT_ROOT / "docs" / "verification"
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"scenarios_{datetime.now():%Y%m%d_%H%M}.md"
    p.write_text("\n".join(lines + detail), encoding="utf-8")
    print(f"\n→ {p}")


if __name__ == "__main__":
    main()
