"""제약 적합성 판단 (F3008) — 규칙으로 계산한다. LLM 을 쓰지 않는다.

약:
  - DUR 조회 실패(None) → 판단하지 않고 제외 ("DUR 확인 불가")
  - 특정연령대금기 'N세 미만' 이고 나이 < N → 제외
  - 용법(e약은요)에 '만 N세 이상'만 있고 나이 < N → 제외 (용법상 대상 아님)
  - 임신 중이고 임부금기 등록 → 제외
  - 지금 먹는 약과 성분이 겹치면 제외 (성분 중복), 병용금기 성분과 겹치면 제외
약국 (방문 시각이 있을 때):
  - 운영시간을 모르면 판단하지 않고 제외
  - open ≤ 방문 시각 이고 방문 시각 + 이동 여유 ≤ close → 가능
  - 실제 재고 · 혼잡은 확인할 수 없으므로 '늦어도 close − 여유 까지 도착'을 역산해 제시한다
"""
import re

import config


def to_min(hhmm: str | None):
    if not hhmm:
        return None
    try:
        h, m = map(int, hhmm.split(":"))
    except ValueError:
        return None
    return h * 60 + m


def to_hhmm(minutes: int) -> str:
    minutes %= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _usage_min_age(usage: str | None):
    """'만 15세 이상', '12세 이상의 소아' 같은 용법 문구에서 가장 낮은 대상 나이. 소아 용량 표가 있으면 None."""
    if not usage:
        return None
    ages = [int(n) for n in re.findall(r"(?:만\s*)?(\d+)\s*세\s*이상", usage)]
    if not ages:
        return None
    if re.search(r"(\d+)\s*(개월|세)\s*(~|-|미만)", usage):   # 연령대별 용량 표 → 어린 나이도 대상
        return None
    return min(ages)


def judge_drug(cand: dict, safety: dict | None, cond: dict, current: list[dict]) -> dict:
    """cand: search_drugs 항목, safety: get_drug_safety data(실패면 None), current: 지금 먹는 약들의 safety data"""
    age, pregnant = cond.get("age"), cond.get("pregnant")
    out = {"item_id": cand["item_id"], "name": cand["name"], "company": cand.get("company"),
           "form": cand.get("form"), "passed": False, "reasons": [], "checks": [],
           "ingredients": (safety or {}).get("ingredients") or []}

    if safety is None:
        out["reasons"].append("DUR 정보를 확인하지 못해 판단하지 않았습니다.")
        return out

    # 연령
    if age is not None:
        taboo = [a for a in (safety.get("age_taboo") or []) if a.get("under_years") is not None]
        hit = [a for a in taboo if age < a["under_years"] or (a.get("inclusive") and age == a["under_years"])]
        if hit:
            out["reasons"].append(f"연령금기: {hit[0]['text']} (복용자 {age}세)")
        elif safety.get("age_taboo") is None:
            out["reasons"].append("연령금기 정보를 확인하지 못해 판단하지 않았습니다.")
        else:
            out["checks"].append(f"DUR 연령금기 해당 없음 ({age}세)")
        min_age = _usage_min_age(cand.get("usage"))
        if min_age is not None and age < min_age:
            out["reasons"].append(f"용법상 만 {min_age}세 이상 대상 (복용자 {age}세)")
    else:    # 나이를 모르면 판정하지 않고, DUR 에 등록된 사실만 알린다
        taboo = safety.get("age_taboo")
        if taboo:
            out["checks"].append(f"연령금기 등록: {taboo[0].get('text')} — 나이를 알려 주시면 판정합니다")
        elif taboo == []:
            out["checks"].append("DUR 연령금기 등록 없음")
    # 임부
    if pregnant is None:
        if safety.get("pregnancy_taboo"):
            out["checks"].append("임부금기 등록 — 임신 중이면 복용하지 마세요")
        elif safety.get("pregnancy_taboo") == []:
            out["checks"].append("DUR 임부금기 등록 없음")
    if not current and safety.get("combination_taboo"):
        names = sorted({t.get("with_ingredient") for t in safety["combination_taboo"] if t.get("with_ingredient")})
        out["checks"].append(f"병용금기 성분: {', '.join(names[:3])}{' 외' if len(names) > 3 else ''}")
    if pregnant:
        if safety.get("pregnancy_taboo") is None:
            out["reasons"].append("임부금기 정보를 확인하지 못해 판단하지 않았습니다.")
        elif safety["pregnancy_taboo"]:
            out["reasons"].append(f"임부금기: {safety['pregnancy_taboo'][0] or '등록됨'}")
        else:
            out["checks"].append("DUR 임부금기 해당 없음")
    # 지금 먹는 약
    mine = set(out["ingredients"])
    if current and not mine:
        # 성분을 모르면 중복을 판단할 수 없다 → '안전'으로 두지 않고 판단하지 않은 채 제외한다
        out["reasons"].append("성분을 확인하지 못해 지금 먹는 약과의 성분 중복을 판단하지 않았습니다.")
    doc_text = " ".join(x or "" for x in (cand.get("efficacy"), cand.get("warning"), cand.get("interaction")))
    for cur in current:
        for ing in cur.get("ingredients") or []:
            if ing and ing not in mine and ing in doc_text:
                out["reasons"].append(f"허가 문서에 '{ing}' 관련 주의가 있음 — 지금 먹는 {cur.get('item_name')}와 함께 먹지 말라는 내용일 수 있어 제외")
    for cur in current:
        both = mine & set(cur.get("ingredients") or [])
        if both:
            out["reasons"].append(f"성분 중복: {', '.join(sorted(both))} — 지금 먹는 {cur.get('item_name')}와 겹침")
        taboo_ings = {t.get("with_ingredient") for t in (safety.get("combination_taboo") or [])}
        clash = taboo_ings & set(cur.get("ingredients") or [])
        if clash:
            out["reasons"].append(f"병용금기: {', '.join(sorted(clash))} ({cur.get('item_name')})")
        if not both and not clash:
            out["checks"].append(f"{cur.get('item_name')}와 성분 중복 · 병용금기 없음")
    if safety.get("dose_caution"):
        out["checks"].append(f"용량주의: {safety['dose_caution'][0]}")
    if mine:
        out["checks"].append(f"성분: {', '.join(sorted(mine))}")
    out["passed"] = not out["reasons"]
    return out


def judge_pharmacy(p: dict, visit_time: str | None) -> dict:
    out = {**p, "passed": True, "reason": None, "latest_arrival": None}
    o, c = to_min(p.get("open")), to_min(p.get("close"))
    if o is not None and c is not None and c <= o:      # 자정 넘김 (예: 09:00 ~ 01:00)
        c += 24 * 60
    if c is not None:
        out["latest_arrival"] = to_hhmm(c - config.TRAVEL_BUFFER_MIN)
    if not visit_time:
        return out
    v = to_min(visit_time)
    if o is None or c is None:
        out.update(passed=False, reason="그 요일 운영시간이 등록되어 있지 않아 판단하지 않았습니다.")
    elif v < o:
        out.update(passed=False, reason=f"{p['open']}에 문을 엶 (방문 {visit_time})")
    elif v + config.TRAVEL_BUFFER_MIN > c:
        out.update(passed=False,
                   reason=f"{p['close']}에 닫음 — 방문 {visit_time}에는 여유 {config.TRAVEL_BUFFER_MIN}분이 안 됨")
    return out
