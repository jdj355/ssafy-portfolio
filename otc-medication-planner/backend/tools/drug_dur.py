"""F3003 상세정보 Tool — 식약처 DUR 품목정보

후보 약의 품목기준코드(item_id)로 제약 판단에 필요한 안전 속성을 조회한다.
  - 특정연령대금기 · 임부금기 · 병용금기 · 효능군중복 · 용량주의
DUR 목록에 없다는 것은 '해당 금기가 등록되지 않았다'는 뜻이다.
조회 자체가 실패한 항목은 None 으로 두고 판단하지 않는다(NO_DUR_INFO). 임의로 '안전'으로 채우지 않는다.
"""
import re
import time
from concurrent.futures import ThreadPoolExecutor

import config
from tools.base import (BAD_ARGUMENT, FATAL_CODES, INVALID_KEY, NO_DUR_INFO, NOT_FOUND, UPSTREAM_ERROR,
                        data_go_kr_error, fail, http_get, ok)

OPERATIONS = {
    "age_taboo": "getSpcifyAgrdeTabooInfoList03",     # 특정연령대금기
    "pregnancy_taboo": "getPwnmTabooInfoList03",       # 임부금기
    "combination_taboo": "getUsjntTabooInfoList03",    # 병용금기
    "efficacy_duplicate": "getEfcyDplctInfoList03",    # 효능군중복
    "dose_caution": "getCpctyAtentInfoList03",         # 용량주의
}


def _get(d: dict, *names):
    for n in names:
        v = d.get(n)
        if v not in (None, ""):
            return str(v).strip().strip('"').strip()
    return None


def _fetch(operation: str, item_id: str, key: str):
    params = {"serviceKey": key, "itemSeq": item_id, "pageNo": 1, "numOfRows": 100, "type": "json"}
    for attempt in range(2):            # DUR 은 응답이 5초 넘게 걸리기도 한다 → 넉넉히 기다리고 한 번 더
        res, err = http_get(f"{config.DUR_BASE_URL}/{operation}", timeout=20, params=params)
        if not err or err["error"]["code"] in FATAL_CODES:
            break
        time.sleep(0.5)
    if err:
        return None, err
    err = data_go_kr_error(res.text)
    if err:
        return None, err
    try:
        body = res.json()["body"]
    except (ValueError, KeyError):
        return None, fail(UPSTREAM_ERROR, "DUR 응답 형식을 읽지 못했습니다.")
    items = body.get("items") or []
    if isinstance(items, dict):            # 1건일 때 dict 로 오는 경우
        items = [items.get("item", items)]
    return items, None


def _item_exists(item_id: str, key: str) -> bool:
    res, err = http_get(config.EASY_DRUG_URL, timeout=config.HTTP_TIMEOUT, params={
        "serviceKey": key, "itemSeq": item_id, "pageNo": 1, "numOfRows": 1, "type": "json"})
    if err:
        return True            # 확인 못 하면 존재 여부로 막지 않는다 (DUR 결과는 그대로)
    try:
        return bool(res.json()["body"].get("items"))
    except (ValueError, KeyError):
        return True


def _ages(text: str | None):
    """'12세 미만', '만 15세 이하' 같은 문구에서 기준 나이를 뽑는다. 못 뽑으면 None."""
    if not text:
        return None
    m = re.search(r"(\d+)\s*(세|개월)\s*(미만|이하)", text)
    if not m:
        return None
    n = int(m.group(1))
    age_years = n / 12 if m.group(2) == "개월" else n
    return {"under_years": age_years, "inclusive": m.group(3) == "이하", "text": text}


def ingredients_from_name(name: str | None) -> list[str]:
    """제품명 괄호 속 성분: '타이레놀정500밀리그램(아세트아미노펜)' → ['아세트아미노펜']"""
    if not name:
        return []
    out = []
    for inner in re.findall(r"\(([^()]*)\)", name):
        for part in re.split(r"[,·/]", inner):
            part = re.sub(r"\s*\d.*$", "", part).strip()
            if part and not part.isdigit() and "수출" not in part:
                out.append(part)
    return out


