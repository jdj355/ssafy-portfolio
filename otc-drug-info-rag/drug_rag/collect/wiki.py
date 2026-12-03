"""한국어 위키백과 API 호출. 검색 결과와 본문은 파일로 캐시한다. (F2004, NF2002, NF2006)

위키백과는 User-Agent 에 연락처가 있어야 한도를 넉넉히 준다(분당 10회 → 200회).
연락처는 .env 의 WIKI_CONTACT 에 영문 이메일로 넣는다.
"""
import html
import json
import logging
import re
import time

import requests

import config

API_URL = "https://ko.wikipedia.org/w/api.php"
USER_AGENT = (
    f"DrugRAG/0.1 ({config.WIKI_CONTACT}) python-requests" if config.WIKI_CONTACT
    else "DrugRAG/0.1 python-requests"
)
log = logging.getLogger(__name__)


def _request(params: dict, max_retries: int = 4) -> dict:
    """호출 간격을 두고, 429·네트워크 오류는 점점 길게 기다렸다가 다시 시도한다."""
    wait = 2.0
    for attempt in range(1, max_retries + 1):
        time.sleep(config.WIKI_SLEEP_SEC)
        try:
            res = requests.get(API_URL, params={**params, "format": "json", "formatversion": 2},
                               headers={"User-Agent": USER_AGENT}, timeout=20)
        except requests.RequestException as e:
            log.warning("위키 요청 실패(%d/%d): %s", attempt, max_retries, e)
            time.sleep(wait)
            wait *= 2
            continue
        if res.status_code == 200:
            return res.json()
        if res.status_code == 429:
            retry_after = float(res.headers.get("Retry-After") or wait)
            log.warning("위키 429, %.0f초 대기(%d/%d)", retry_after, attempt, max_retries)
            time.sleep(retry_after)
            wait *= 2
            continue
        res.raise_for_status()
    raise RuntimeError("위키백과 요청이 계속 실패했습니다.")


def _cache_path(kind: str, key: str):
    safe = re.sub(r'[\\/:*?"<>|\s]+', "_", key)
    return config.WIKI_CACHE_DIR / kind / f"{safe}.json"


def _cached(kind: str, key: str, fetch):
    path = _cache_path(kind, key)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    value = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return value


def search(query: str, limit: int = config.WIKI_SEARCH_LIMIT) -> list[dict]:
    """검색어로 후보 문서의 제목과 짧은 요약을 받는다. 본문은 받지 않는다."""
    def fetch():
        data = _request({"action": "query", "list": "search", "srsearch": query, "srlimit": limit})
        return [
            {
                "page_id": item["pageid"],
                "title": item["title"],
                "snippet": html.unescape(re.sub(r"<[^>]+>", "", item.get("snippet", ""))),
            }
            for item in data["query"]["search"]
        ]
    return _cached("search", query, fetch)


def fetch_page(title: str) -> dict | None:
    """문서 제목으로 본문과 원문 URL을 받는다. 없는 문서면 None."""
    def fetch():
        data = _request({"action": "query", "prop": "extracts|info", "titles": title,
                         "explaintext": 1, "inprop": "url", "redirects": 1})
        page = data["query"]["pages"][0]
        if page.get("missing") or page.get("invalid"):
            return None
        return {"page_id": page["pageid"], "title": page["title"],
                "url": page["fullurl"], "text": page.get("extract", "")}
    return _cached("page", title, fetch)
