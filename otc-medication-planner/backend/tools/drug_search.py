"""F3002 후보 조회 Tool — 식약처 의약품개요정보(e약은요)

증상(효능) 키워드로 일반의약품 후보 목록을 확보한다.
다음 Tool(DUR 조회)의 입력이 될 품목기준코드(item_id)와 제품명을 뽑아 돌려준다.
"""
import re

import config
from tools.base import (BAD_ARGUMENT, INVALID_KEY, NO_DATA, UPSTREAM_ERROR,
                        data_go_kr_error, fail, http_get, ok)

# 사용자가 쓰는 말 → e약은요 효능 문구에 실제로 나오는 말.
# 요청한 기준과 실제 조회한 기준이 다르면 응답에 밝힌다. (F3002)
SYMPTOM_ALIASES = {
    "열": "해열", "발열": "해열", "고열": "해열",
    "머리": "두통", "머리아픔": "두통",
    "목": "인후", "목감기": "인후", "목아픔": "인후",
    "콧물감기": "콧물", "코감기": "콧물",
    "체함": "소화", "체했": "소화", "소화불량": "소화",
    "배탈": "설사", "속쓰림": "위산",
}

FORMS = {  # 제품명에 든 말 → 제형
    "시럽": "시럽", "현탁액": "시럽", "액": "액제", "츄어블": "츄어블정", "정": "정제",
    "연질캡슐": "연질캡슐", "캡슐": "캡슐", "산": "가루", "과립": "과립",
}


def _clean(text):
    if not text:
        return None
    text = re.sub(r"<[^>]+>", " ", str(text))
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


SUPPLEMENT_WORDS = ("비타민", "육체피로", "영양", "자양강장", "결핍증", "체력 저하")
COLD_WORDS = ("감기", "콧물", "기침", "가래", "인후", "코막힘", "해열")


def _relevance(item: dict, keyword: str) -> tuple:
    """작을수록 관련이 크다. (보조 효능 여부, 종합감기약 감점, 효능 문장에서 증상 단어가 나오는 위치)"""
    eff = item.get("efficacy") or ""
    pos = eff.find(keyword)
    pos = pos if pos >= 0 else 10_000
    supplement = any(w in eff[: max(pos, 0) + 1 or 60] for w in SUPPLEMENT_WORDS) or any(
        w in eff[:30] for w in SUPPLEMENT_WORDS)
    cold_combo = "감기의 여러 증상" in eff and keyword not in COLD_WORDS
    return (supplement, cold_combo, pos)


def _diversify(items: list[dict]) -> list[dict]:
    """같은 성분(제품명 괄호) 또는 같은 효능 문장인 약은 첫 번째만 앞에 두고 나머지는 뒤로 보낸다 (순서는 유지)."""
    first, rest, seen = [], [], set()
    for it in items:
        name = re.sub(r"\(수출.*?\)", "", it.get("name") or "")
        m = re.search(r"\(([가-힣]+)", name)
        keys = {re.sub(r"\s", "", (it.get("efficacy") or ""))[:22]}
        if m:
            keys.add(m.group(1))
        (rest if keys & seen else first).append(it)
        seen |= keys
    return first + rest


def _form_of(name: str):
    base = re.sub(r"\(.*?\)", "", name or "")
    for word, form in FORMS.items():
        if word in base:
            return form
    return None


def search_drugs(symptom: str | None = None, form: str | None = None, limit: int | None = None,
                 exclude_ids: list[str] | None = None, item_name: str | None = None):
    symptom = (symptom or "").strip()
    item_name = (item_name or "").strip()
    if not symptom and not item_name:
        return fail(BAD_ARGUMENT, "symptom(증상 또는 효능) 또는 item_name(제품명) 중 하나는 필수입니다.")
    limit = limit or config.DRUG_SEARCH_LIMIT          # 기본값: 10건
    if not 1 <= limit <= 50:
        return fail(BAD_ARGUMENT, "limit 은 1~50 사이여야 합니다.")
    key = config.key(config.DATA_GO_KR_KEY_NAME)
    if not key:
        return fail(INVALID_KEY, f"{config.DATA_GO_KR_KEY_NAME}가 설정되지 않았습니다.")

    notes = []
    params = {"serviceKey": key, "pageNo": 1, "numOfRows": 100, "type": "json"}
    if item_name:
        query = item_name
        params["itemName"] = item_name
    else:
        query = SYMPTOM_ALIASES.get(symptom, symptom)
        params["efcyQesitm"] = query
        if query != symptom:
            notes.append(f"'{symptom}'은 허가 문구에 쓰이는 '{query}'(으)로 바꿔 조회했습니다.")

    res, err = http_get(config.EASY_DRUG_URL, timeout=config.HTTP_TIMEOUT, params=params)
    if err:
        return err
    err = data_go_kr_error(res.text)
    if err:
        return err
    try:
        body = res.json()["body"]
    except (ValueError, KeyError):
        return fail(UPSTREAM_ERROR, "e약은요 응답 형식을 읽지 못했습니다.")

    exclude = set(exclude_ids or [])
    items = []
    for it in body.get("items") or []:
        item_id = str(it.get("itemSeq") or "").strip()
        if not item_id or item_id in exclude:
            continue
        name = _clean(it.get("itemName"))
        items.append({
            "item_id": item_id,
            "name": name,
            "company": _clean(it.get("entpName")),
            "form": _form_of(name),                       # 모르면 None
            "efficacy": _clean(it.get("efcyQesitm")),
            "usage": _clean(it.get("useMethodQesitm")),    # 연령 · 용법 판단 근거
            "warning": _clean(it.get("atpnWarnQesitm")),
            "interaction": _clean(it.get("intrcQesitm")),
        })
    if not items:
        what = "제품명" if item_name else "효능"
        return fail(NO_DATA, f"'{query}' {what}으로 찾은 일반의약품이 없습니다.")

    if not item_name:      # 관련도 순 정렬: API 순서는 관련도와 무관하다
        items.sort(key=lambda it: _relevance(it, query))
        main = [it for it in items if not _relevance(it, query)[0]]
        supplements = [it for it in items if _relevance(it, query)[0]]
        items = _diversify(main) + _diversify(supplements)     # 보조 효능 약은 다양화 후에도 맨 뒤
        notes.append("효능 문장에서 증상이 앞에 나오는 약을 먼저, 비타민 · 영양 보급처럼 보조 효능인 약은 뒤로, "
                     "같은 성분 · 같은 효능의 약은 하나만 앞에 두도록 정렬했습니다.")

    if form:
        matched = [it for it in items if it["form"] and form in it["form"]]
        if matched:
            items = matched
        else:
            notes.append(f"제형 '{form}'인 약이 없어 제형 조건 없이 돌려줍니다.")

    return ok({
        "requested": {"symptom": symptom or None, "item_name": item_name or None, "form": form},
        "queried": {"item_name" if item_name else "efficacy_keyword": query, "form": form},
        "total": len(items),
        "items": items[:limit],
        "notes": notes,                 # 요청 기준과 실제 기준이 다르면 여기에 밝힌다
        "source": "식약처 의약품개요정보(e약은요)",
    })
