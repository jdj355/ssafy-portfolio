"""4.3 ~ 4.5 확인 — 실행 중인 백엔드 API 를 불러 결과를 docs/verification/api_*.md 에 남긴다.

실행: python check_api.py [http://localhost:8000]
"""
import json
import sys
from datetime import datetime

import requests

sys.stdout.reconfigure(encoding="utf-8")
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000") + "/api"
lines = []


def log(s=""):
    print(s)
    lines.append(s)


def j(x, n=600):
    return json.dumps(x, ensure_ascii=False)[:n]


def chat(msg, sid=None):
    r = requests.post(f"{BASE}/chat", json={"message": msg, "session_id": sid}, timeout=180).json()
    tools = [(e["payload"].get("tool"), e["payload"].get("ok"), e["payload"].get("code"))
             for e in r["trace"] if e["type"] == "tool_result"]
    log(f"- 요청: `{msg}`")
    log(f"  - 의도: {r['intent']} — {r['intent_reason']}")
    log(f"  - 조건: {j(r['conditions'])} (이번에 바뀐 것: {r['changed']}, 부족: {r['missing']})")
    log(f"  - Tool: {tools} · 재계획 {r['replan_count']}회 · {r['duration_ms']}ms")
    log(f"  - 답변: {r['answer'][:400]!r}")
    return r


def main():
    log(f"# API 확인 ({datetime.now():%Y-%m-%d %H:%M}, {BASE})\n")
    log("## 상태"); log(j(requests.get(f"{BASE}/status").json()))

    log("\n## 대화 (F3005 ~ F3011)")
    r1 = chat("안녕! 넌 뭘 할 수 있어?")
    chat("어린이부루펜시럽 부작용이 뭐야?", r1["session_id"])
    chat("아이가 열나는데 시럽 해열제 추천해줘", r1["session_id"])
    chat("7살이야. 역삼역 근처에서 토요일 밤 9시에 살 수 있으면 좋겠어", r1["session_id"])

    log("\n## 계획 관리 (F3015, F3016)")
    a = requests.post(f"{BASE}/plans", json={"drug_name": "어린이타이레놀현탁액(아세트아미노펜)",
                                             "ingredients": ["아세트아미노펜"], "plan_date": "2026-11-21",
                                             "start_time": "21:00", "end_time": "01:00"}).json()
    log(f"- 저장 1: #{a['plan']['plan_id']} {a['plan']['created_at']} 겹침 {a['overlaps']}")
    b = requests.post(f"{BASE}/plans", json={"drug_name": "챔프시럽(아세트아미노펜)", "ingredients": ["아세트아미노펜"],
                                             "plan_date": "2026-11-21", "start_time": "22:00",
                                             "end_time": "23:00"}).json()
    log(f"- 저장 2(같은 날 겹침): #{b['plan']['plan_id']} 저장됨, 겹침 {j(b['overlaps'])}")
    pid = b["plan"]["plan_id"]
    log(f"- 목록: {[(p['plan_id'], p['drug_name'], p['plan_date'], p['start_time']) for p in requests.get(f'{BASE}/plans').json()]}")
    log(f"- 상세: {j(requests.get(f'{BASE}/plans/{pid}').json(), 300)}")
    u = requests.put(f"{BASE}/plans/{pid}", json={"plan_date": "2026-11-22", "start_time": "09:00"}).json()
    log(f"- 수정: 날짜 {u['plan']['plan_date']} 시각 {u['plan']['start_time']} 수정일시 {u['plan']['updated_at']} 겹침 {u['overlaps']}")
    log(f"- 잘못된 시각 25:00 → HTTP {requests.post(f'{BASE}/plans', json={'drug_name': 'x', 'plan_date': '2026-11-21', 'start_time': '25:00'}).status_code}")
    log(f"- 삭제 #{pid} → HTTP {requests.delete(f'{BASE}/plans/{pid}').status_code}, 다시 조회 → HTTP {requests.get(f'{BASE}/plans/{pid}').status_code}")

    log("\n## 실행 로그 (F3013, F3014, F3020)")
    sessions = requests.get(f"{BASE}/logs").json()
    log(f"- 세션 목록 {len(sessions)}개: {j(sessions[:3], 400)}")
    sid = r1["session_id"]
    d = requests.get(f"{BASE}/logs/{sid}").json()
    log(f"- 세션 {sid} 이벤트 {len(d['events'])}개, 실행 {len({e['run_id'] for e in d['events']})}회, "
        f"다른 세션 섞임: {any(e['session_id'] != sid for e in d['events'])}")
    log(f"- 이벤트 종류: {sorted({e['type'] for e in d['events']})}")
    intents = [e["payload"] for e in d["events"] if e["type"] == "decision" and e["payload"].get("kind") == "intent"]
    log(f"- LLM 판단 기록(의도 + 이유): {j(intents[:2], 400)}")
    log(f"- 판정: {[(v['run_id'], v['status'], [w['rule'] for w in v['warnings']]) for v in d['verdicts']]}")
    log(f"- 수정 API: PUT → HTTP {requests.put(f'{BASE}/logs/{sid}').status_code}, "
        f"PATCH → HTTP {requests.patch(f'{BASE}/logs/{sid}').status_code} (없음)")

    out = __import__("config").PROJECT_ROOT / "docs" / "verification"
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"api_{datetime.now():%Y%m%d_%H%M}.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n→ {p}")


if __name__ == "__main__":
    sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
    main()
