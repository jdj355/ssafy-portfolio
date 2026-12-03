"""F3004 보조 정보 Tool — 근처 약국과 방문 요일의 운영시간

1) 카카오 로컬 키워드 검색: 지역명 → 좌표 · 시도 · 시군구
2) 국립중앙의료원 전국 약국 정보(getParmacyListInfoInqire): 시군구의 약국 목록 + 요일별 운영시간
3) 좌표로 거리를 계산해 반경 안의 약국만 남긴다

약국 정보는 어떤 약의 재고가 있는지 알려 주지 않는다. 약과 약국을 임의로 묶지 않는다.
"""
import math
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime

import config
from tools.base import (AMBIGUOUS, BAD_ARGUMENT, INVALID_KEY, NO_DATA, NOT_FOUND, UPSTREAM_ERROR,
                        data_go_kr_error, fail, http_get, ok)

SIDO_FULL = {
    "서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시", "인천": "인천광역시",
    "광주": "광주광역시", "대전": "대전광역시", "울산": "울산광역시", "세종특별자치시": "세종특별자치시",
    "경기": "경기도", "강원특별자치도": "강원특별자치도", "충북": "충청북도", "충남": "충청남도",
    "전북특별자치도": "전북특별자치도", "전남": "전라남도", "경북": "경상북도", "경남": "경상남도",
    "제주특별자치도": "제주특별자치도",
}
WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]

_district_cache: dict[tuple, list] = {}   # (시도, 시군구, 요일) → 약국 목록. 재계획 때 다시 부르지 않는다


def _hhmm(v):
    if not v:
        return None
    v = str(v).strip().zfill(4)
    return f"{v[:2]}:{v[2:]}" if v.isdigit() and len(v) == 4 else None


def _distance_m(lat1, lon1, lat2, lon2):
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return int(2 * r * math.asin(math.sqrt(a)))


def geocode(location: str):
    key = config.key(config.KAKAO_KEY_NAME)
    if not key:
        return fail(INVALID_KEY, f"{config.KAKAO_KEY_NAME}가 설정되지 않았습니다.")
    res, err = http_get(config.KAKAO_KEYWORD_URL, timeout=config.HTTP_TIMEOUT,
                        headers={"Authorization": f"KakaoAK {key}"}, params={"query": location, "size": 5})
    if err:
        return err
    try:
        docs = res.json().get("documents") or []
    except ValueError:
        return fail(UPSTREAM_ERROR, "카카오 로컬 응답 형식을 읽지 못했습니다.")
    if not docs:
        return fail(NOT_FOUND, f"'{location}' 위치를 찾지 못했습니다.")
    # 이름이 똑같은 곳이 서로 다른 시군구에 있으면 되묻는다
    exact = [d for d in docs if d.get("place_name") == location]
    regions = {" ".join(d.get("address_name", "").split()[:2]) for d in exact}
    if len(regions) > 1:
        return fail(AMBIGUOUS, f"'{location}'이(가) 여러 곳에 있습니다: {', '.join(sorted(regions))}")
    d = (exact or docs)[0]
    parts = (d.get("address_name") or "").split()
    if len(parts) < 2:
        return fail(NOT_FOUND, f"'{location}'의 시군구를 알 수 없습니다.")
    return ok({"place": d.get("place_name"), "address": d.get("address_name"),
               "lat": float(d["y"]), "lon": float(d["x"]),
               "sido": SIDO_FULL.get(parts[0], parts[0]), "sigungu": parts[1]})


def _parse_items(res):
    """NMC 서비스는 XML 이 기본이다. JSON 이 오면 JSON 으로 읽는다."""
    try:
        items = res.json()["response"]["body"]["items"]
        items = items.get("item", []) if isinstance(items, dict) else items
        return [items] if isinstance(items, dict) else list(items or [])
    except (ValueError, KeyError, TypeError):
        pass
    root = ET.fromstring(res.content)
    code = root.findtext(".//resultCode")
    if code and code not in ("00", "0000"):
        raise ValueError(root.findtext(".//resultMsg") or code)
    return [{c.tag: c.text for c in item} for item in root.iter("item")]


