"""데이터 영역: SQLite 계획 저장소 · 실행 로그 저장소 · 이상 징후 판정/진단 저장소.

라우터와 Agent 는 이 파일의 함수만 쓴다. 저장 방식을 바꿔도 바깥은 그대로 둔다.
"""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime

import config

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
    plan_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    drug_name    TEXT NOT NULL,
    item_id      TEXT,
    ingredients  TEXT,                 -- JSON 배열
    plan_date    TEXT NOT NULL,        -- YYYY-MM-DD
    start_time   TEXT NOT NULL,        -- HH:MM  약국 방문 · 복용 시작
    end_time     TEXT,                 -- HH:MM  복용 종료(다음 복용 가능 시각). 모르면 NULL
    pharmacy     TEXT,
    memo         TEXT,
    session_id   TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT
);
CREATE TABLE IF NOT EXISTS run_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    run_id      TEXT NOT NULL,
    seq         INTEGER NOT NULL,
    ts          TEXT NOT NULL,
    type        TEXT NOT NULL,
    stage       TEXT,
    payload     TEXT                  -- JSON
);
CREATE INDEX IF NOT EXISTS ix_events_session ON run_events(session_id, id);
CREATE TABLE IF NOT EXISTS run_verdicts (       -- F3020 규칙 판정
    run_id      TEXT PRIMARY KEY,
    session_id  TEXT NOT NULL,
    status      TEXT NOT NULL,                  -- normal | anomaly | undecidable
    warnings    TEXT NOT NULL,                  -- JSON 배열
    judged_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS run_diagnoses (      -- F3020 LLM 진단 (판정과 분리)
    run_id      TEXT PRIMARY KEY,
    diagnosis   TEXT,
    ok          INTEGER NOT NULL,
    created_at  TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def connect():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        con = sqlite3.connect(config.DB_PATH)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()


def init():
    with connect() as con:
        con.executescript(SCHEMA)


# ── 계획 (F3015, F3016) ──────────────────────────────────────────
PLAN_FIELDS = ["drug_name", "item_id", "ingredients", "plan_date", "start_time", "end_time",
               "pharmacy", "memo", "session_id"]


def _plan_row(r) -> dict:
    d = dict(r)
    d["ingredients"] = json.loads(d["ingredients"] or "[]")
    return d


def _minutes(hhmm: str | None):
    if not hhmm:
        return None
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _span(start, end):
    """(시작, 종료) 분. 종료가 없으면 시작 한 점, 종료가 시작보다 이르면 자정을 넘긴 것으로 본다."""
    s, e = _minutes(start), _minutes(end)
    if e is None:
        e = s
    elif e < s:
        e += 24 * 60
    return s, e


def find_overlaps(plan: dict, exclude_id: int | None = None) -> list[dict]:
    """같은 날짜에 시간이 겹치는 계획."""
    s1, e1 = _span(plan["start_time"], plan.get("end_time"))
    out = []
    for p in list_plans(plan_date=plan["plan_date"]):
        if p["plan_id"] == exclude_id:
            continue
        s2, e2 = _span(p["start_time"], p["end_time"])
        if s1 <= e2 and s2 <= e1:
            same = sorted(set(plan.get("ingredients") or []) & set(p["ingredients"]))
            out.append({"plan_id": p["plan_id"], "drug_name": p["drug_name"],
                        "start_time": p["start_time"], "end_time": p["end_time"],
                        "same_ingredients": same})
    return out


def create_plan(plan: dict) -> tuple[dict, list[dict]]:
    overlaps = find_overlaps(plan)          # 막지 않고 알린다
    vals = {k: plan.get(k) for k in PLAN_FIELDS}
    vals["ingredients"] = json.dumps(plan.get("ingredients") or [], ensure_ascii=False)
    with connect() as con:
        cur = con.execute(
            f"INSERT INTO plans ({','.join(PLAN_FIELDS)}, created_at) VALUES ({','.join('?' * len(PLAN_FIELDS))}, ?)",
            [*vals.values(), now()])
        pid = cur.lastrowid
    return get_plan(pid), overlaps


def list_plans(plan_date: str | None = None) -> list[dict]:
    with connect() as con:
        if plan_date:
            rows = con.execute("SELECT * FROM plans WHERE plan_date=? ORDER BY start_time", (plan_date,))
        else:
            rows = con.execute("SELECT * FROM plans ORDER BY plan_date, start_time")
        return [_plan_row(r) for r in rows.fetchall()]


def get_plan(plan_id: int) -> dict | None:
    with connect() as con:
        r = con.execute("SELECT * FROM plans WHERE plan_id=?", (plan_id,)).fetchone()
    return _plan_row(r) if r else None


def update_plan(plan_id: int, changes: dict) -> tuple[dict | None, list[dict]]:
    cur = get_plan(plan_id)
    if not cur:
        return None, []
    merged = {**cur, **{k: v for k, v in changes.items() if k in PLAN_FIELDS}}
    overlaps = find_overlaps(merged, exclude_id=plan_id)
    with connect() as con:
        con.execute(
            "UPDATE plans SET drug_name=?, item_id=?, ingredients=?, plan_date=?, start_time=?, end_time=?, "
            "pharmacy=?, memo=?, updated_at=? WHERE plan_id=?",
            (merged["drug_name"], merged["item_id"], json.dumps(merged["ingredients"] or [], ensure_ascii=False),
             merged["plan_date"], merged["start_time"], merged["end_time"], merged["pharmacy"], merged["memo"],
             now(), plan_id))
    return get_plan(plan_id), overlaps


def delete_plan(plan_id: int) -> bool:
    with connect() as con:
        return con.execute("DELETE FROM plans WHERE plan_id=?", (plan_id,)).rowcount > 0


# ── 실행 로그 (F3013, F3014) — 덧붙이기 · 조회 · 삭제만. 수정 함수는 두지 않는다 ──
def append_event(e: dict):
    with connect() as con:
        con.execute("INSERT INTO run_events (session_id, run_id, seq, ts, type, stage, payload) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (e["session_id"], e["run_id"], e["seq"], e["ts"], e["type"], e.get("stage"),
                     json.dumps(e.get("payload") or {}, ensure_ascii=False, default=str)))


def list_sessions() -> list[dict]:
    with connect() as con:
        rows = con.execute(
            "SELECT session_id, COUNT(DISTINCT run_id) AS runs, COUNT(*) AS events, "
            "MIN(ts) AS started_at, MAX(ts) AS last_at FROM run_events GROUP BY session_id ORDER BY last_at DESC")
        return [dict(r) for r in rows.fetchall()]


def session_events(session_id: str, run_id: str | None = None) -> list[dict]:
    q, args = "SELECT * FROM run_events WHERE session_id=?", [session_id]
    if run_id:
        q, args = q + " AND run_id=?", args + [run_id]
    with connect() as con:
        rows = con.execute(q + " ORDER BY id", args).fetchall()
    return [{**dict(r), "payload": json.loads(r["payload"] or "{}")} for r in rows]


def delete_session(session_id: str) -> int:
    with connect() as con:
        runs = [r[0] for r in con.execute("SELECT DISTINCT run_id FROM run_events WHERE session_id=?",
                                          (session_id,))]
        n = con.execute("DELETE FROM run_events WHERE session_id=?", (session_id,)).rowcount
        con.execute("DELETE FROM run_verdicts WHERE session_id=?", (session_id,))
        con.executemany("DELETE FROM run_diagnoses WHERE run_id=?", [(r,) for r in runs])
    return n


# ── 이상 징후 (F3020) ────────────────────────────────────────────
def save_verdict(run_id, session_id, status, warnings):
    with connect() as con:
        con.execute("INSERT OR REPLACE INTO run_verdicts VALUES (?,?,?,?,?)",
                    (run_id, session_id, status, json.dumps(warnings, ensure_ascii=False), now()))


def save_diagnosis(run_id, diagnosis, ok):
    with connect() as con:
        con.execute("INSERT OR REPLACE INTO run_diagnoses VALUES (?,?,?,?)", (run_id, diagnosis, int(ok), now()))


def get_verdicts(session_id: str) -> list[dict]:
    with connect() as con:
        rows = con.execute(
            "SELECT v.*, d.diagnosis, d.ok AS diagnosis_ok FROM run_verdicts v "
            "LEFT JOIN run_diagnoses d ON d.run_id = v.run_id WHERE v.session_id=? ORDER BY v.judged_at",
            (session_id,)).fetchall()
    return [{**dict(r), "warnings": json.loads(r["warnings"])} for r in rows]


def last_verdict(session_id: str) -> dict | None:
    v = get_verdicts(session_id)
    return v[-1] if v else None
