"""F3022 RAG 검색 Tool (로컬 서버 API 툴) — 2회차 Vector DB(drug_meta) 검색.

외부 API(DUR)로 확인할 수 없는 복용법 · 보관법 · 부작용 · 효능 설명을 허가 문서에서 찾는다.
색인이 없으면 NO_INDEX 로 구분한다 → "아직 색인을 만들지 않았다"고 답한다.
"""
import config
from tools.base import BAD_ARGUMENT, INVALID_KEY, NO_DATA, UPSTREAM_ERROR, fail, ok

NO_INDEX = "NO_INDEX"


def rag_search(query: str, k: int = 4):
    query = (query or "").strip()
    if not query:
        return fail(BAD_ARGUMENT, "query 는 필수입니다.")
    if not 1 <= k <= 10:
        return fail(BAD_ARGUMENT, "k 는 1~10 사이여야 합니다.")
    from rag import index
    if not config.key(config.GMS_KEY_NAME):          # 키부터 본다. 키 없이 색인을 열면 '색인 없음'으로 잘못 보인다
        return fail(INVALID_KEY, "GMS_KEY 가 설정되지 않아 검색할 수 없습니다.")
    if index.count() == 0:
        return fail(NO_INDEX, "아직 의약품 문서 색인을 만들지 않았습니다. (python build_index.py)")
    try:
        docs = index.search(query, k=k)
    except Exception:
        return fail(UPSTREAM_ERROR, "색인 검색 중 오류가 났습니다.")
    if not docs:
        return fail(NO_DATA, "관련 문서를 찾지 못했습니다.")
    return ok({"query": query, "documents": docs, "source": "2회차 Vector DB (식약처 e약은요 200건)"})