def _district_pharmacies(sido, sigungu, weekday_no, key):
    ck = (sido, sigungu, weekday_no)
    if ck in _district_cache:
        return _district_cache[ck], None
    res, err = http_get(f"{config.PHARMACY_BASE_URL}/getParmacyListInfoInqire", timeout=config.HTTP_TIMEOUT,
                        params={"serviceKey": key, "Q0": sido, "Q1": sigungu, "QT": weekday_no,
                                "ORD": "NAME", "pageNo": 1, "numOfRows": 1000, "_type": "json"})
    if err:
        return None, err
    err = data_go_kr_error(res.text)
    if err:
        return None, err
    try:
        items = _parse_items(res)
    except (ET.ParseError, ValueError):
        return None, fail(UPSTREAM_ERROR, "약국 정보 응답 형식을 읽지 못했습니다.")
    _district_cache[ck] = items
    return items, None


def _open_at(p: dict, hhmm: str) -> bool:
    def m(v):
        return int(v[:2]) * 60 + int(v[3:])
    if not p["open"] or not p["close"]:
        return False
    o, c, t = m(p["open"]), m(p["close"]), m(hhmm)
    if c <= o:                       # 자정 넘김
        return t >= o or t <= c
    return o <= t <= c


def search_pharmacies(location: str, visit_date: str | None = None, radius_m: int | None = None,
                      open_at: str | None = None):
    location = re.sub(r"\s*(근처|부근|주변|인근|앞|쪽)$", "", (location or "").strip())
    if not location:
        return fail(BAD_ARGUMENT, "location(지역 · 역 · 장소 이름)은 필수입니다.")
    radius_m = radius_m or config.PHARMACY_RADIUS_M
    if not 100 <= radius_m <= 10000:
        return fail(BAD_ARGUMENT, "radius_m 은 100~10000 사이여야 합니다.")
    notes = []
    if visit_date:
        try:
            d = datetime.strptime(visit_date, "%Y-%m-%d").date()
        except ValueError:
            return fail(BAD_ARGUMENT, "visit_date 는 YYYY-MM-DD 형식이어야 합니다.")
    else:
        d = date.today()
        notes.append(f"방문 날짜가 없어 오늘({d.isoformat()})로 조회했습니다.")
    weekday_no = d.weekday() + 1           # NMC: 1=월 ... 7=일, 8=공휴일
    notes.append("공휴일 여부는 확인하지 않고 요일 운영시간으로 봤습니다.")

    key = config.key(config.DATA_GO_KR_KEY_NAME)
    if not key:
        return fail(INVALID_KEY, f"{config.DATA_GO_KR_KEY_NAME}가 설정되지 않았습니다.")
    geo = geocode(location)
    if not geo["ok"]:
        return geo
    g = geo["data"]

    items, err = _district_pharmacies(g["sido"], g["sigungu"], weekday_no, key)
    if err:
        return err
    out = []
    for it in items:
        try:
            lat, lon = float(it.get("wgs84Lat")), float(it.get("wgs84Lon"))
        except (TypeError, ValueError):
            continue
        dist = _distance_m(g["lat"], g["lon"], lat, lon)
        if dist > radius_m:
            continue
        out.append({
            "pharmacy_id": it.get("hpid"),
            "name": it.get("dutyName"),
            "address": it.get("dutyAddr"),
            "tel": it.get("dutyTel1"),
            "distance_m": dist,
            "open": _hhmm(it.get(f"dutyTime{weekday_no}s")),   # 비어 있으면 None — 그 요일 휴무이거나 미등록
            "close": _hhmm(it.get(f"dutyTime{weekday_no}c")),
            "map_url": f"https://map.kakao.com/link/map/{it.get('dutyName')},{lat},{lon}",
        })
    out.sort(key=lambda p: p["distance_m"])
    if not out:
        return fail(NO_DATA, f"'{g['place']}' 반경 {radius_m}m 안에서 약국을 찾지 못했습니다.")
    in_radius = len(out)
    if open_at:
        if not re.fullmatch(r"\d{2}:\d{2}", open_at):
            return fail(BAD_ARGUMENT, "open_at 은 HH:MM 형식이어야 합니다.")
        out = [p for p in out if _open_at(p, open_at)]
        notes.append(f"반경 안 {in_radius}곳 중 {open_at}에 영업 중인 {len(out)}곳만 돌려줍니다.")
    notes.append(f"{g['sigungu']} 안의 약국만 봅니다. 경계 너머 다른 구의 약국은 빠질 수 있습니다.")
    return ok({
        "location": g, "visit_date": d.isoformat(), "weekday": WEEKDAY_KO[d.weekday()],
        "radius_m": radius_m, "in_radius": in_radius, "open_at": open_at,
        "total": len(out), "pharmacies": out[:config.PHARMACY_LIMIT],
        "notes": notes, "source": "국립중앙의료원 전국 약국 정보 · 카카오 로컬",
    })