_CACHE: dict[str, tuple[float, dict]] = {}   # item_id → (저장 시각, 성공 응답). DUR 은 자주 바뀌지 않는다
CACHE_TTL_SEC = 6 * 3600


def get_drug_safety(item_id: str, item_name: str | None = None):
    item_id = (item_id or "").strip()
    if not item_id.isdigit():
        return fail(BAD_ARGUMENT, "item_id 는 숫자로 된 품목기준코드여야 합니다. (search_drugs 결과의 item_id)")
    key = config.key(config.DATA_GO_KR_KEY_NAME)
    if not key:
        return fail(INVALID_KEY, f"{config.DATA_GO_KR_KEY_NAME}가 설정되지 않았습니다.")
    hit = _CACHE.get(item_id)
    if hit and time.time() - hit[0] < CACHE_TTL_SEC:
        return ok({**hit[1], "cached": True})
    r = _get_drug_safety(item_id, item_name, key)
    if r["ok"] and not r["data"]["unknown_fields"]:
        _CACHE[item_id] = (time.time(), r["data"])
    return r


def _get_drug_safety(item_id: str, item_name: str | None, key: str):

    raw, unknown = {}, []
    with ThreadPoolExecutor(max_workers=len(OPERATIONS)) as pool:    # DUR 5종을 동시에 조회 (NF3005)
        fetched = dict(zip(OPERATIONS, pool.map(lambda op: _fetch(op, item_id, key), OPERATIONS.values())))
    for field in OPERATIONS:
        items, err = fetched[field]
        if err and err["error"]["code"] in FATAL_CODES:
            return err
        if err:
            raw[field] = None          # 확인 못 함 — 판단하지 않는다
            unknown.append(field)
        else:
            raw[field] = items

    if len(unknown) == len(OPERATIONS):
        return fail(NO_DUR_INFO, "DUR 정보를 하나도 확인하지 못해 이 약은 판단하지 않습니다.")

    # DUR 목록이 전부 비면 '금기 없음'인지 '없는 약'인지 구분이 안 된다 → e약은요로 품목이 있는지 확인한다
    if not any(raw.values()) and not unknown and not _item_exists(item_id, key):
        return fail(NOT_FOUND, f"품목기준코드 {item_id} 인 의약품을 찾지 못했습니다.")

    ingredients = set(ingredients_from_name(item_name))
    for rows in raw.values():
        for r in rows or []:
            ing = _get(r, "INGR_KOR_NAME", "INGR_NAME")
            if ing:
                ingredients.update(x.strip() for x in re.split(r"[,/]", ing) if x.strip())

    def first_content(rows):
        return [_get(r, "PROHBT_CONTENT", "REMARK") for r in rows] if rows is not None else None

    age_rows = raw["age_taboo"]
    data = {
        "item_id": item_id,
        "item_name": item_name or next(
            (n for rows in raw.values() for r in rows or [] if (n := _get(r, "ITEM_NAME"))), None),
        "ingredients": sorted(ingredients),
        "age_taboo": None if age_rows is None else [
            _ages(_get(r, "PROHBT_CONTENT")) or {"under_years": None, "text": _get(r, "PROHBT_CONTENT")}
            for r in age_rows],
        "pregnancy_taboo": first_content(raw["pregnancy_taboo"]),
        "combination_taboo": None if raw["combination_taboo"] is None else [
            {"with_item": _get(r, "MIXTURE_ITEM_NAME"), "with_ingredient": _get(r, "MIXTURE_INGR_KOR_NAME"),
             "reason": _get(r, "PROHBT_CONTENT")} for r in raw["combination_taboo"]],
        "efficacy_group": None if raw["efficacy_duplicate"] is None else sorted(
            {g for r in raw["efficacy_duplicate"] if (g := _get(r, "EFFECT_NAME", "SERS_NAME"))}),
        "dose_caution": first_content(raw["dose_caution"]),
        "unknown_fields": unknown,      # 조회 실패로 판단하지 않은 항목
        "source": "식약처 DUR 품목정보",
    }
    return ok(data)
