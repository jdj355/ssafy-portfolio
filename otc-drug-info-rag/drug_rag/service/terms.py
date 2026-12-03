"""도메인 특화 기능 — 용어 풀이: 허가 정보의 어려운 용어를 찾아 근거와 함께 쉽게 설명한다. (F2010)

설명은 별도 파이프라인이 아니라 질문 답변과 같은 retrieve → generate 를 쓴다. (용어 문서 수집만 전용 함수)
그래서 근거 번호 · 인용된 근거만 표시 · 근거 없음 안내(F2008)가 그대로 적용된다.
"""
import logging
import re
from functools import lru_cache
from typing import Callable

import config
from collect.collector import collect_term_doc
from data_prep.drugs import get_drug, to_term_source_text
from rag.graph import run
from rag.llm import ask_json
from rag.prompts import TERM_EXTRACT_PROMPT

log = logging.getLogger(__name__)

MAX_TERM_CHARS = 30
# 프롬프트에 "수식어 · 흔한 말 빼기"를 적어도 작은 모델이 자주 어겨서 코드에서 한 번 더 거른다.
MODIFIER = re.compile(r"^(심한|중증|중대한|중증의)\s*")
COMMON_WORDS = {"환자", "경험자", "고혈압", "간장애", "신장애", "신장장애", "심장애", "혈액이상", "두통", "발열", "구토"}


def _squash(text: str) -> str:
    """비교용: 대괄호 풀이("소염[항염]진통제"의 [항염])와 공백을 뺀다."""
    return re.sub(r"\[[^\]]*\]|\s+", "", text)


# ── 프롬프트 5 ───────────────────────────────────────────────────
@lru_cache(maxsize=256)  # 같은 약은 앱이 켜져 있는 동안 다시 묻지 않는다
def extract_terms(item_id: str) -> tuple[str, ...]:
    """허가 정보에 실제로 적힌 어려운 용어만 돌려준다. 빈 튜플이면 추출 실패이거나 고를 용어가 없는 것."""
    drug = get_drug(item_id)
    text = to_term_source_text(drug)
    try:
        terms = ask_json(TERM_EXTRACT_PROMPT.format(max_terms=config.MAX_TERMS, text=text))
    except Exception:
        log.exception("용어 추출 실패: %s", item_id)
        return ()

    # LLM이 허가 정보에 없는 말을 지어내거나 풀어 쓴 경우를 거른다. (띄어쓰기 차이는 허용)
    body, picked = _squash(text), []
    for t in terms if isinstance(terms, list) else []:
        t = MODIFIER.sub("", re.sub(r"\[[^\]]*\]", "", str(t)).strip())
        if t in COMMON_WORDS:
            continue
        if t and len(t) <= MAX_TERM_CHARS and _squash(t) in body and t not in picked:
            picked.append(t)
    return tuple(picked[: config.MAX_TERMS])


# ── 프롬프트 6 ───────────────────────────────────────────────────
def explain_term(drug: dict, term: str, history: list[dict] | None = None,
                 on_step: Callable[[str], None] = lambda msg: None,
                 search_type: str = config.SEARCH_TYPE) -> dict:
    """{"answer", "sources", "collected"} — 용어의 위키 문서를 그 약 범위로 모으고, 그 약의 근거로 풀이한다.

    collected: 이번에 새로 색인한 위키 문서 요약. 이미 모았거나 같은 제목 문서가 없으면 None.
    """
    term = term.strip()[:MAX_TERM_CHARS]
    on_step(f"‘{term}’ 위키백과 문서 확인 중...")
    collected = collect_term_doc(drug, term)
    on_step(f"‘{term}’ 풀이를 만드는 중...")
    # 검색(retrieve)에 쓰는 문장. 용어 문서와 허가 정보의 관련 문장이 함께 걸리게 한다.
    question = f"{term}의 뜻, 원인과 특징, 이 약을 먹을 때 주의할 점"
    result = run(drug["item_id"], drug["name"], question, history=history, task="term", term=term,
                 search_type=search_type)
    return {**result, "collected": collected}
