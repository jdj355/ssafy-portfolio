"""대화 맥락 (F3010)

보관: 누적 조건(conditions), 직전 추천 요약(번호 · 약 이름 · item_id · 성분 · 약국), 최근 대화 3턴 요약.
보관하지 않음: Tool 원본 응답.
갱신: 이번 메시지에서 새로 나온 조건만 덮어쓴다.
"""
_MEM: dict[str, dict] = {}


def get(session_id: str) -> dict:
    return _MEM.setdefault(session_id, {"conditions": {}, "last_recs": [], "history": []})


def merge_conditions(old: dict, new: dict) -> tuple[dict, list[str]]:
    merged, changed = dict(old), []
    for k, v in (new or {}).items():
        if v in (None, "", []):
            continue
        if merged.get(k) != v:
            changed.append(k)
        merged[k] = v
    return merged, changed


def remember(session_id: str, *, conditions=None, last_recs=None, user=None, answer=None):
    m = get(session_id)
    if conditions is not None:
        m["conditions"] = conditions
    if last_recs is not None:
        m["last_recs"] = last_recs
    if user is not None:
        m["history"] = (m["history"] + [{"user": user[:200], "answer": (answer or "")[:300]}])[-3:]


def summary(session_id: str) -> str:
    m = get(session_id)
    lines = []
    if m["conditions"]:
        lines.append(f"누적 조건: {m['conditions']}")
    if m["last_recs"]:
        lines.append("직전 추천: " + ", ".join(f"{r['no']}번 {r['name']}" for r in m["last_recs"]))
    for h in m["history"]:
        lines.append(f"사용자: {h['user']} / 답: {h['answer'][:120]}")
    return "\n".join(lines) or "(없음)"


def clear(session_id: str):
    _MEM.pop(session_id, None)
