"""명세서 4장 필수 확인 항목(4.1 ~ 4.5, 4.8)을 하나씩 실행해 PASS / FAIL 로 판정한다.

실행 (backend 폴더에서):  python check_requirements.py
- 별도 DB(data/requirements_check.db)를 쓴다. 서버를 띄울 필요 없다 (FastAPI TestClient).
- 결과: docs/verification/requirements_check_*.md
"""
import json
import os
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
os.environ["DB_PATH"] = str(HERE.parent / "data" / "requirements_check.db")

import config  # noqa: E402
from store import db  # noqa: E402

if config.DB_PATH.exists():
    config.DB_PATH.unlink()
db.init()

from fastapi.testclient import TestClient  # noqa: E402

from agents import graph  # noqa: E402
from agents.logging_agent import logging_agent  # noqa: E402
from api.main import app  # noqa: E402
from tools.registry import TOOLS, catalog  # noqa: E402

rows: list[tuple] = []          # (절, 요구사항, 확인 내용, 결과, 근거)


def check(section, req, what, ok, evidence=""):
    mark = "WARN" if ok == "warn" else ("PASS" if ok else "FAIL")
    rows.append((section, req, what, mark, str(evidence)[:300]))
    print(f"[{mark}] {section} {req} {what} — {str(evidence)[:160]}")


def is_fail_shape(r):
    return r.get("ok") is False and set(r.get("error", {})) >= {"code", "message"}


def tool_calls(r, name=None):
    return [e["payload"] for e in r["trace"] if e["type"] == "tool_call" and (name is None or e["payload"]["tool"] == name)]


def without_env(name, fn):
    saved = os.environ.pop(name, None)
    try:
        return fn()
    finally:
        if saved is not None:
            os.environ[name] = saved


