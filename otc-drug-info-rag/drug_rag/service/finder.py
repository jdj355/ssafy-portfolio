"""조건 기반 항목 탐색: 검색어 추출 → 후보 검색(키워드 + 의미) → 후보별 조건 판정. (F2011)"""
import logging
import re

import config
from data_prep.drugs import get_drug, load_drugs, to_judge_text
from rag.llm import ask_batch, ask_json, parse_json
from rag.prompts import FIND_PROMPT, FIND_QUERY_PROMPT
from store.vectorstore import get_store

log = logging.getLogger(__name__)

# ── 프롬프트 4-1 ─────────────────────────────────────────────────
def extract_query(condition: str) -> str:
    """조건에서 '어떤 종류의 약인지'만 뽑는다. 실패하면 조건 전체로 검색한다."""
    try:
        query = str(ask_json(FIND_QUERY_PROMPT.format(condition=condition)).get("query") or "").strip()
    except Exception:
        log.exception("조건 검색어 추출 실패: %s", condition)
        query = ""
    return query or condition


# ── 후보 검색 ────────────────────────────────────────────────────
def keyword_candidates(text: str) -> list[dict]:
    """제품명에 조건의 단어(2글자 이상)가 들어간 약. 예) "시럽", "어린이"

    의미 검색은 색인 텍스트 전체(주의사항 위주)의 뜻으로 찾아서 제형 · 대상 같은 짧은 단어를 잘 못 잡는다.
    """
    words = {w for w in re.findall(r"[가-힣A-Za-z]{2,}", text)}
    return [d for d in load_drugs() if any(w in d["name"] for w in words)]


def semantic_candidates(query: str, k: int) -> list[dict]:
    """검색어와 의미가 가까운 약을 drug_meta 에서 가져온다."""
    docs = get_store(config.META_COLLECTION).similarity_search(query, k=k)
    drugs = (get_drug(d.metadata["item_id"]) for d in docs)
    return [d for d in drugs if d]


def search_candidates(condition: str, query: str, k: int = config.FIND_CANDIDATES) -> list[dict]:
    """키워드 후보를 앞에, 의미 검색 후보를 뒤에 붙이고 중복을 뺀 뒤 k건으로 자른다.

    키워드 후보는 절반까지만 쓴다. "캡슐"처럼 흔한 단어 하나가 후보를 다 채우지 않게.
    """
    keyword = keyword_candidates(f"{condition} {query}")[: k // 2]
    merged = keyword + semantic_candidates(query, k)
    return list({d["item_id"]: d for d in merged}.values())[:k]


# ── 프롬프트 4-2 ─────────────────────────────────────────────────
def judge(condition: str, candidates: list[dict]) -> list[dict]:
    """후보마다 따로 조건에 맞는지 묻고(동시에 호출), 맞는 약만 [{drug, reason}]로 돌려준다."""
    if not candidates:
        return []
    outputs = ask_batch([FIND_PROMPT.format(condition=condition, drug=to_judge_text(d)) for d in candidates])

    results = []
    for drug, text in zip(candidates, outputs):
        try:
            verdict = parse_json(text)
        except ValueError:
            log.warning("판정 응답 파싱 실패: %s", drug["item_id"])
            continue
        # "true" 같은 문자열이나 애매한 값은 맞지 않는 것으로 본다. 위험한 도메인이라 놓치는 쪽이 잘못 고르는 쪽보다 낫다.
        if isinstance(verdict, dict) and verdict.get("match") is True:
            results.append({"drug": drug, "reason": str(verdict.get("reason", "")).strip()})
    return results


def find_drugs(condition: str) -> dict:
    """{"query": 검색어, "candidates": 후보 수, "results": [{drug, reason}] (최대 FIND_MAX_RESULTS건)}"""
    query = extract_query(condition)
    candidates = search_candidates(condition, query)
    results = judge(condition, candidates)[: config.FIND_MAX_RESULTS]
    log.info("조건 탐색: %s → 검색어 %s, 후보 %d건, 선별 %d건", condition, query, len(candidates), len(results))
    return {"query": query, "candidates": len(candidates), "results": results}