def main():
    client = TestClient(app)
    client.__enter__()                      # startup: DB 초기화 + 로깅 Agent 연결
    logging_agent.attach()

    # ── 4.1 Tool ────────────────────────────────────────────────
    cat = catalog()
    check("4.1", "F3001", "등록 Tool 목록 · 설명 · 입력 스키마 출력", len(cat) == 4 and all(c["description"] and c["parameters"] for c in cat),
          [(c["name"], c["kind"]) for c in cat])
    check("4.1", "F3001", "외부 API 툴 / 로컬 서버 API 툴 구분",
          {c["name"] for c in cat if c["kind"] == "external"} == {"search_drugs", "get_drug_safety", "search_pharmacies"}
          and [c["name"] for c in cat if c["kind"] == "local"] == ["rag_search"], "")
    bad = {
        "search_drugs": [{}, {"symptom": "zzqqxx"}, {"symptom": "해열", "limit": 999}],
        "get_drug_safety": [{"item_id": "abc"}, {"item_id": "999999999"}, {}],
        "search_pharmacies": [{"location": ""}, {"location": "zzqq없는곳"}, {"location": "역삼역", "visit_date": "2026/11/21"},
                              {"location": "역삼역", "open_at": "9시"}],
        "rag_search": [{"query": ""}, {"query": "x", "k": 99}],
    }
    for name, cases in bad.items():
        res = [TOOLS[name].run(**a) for a in cases]
        check("4.1", "F3001", f"{name} 잘못된 입력 → 예외 없이 실패 형식", all(is_fail_shape(r) for r in res),
              [r["error"]["code"] for r in res if not r["ok"]])
    nokey = {
        "search_drugs": without_env(config.DATA_GO_KR_KEY_NAME, lambda: TOOLS["search_drugs"].run(symptom="해열")),
        "get_drug_safety": without_env(config.DATA_GO_KR_KEY_NAME, lambda: TOOLS["get_drug_safety"].run(item_id="200608160")),
        "search_pharmacies": without_env(config.KAKAO_KEY_NAME, lambda: TOOLS["search_pharmacies"].run(location="역삼역")),
        "rag_search": without_env(config.GMS_KEY_NAME, lambda: TOOLS["rag_search"].run(query="타이레놀 보관")),
    }
    check("4.1", "F3001", "API 키 없음 → INVALID_KEY 실패 형식", all(is_fail_shape(r) and r["error"]["code"] == "INVALID_KEY"
                                                              for r in nokey.values()), {k: v["error"]["code"] for k, v in nokey.items()})

    r = TOOLS["search_drugs"].run(symptom="해열", form="시럽")
    check("4.1", "F3002", "정상 호출 → 후보 목록 + item_id", r["ok"] and all(i["item_id"] for i in r["data"]["items"]),
          r["ok"] and [(i["item_id"], i["name"]) for i in r["data"]["items"][:3]])
    r2 = TOOLS["search_drugs"].run(symptom="기침")
    check("4.1", "F3002", "기준 미지정 시 기본값(limit=10) 적용", r2["ok"] and len(r2["data"]["items"]) == config.DRUG_SEARCH_LIMIT,
          r2["ok"] and len(r2["data"]["items"]))
    r3 = TOOLS["search_drugs"].run(symptom="열")
    check("4.1", "F3002", "요청 기준 ≠ 조회 기준이면 응답에 밝힘", r3["ok"] and r3["data"]["queried"]["efficacy_keyword"] == "해열"
          and any("바꿔 조회" in n for n in r3["data"]["notes"]), r3["ok"] and r3["data"]["notes"][:1])
    first = r["data"]["items"][0]
    s = TOOLS["get_drug_safety"].run(item_id=first["item_id"], item_name=first["name"])
    check("4.1", "F3003", "후보 Tool 의 식별자 → 상세정보 Tool 로 이어짐", s["ok"] and s["data"]["item_id"] == first["item_id"],
          s["ok"] and {k: s["data"][k] for k in ("item_id", "ingredients")})
    fields = ("age_taboo", "pregnancy_taboo", "combination_taboo", "efficacy_group", "dose_caution")
    check("4.1", "F3003", "판단 속성은 목록 또는 null(확인 못 함) — 임의 값으로 채우지 않음",
          s["ok"] and all(s["data"][f] is None or isinstance(s["data"][f], list) for f in fields), "")
    check("4.1", "F3003", "없는 품목 → '금기 없음'으로 채우지 않고 NOT_FOUND",
          TOOLS["get_drug_safety"].run(item_id="999999999")["error"]["code"] == "NOT_FOUND", "")
    p = TOOLS["search_pharmacies"].run(location="역삼역")
    check("4.1", "F3004", "보조 정보: 이름 · 주소 · 링크 반환", p["ok"] and all(x["name"] and x["address"] and x["map_url"]
                                                                       for x in p["data"]["pharmacies"]), p["ok"] and p["data"]["pharmacies"][0]["name"])
    check("4.1", "F3004", "날짜 미지정 시 기본값(오늘) 적용 + 밝힘", p["ok"] and p["data"]["visit_date"] == date.today().isoformat()
          and any("오늘" in n for n in p["data"]["notes"]), p["ok"] and p["data"]["notes"][0])
    hours_ok = p["ok"] and all((x["open"] is None or re.fullmatch(r"\d\d:\d\d", x["open"])) and
                               (x["close"] is None or re.fullmatch(r"\d\d:\d\d", x["close"])) for x in p["data"]["pharmacies"])
    check("4.1", "F3004", "운영시간이 없으면 null (\"\" · 00:00 으로 채우지 않음)", hours_ok, "")
    nd = TOOLS["search_pharmacies"].run(location="한라산 백록담", radius_m=100)
    check("4.1", "F3004", "결과 없음 → 정의한 형식(NO_DATA)", is_fail_shape(nd) and nd["error"]["code"] == "NO_DATA", nd.get("error"))

    # ── 4.2 메인 Agent ──────────────────────────────────────────
    nodes = set(graph.GRAPH.get_graph().nodes) - {"__start__", "__end__"}
    check("4.2", "구조", "LangGraph: 분석 → 계획 → 실행 → 판단 → 응답 (+재계획) 노드",
          nodes == {"analyze", "plan", "execute", "judge", "replan", "respond"}, sorted(nodes))

    a = graph.run("두통약 추천해줘", "rq-extract")
    check("4.2", "F3005", "요청 조건 추출, 없던 조건(나이 · 날짜 · 지역)은 채우지 않음",
          a["conditions"].get("symptom") and not ({"age", "visit_date", "location", "visit_time", "pregnant"} & set(a["conditions"])),
          a["conditions"])
    b = graph.run("7살 아이가 열나는데 토요일 밤 9시에 역삼역 근처에서 시럽 해열제", "rq-cond")
    cb = b["conditions"]
    check("4.2", "F3005", "기준(날짜 · 시각) · 선호(지역 · 제형) · 제약(나이) 추출",
          cb.get("visit_time") == "21:00" and cb.get("age") == 7 and cb.get("form") == "시럽" and "역삼" in (cb.get("location") or "")
          and date.fromisoformat(cb["visit_date"]).weekday() == 5, cb)
    chat = graph.run("이 서비스 어떻게 써?", "rq-chat")
    plan_steps = [e["payload"]["steps"] for e in b["trace"] if e["type"] == "decision" and e["payload"].get("kind") == "plan"]
    check("4.2", "F3006", "Tool 필요 요청과 불필요 요청의 계획이 다름",
          bool(plan_steps) and not tool_calls(chat) and not [e for e in chat["trace"] if e["type"] == "stage_start" and e["stage"] == "plan"],
          f"계획 {[s['tool'] for s in plan_steps[0]]} / chat 계획 단계 없음")
    ids = {i["item_id"] for e in b["trace"] if e["type"] == "tool_call" and e["payload"]["tool"] == "get_drug_safety"
           for i in [e["payload"]["args"]]}
    check("4.2", "F3007", "앞 Tool 결과(item_id)가 다음 Tool 입력으로 전달", len(ids) >= 1, f"DUR 입력 item_id {len(ids)}개")
    f = graph.run("35살이야. 오늘 저녁 7시에 zzqq없는동네 근처에서 소화제 사려고", "rq-fail")
    check("4.2", "F3007", "Tool 하나가 실패해도 나머지 단계 진행",
          any(x["code"] == "NOT_FOUND" for x in f["tool_failures"]) and f["recommendations"], f["tool_failures"][:1])
    ph = [x for x in b["pharmacies"] if x["passed"]]
    calc_ok = all(x["latest_arrival"] and (int(x["close"][:2]) * 60 + int(x["close"][3:]) - config.TRAVEL_BUFFER_MIN) % 1440
                  == int(x["latest_arrival"][:2]) * 60 + int(x["latest_arrival"][3:]) for x in ph if x["close"])
    check("4.2", "F3008", "계산 값(늦어도 도착 = 마감 − 30분)과 충족 여부 일치", bool(ph) and calc_ok,
          ph and {k: ph[0][k] for k in ("name", "open", "close", "latest_arrival")})
    check("4.2", "F3008", "확인 불가 값(재고)은 지어내지 않고 역산 기준 제시",
          "재고" in b["answer"] and "까지" in b["answer"], "응답에 재고 확인 불가 + 늦어도 도착 시각")
    rp = graph.run("7살 아이가 열나는데 일요일 저녁 7시에 도봉산역 근처에서 살 수 있는 시럽 해열제 알려줘", "rq-replan")
    dur_args = [json.dumps(x["args"], sort_keys=True) for x in tool_calls(rp, "get_drug_safety")]
    replan_steps = [s["tool"] for e in rp["trace"] if e["type"] == "replan" for s in e["payload"]["steps"]]
    check("4.2", "F3009", "재계획 시 이미 받은 Tool 결과를 다시 부르지 않음",
          rp["replan_count"] >= 1 and len(dur_args) == len(set(dur_args)) and "get_drug_safety" not in replan_steps
          and "search_drugs" not in replan_steps, f"재계획 {rp['replan_count']}회, 재계획 단계 {replan_steps}, DUR 중복 0")
    lim = graph.run("일요일 새벽 4시에 도봉산역 근처에서 기침약 사고 싶어. 40살이야", "rq-limit")
    check("4.2", "F3009", f"재계획 상한({config.MAX_REPLAN}) 도달 시 멈추고 사유와 함께 응답",
          lim["replan_count"] == config.MAX_REPLAN and lim["answer"] and "재계획" in lim["answer"], f"재계획 {lim['replan_count']}회")
    graph.run("30살인데 두통약 필요해. 오늘 오후 3시에 강남구청 근처 약국에서 살게", "rq-mem")
    m2 = graph.run("같은 조건에서 시간만 밤 10시로 바꿔줘", "rq-mem")
    check("4.2", "F3010", "후속 요청에서 바뀐 조건만 갱신, 나머지 유지",
          m2["changed"] == ["visit_time"] and m2["conditions"].get("age") == 30 and m2["conditions"].get("symptom"),
          {"changed": m2["changed"], "conditions": m2["conditions"]})
    cur = graph.run("타이레놀 먹는 중인데 30살이고 두통약 추천해줘", "rq-cur")
    check("4.2", "F3011", "추천 · 판단 기준 · 근거 Tool, 제외 후보의 제외 사유",
          cur["recommendations"] and all(x["checks"] and x["evidence"] for x in cur["recommendations"])
          and cur["excluded"] and all(x["reasons"] for x in cur["excluded"]),
          {"추천": [x["name"] for x in cur["recommendations"]], "제외": [(x["name"], x["reasons"][0][:30]) for x in cur["excluded"]][:2]})
    check("4.2", "F3011", "위험 도메인: 전문가 조언을 대신하지 않는다는 안내", config.DISCLAIMER in cur["answer"], "")

    # ── 4.3 로깅 ────────────────────────────────────────────────
    ev = db.session_events("rq-replan")
    types = {e["type"] for e in ev}
    check("4.3", "F3012", "단계 진입 · 종료, Tool 호출 요청 · 응답 · 소요 시간 이벤트",
          {"stage_start", "stage_end", "tool_call", "tool_result"} <= types
          and all("duration_ms" in e["payload"] for e in ev if e["type"] == "tool_result"), sorted(types))
    intents = [e["payload"] for e in ev if e["type"] == "decision" and e["payload"].get("kind") == "intent"]
    check("4.3", "F3012", "LLM 판단(의도)과 이유가 이벤트에 남음", intents and intents[0].get("reason") and intents[0].get("llm"),
          intents and {k: intents[0][k] for k in ("intent", "reason")})
    anomalies = [v for sid in [s["session_id"] for s in db.list_sessions()] for v in db.get_verdicts(sid)
                 if v["status"] == "anomaly"]
    check("4.3", "F3013", "로깅 Agent 는 수집 · 저장 · 판정에 LLM 미사용 (LLM 호출 수 = 이상 판정 실행 수)",
          logging_agent.llm_calls == len(anomalies),
          f"로깅 Agent LLM 호출 {logging_agent.llm_calls}회 = 이상 판정 {len(anomalies)}건 "
          f"{[w['rule'] for v in anomalies for w in v['warnings']]} (정상 · 판정 불가 실행은 0회)")
    logging_agent.detach()
    nl = graph.run("안녕!", "rq-nologger")
    logging_agent.attach()
    check("4.3", "F3012", "로깅 Agent 를 연결하지 않아도 메인 Agent 정상 동작",
          nl["answer"] and len(db.session_events("rq-nologger")) == 0, f"응답 {len(nl['answer'])}자, 저장 0건")
    mixed = [e for sid in ("rq-replan", "rq-limit") for e in db.session_events(sid) if e["session_id"] != sid]
    seq_ok = all([e["seq"] for e in db.session_events("rq-replan", run)] == sorted(e["seq"] for e in db.session_events("rq-replan", run))
                 for run in {e["run_id"] for e in ev})
    check("4.3", "F3013", "세션 단위 저장, 다른 세션 섞이지 않음, 발생 순서대로", not mixed and seq_ok, "")
    lst = client.get("/api/logs")
    det = client.get("/api/logs/rq-limit")
    dele = client.delete("/api/logs/rq-nologger-x")
    check("4.3", "F3014", "로그 목록 · 상세(실행 순서) 조회",
          lst.status_code == 200 and det.status_code == 200 and det.json()["events"][0]["type"] == "run_start",
          f"목록 {len(lst.json())}세션, 상세 {len(det.json()['events'])}이벤트")
    d1 = client.delete("/api/logs/rq-chat")
    check("4.3", "F3014", "로그 삭제", d1.status_code == 204 and client.get("/api/logs/rq-chat").status_code == 404
          and dele.status_code == 404, "204 → 다시 조회 404")
    check("4.3", "F3014", "로그 수정 API 없음 (PUT · PATCH → 405)",
          client.put("/api/logs/rq-limit").status_code == 405 and client.patch("/api/logs/rq-limit").status_code == 405, "")

    # ── 4.4 계획 ────────────────────────────────────────────────
    c1 = client.post("/api/plans", json={"drug_name": "어린이타이레놀현탁액(아세트아미노펜)", "ingredients": ["아세트아미노펜"],
                                         "plan_date": "2026-11-21", "start_time": "21:00", "end_time": "01:00"})
    pid = c1.json()["plan"]["plan_id"]
    lp = client.get("/api/plans").json()
    dp = client.get(f"/api/plans/{pid}").json()
    check("4.4", "F3015", "저장 → 목록 · 상세에 핵심 값(약 · 날짜 · 시각)과 생성 일시",
          c1.status_code == 201 and any(x["plan_id"] == pid for x in lp) and dp["plan_date"] == "2026-11-21"
          and dp["start_time"] == "21:00" and dp["created_at"], {k: dp[k] for k in ("drug_name", "plan_date", "start_time", "created_at")})
    c2 = client.post("/api/plans", json={"drug_name": "챔프시럽(아세트아미노펜)", "ingredients": ["아세트아미노펜"],
                                         "plan_date": "2026-11-21", "start_time": "22:00", "end_time": "23:00"})
    check("4.4", "F3015", "같은 날 시간이 겹치면 저장은 하고 겹침을 알림",
          c2.status_code == 201 and c2.json()["overlaps"] and c2.json()["overlaps"][0]["plan_id"] == pid,
          c2.json()["overlaps"])
    up = client.put(f"/api/plans/{pid}", json={"plan_date": "2026-11-22", "start_time": "09:00"})
    after = {x["plan_id"]: x for x in client.get("/api/plans").json()}
    check("4.4", "F3016", "핵심 값 수정 → 목록에 반영", up.status_code == 200 and after[pid]["plan_date"] == "2026-11-22"
          and after[pid]["start_time"] == "09:00" and after[pid]["updated_at"], {k: after[pid][k] for k in ("plan_date", "start_time", "updated_at")})
    dl = client.delete(f"/api/plans/{pid}")
    check("4.4", "F3016", "삭제 → 목록에서 사라짐", dl.status_code == 204 and pid not in {x["plan_id"] for x in client.get("/api/plans").json()}, "")
    sv = graph.run("1번으로 저장해 줘", "rq-mem")
    check("4.4", "F3015", "대화로 계획 확정(저장) — Tool 없이 서버가 저장", sv["saved"] and not tool_calls(sv),
          sv["saved"] and sv["saved"]["plan"]["drug_name"])

    # ── 4.5 서비스 · 화면 ───────────────────────────────────────
    paths = set(client.get("/openapi.json").json()["paths"])
    check("4.5", "F3017", "대화 · 계획 · 로그 API 가 서로 다른 경로",
          {"/api/chat", "/api/plans", "/api/plans/{plan_id}", "/api/logs", "/api/logs/{session_id}"} <= paths, sorted(paths))
    cr = client.post("/api/chat", json={"message": "안녕"})
    need = {"session_id", "run_id", "answer", "intent", "conditions", "recommendations", "excluded", "replan_count", "trace", "disclaimer"}
    check("4.5", "F3017", "요청 · 응답이 정의한 형식(Pydantic)과 일치", cr.status_code == 200 and need <= set(cr.json())
          and client.post("/api/chat", json={"message": ""}).status_code == 422, "빈 메시지 → 422")
    js = (HERE.parent / "frontend" / "app.js").read_text(encoding="utf-8")
    check("4.5", "F3018", "대화 · 계획 관리 · 로그 화면이 백엔드 API 호출",
          all(x in js for x in ('api("/chat"', 'api("/plans"', 'api("/logs"', 'api("/status"')), "frontend/app.js")
    seqs = [e["seq"] for e in rp["trace"]]
    check("4.5", "F3019", "실행 단계 · Tool 호출 이력이 순서대로, 재계획 지점 구분",
          seqs == sorted(seqs) and any(e["type"] == "replan" for e in rp["trace"]) and 'case "replan"' in js, "trace seq 오름차순 + replan 이벤트")
    nk = without_env(config.DATA_GO_KR_KEY_NAME, lambda: client.post("/api/chat", json={"message": "30살 두통약 추천해줘"}).json())
    st = without_env(config.KAKAO_KEY_NAME, lambda: client.get("/api/status").json())
    check("4.5", "F3019", "API 키 누락 시 안내 (응답 notice · 화면 배너)", nk["notice"] and st["keys"][config.KAKAO_KEY_NAME] is False
          and "keyBanner" in js, nk["notice"])
    check("4.5", "F3019", "처리 중 상태 · Tool 실패 안내 표시", "처리 중" in js and "일부 Tool 실패" in js, "frontend/app.js")

    # ── 4.8 비기능 ──────────────────────────────────────────────
    env_vals = [v.strip() for line in (config.PROJECT_ROOT / ".env").read_text(encoding="utf-8").splitlines()
                if "=" in line and not line.startswith("#") and len(v := line.split("=", 1)[1]) > 8]
    leaked = []
    for pth in config.PROJECT_ROOT.rglob("*"):
        if pth.is_file() and not {".venv", "chroma_db", "__pycache__", "ai-core"} & set(pth.parts) and pth.name != ".env" \
                and pth.suffix in {".py", ".md", ".js", ".html", ".css", ".json", ".txt", ".example"}:
            text = pth.read_text(encoding="utf-8", errors="ignore")
            leaked += [str(pth.relative_to(config.PROJECT_ROOT)) for v in env_vals if v in text]
    check("4.8", "NF3001", "소스 · 제출물에 API 키 없음 (.env 만)", not leaked and ".env" in (config.PROJECT_ROOT / ".gitignore").read_text(),
          leaked or "키 값 검색 0건, .gitignore 에 .env")
    resp_text = json.dumps([nk, cr.json()], ensure_ascii=False)
    check("4.8", "NF3002", "화면 응답에 키 · 오류 상세(스택 · 키 든 URL) 없음",
          not any(v in resp_text for v in env_vals) and "Traceback" not in resp_text and "serviceKey" not in resp_text, "")
    check("4.8", "NF3003", "Tool 실패해도 서비스 중단 없음", bool(f["answer"]) and bool(nk["answer"]), "Tool 실패 · 키 없음 요청 모두 응답")
    check("4.8", "NF3004", "재계획 상한으로 무한 반복 없음", lim["replan_count"] <= config.MAX_REPLAN, f"MAX_REPLAN={config.MAX_REPLAN}")
    times = {k: v["duration_ms"] / 1000 for k, v in {"조건 추출": a, "재계획": rp, "상한": lim, "복용 중 약": cur}.items()}
    check("4.8", "NF3005", "대표 요청 처리 시간 (목표 20초 이내)", all(t <= 20 for t in times.values()) or "warn",
          {k: f"{t:.1f}s" for k, t in times.items()})
    dirs = ["frontend", "backend/api", "backend/agents", "backend/tools", "backend/events", "backend/store"]
    check("4.8", "NF3006", "프론트 · 백엔드 분리, Agent · Tool 파일 분리", all((config.PROJECT_ROOT / d).is_dir() for d in dirs), dirs)
    readme = (config.PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    reqdoc = (config.PROJECT_ROOT / "docs" / "요구사항_정의서.md").read_text(encoding="utf-8")
    has_src = all(x in readme for x in ("e약은요", "DUR", "약국", "카카오"))
    limits_filled = "활용신청 후 기록" not in readme + reqdoc and "앱 설정에서 기록" not in reqdoc
    check("4.8", "NF3007", "외부 API 출처 · 이용 조건(호출 한도 · 약관) 기록", (has_src and limits_filled) or ("warn" if has_src else False),
          "출처 기록됨" + ("" if limits_filled else " / 호출 한도 수치 미기록"))

    client.__exit__(None, None, None)

    # ── 결과 문서 ───────────────────────────────────────────────
    n = {k: sum(1 for r in rows if r[3] == k) for k in ("PASS", "WARN", "FAIL")}
    lines = [f"# 필수 요구사항 점검 ({datetime.now():%Y-%m-%d %H:%M})", "",
             f"`backend/check_requirements.py` 실행 결과 — PASS {n['PASS']} · WARN {n['WARN']} · FAIL {n['FAIL']}", "",
             "| 절 | 요구사항 | 확인 내용 | 결과 | 근거 |", "|---|---|---|---|---|"]
    lines += [f"| {s} | {q} | {w} | {'✅' if m == 'PASS' else '⚠️' if m == 'WARN' else '❌'} {m} | {e.replace('|', '/')} |"
              for s, q, w, m, e in rows]
    out = config.PROJECT_ROOT / "docs" / "verification" / f"requirements_check_{datetime.now():%Y%m%d_%H%M}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nPASS {n['PASS']} · WARN {n['WARN']} · FAIL {n['FAIL']}\n→ {out}")


if __name__ == "__main__":
    main()
