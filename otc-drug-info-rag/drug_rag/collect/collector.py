"""외부 문서 수집 흐름: 검색어 추출 → 후보 검색 → 선별 → 본문 수집 → 색인. (F2003~F2005)"""
import json
import logging
from typing import Callable

import config
from collect import wiki
from data_prep.drugs import ingredient_hints
from rag.llm import ask_json
from rag.prompts import KEYWORD_PROMPT, SELECT_PROMPT
from store.vectorstore import index_wiki_page

log = logging.getLogger(__name__)


# ── 프롬프트 1 ───────────────────────────────────────────────────
def extract_keywords(drug: dict, question: str) -> dict:
    """{"ingredients": [...], "category": "...", "keywords": [...]}

    성분명은 항목 자체 문서의 검색어이고, category 는 성분 문서가 없을 때 대신 쓸 약효군 문서다.
    """
    hints = ingredient_hints(drug)
    try:
        result = ask_json(KEYWORD_PROMPT.format(
            max_keywords=config.MAX_KEYWORDS, name=drug["name"], hints=", ".join(hints) or "없음",
            efficacy=drug["efficacy"], caution=drug["caution"][:400], question=question,
        ))
        ingredients = [s.strip() for s in result.get("ingredients", []) if s.strip()]
        category = str(result.get("category") or "").strip()
        keywords = [s.strip() for s in result.get("keywords", []) if s.strip()]
    except Exception:
        log.exception("검색어 추출 실패: %s", drug["item_id"])
        ingredients, category, keywords = [], "", []

    # 제품명 괄호의 성분은 LLM이 빠뜨려도 항상 넣는다. (항목 자체 문서 보장)
    for h in hints:
        if h not in ingredients:
            ingredients.insert(0, h)
    keywords = [k for k in keywords if k not in ingredients and k != category][: config.MAX_KEYWORDS]
    return {"ingredients": ingredients[:3], "category": category, "keywords": keywords}


# ── 프롬프트 2 ───────────────────────────────────────────────────
def select_candidates(drug: dict, question: str, candidates: list[dict]) -> list[dict]:
    if not candidates:
        return []
    listing = "\n".join(f"{i}. {c['title']} — {c['snippet'][:150]}"
                        for i, c in enumerate(candidates, start=1))
    try:
        numbers = ask_json(SELECT_PROMPT.format(
            max_select=config.MAX_SELECT, name=drug["name"], efficacy=drug["efficacy"][:200],
            question=question, candidates=listing,
        ))
    except Exception:
        log.exception("후보 선별 실패: %s", drug["item_id"])
        return []
    picked = [candidates[n - 1] for n in numbers if isinstance(n, int) and 1 <= n <= len(candidates)]
    return picked[: config.MAX_SELECT]


# ── 수집 기록 (이미 수집한 검색어는 다시 수집하지 않는다) ──────────
def _load_log() -> dict:
    if config.COLLECT_LOG_PATH.exists():
        return json.loads(config.COLLECT_LOG_PATH.read_text(encoding="utf-8"))
    return {}


def _save_log(data: dict) -> None:
    config.COLLECT_LOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _same_name(a: str, b: str) -> bool:
    a, b = a.replace(" ", ""), b.replace(" ", "")
    return a in b or b in a


# 허가 성분명에 붙는 염 · 수화물 표기. 위키 문서 제목은 보통 이걸 뺀 이름이다. (자일로메타졸린염산염 → 자일로메타졸린)
SALT_SUFFIXES = ("이수화물", "수화물", "염산염", "황산염", "말레산염", "푸마르산염", "인산염", "나트륨", "칼륨", "칼슘")


def _base_name(ingredient: str) -> str:
    name = ingredient.replace(" ", "")
    for suffix in SALT_SUFFIXES:
        if name.endswith(suffix) and len(name) > len(suffix) + 1:
            return name[: -len(suffix)]
    return name


def _self_doc(ingredient: str) -> dict | None:
    """항목 자체 문서 = 주성분 문서.

    같은 제목 문서가 없으면 염 표기를 뺀 이름으로 다시 찾고, 그래도 없으면
    검색 결과 중 제목에 성분명이 들어간 문서로 대신한다.
    제목이 맞지 않는 1순위 문서는 쓰지 않는다. (브로모헥신 → '브라흐마' 같은 오수집 방지)
    """
    for name in dict.fromkeys([ingredient, _base_name(ingredient)]):
        page = wiki.fetch_page(name)
        if page and page["text"]:
            return page
    base = _base_name(ingredient)
    for result in wiki.search(base):
        if _same_name(base, result["title"]):
            return wiki.fetch_page(result["title"])
    log.info("성분 문서 없음: %s", ingredient)
    return None


def collect_term_doc(drug: dict, term: str) -> dict | None:
    """용어 풀이(F2010)용: 용어와 같은 제목의 위키 문서를 그 약 범위로 색인한다. 이미 있으면 다시 넣지 않는다.

    프롬프트 1에 맡기면 용어 대신 관련 개념(예: 소화성궤양 → 위장관 출혈)을 검색어로 골라 용어 문서가 빠진다.
    항목 자체 문서처럼 제목으로 직접 찾고, 선별 · 길이 규칙 없이 넣는다. 돌려주는 값: 색인한 문서 요약 또는 None.
    """
    collect_log = _load_log()
    done = collect_log.setdefault(drug["item_id"], {"keywords": [], "pages": {}})
    # 검색어 기록(done["keywords"])으로 건너뛰지 않는다. 일반 질문 때 검색만 되고 프롬프트 2에서 버려진
    # 용어도 기록에 남기 때문이다. 문서를 실제로 넣었는지는 문서 ID(done["pages"])로 판단한다.
    page = _self_doc(term)  # 위키 응답은 파일 캐시라 다시 불러도 외부 호출이 없다
    summary = None
    if page and str(page["page_id"]) not in done["pages"]:
        n = index_wiki_page(drug, page, term)
        done["pages"][str(page["page_id"])] = page["title"]
        summary = {"title": page["title"], "url": page["url"], "chunks": n, "self": False}
    if term not in done["keywords"]:
        done["keywords"].append(term)
    _save_log(collect_log)
    return summary


def collect_for_drug(drug: dict, question: str,
                     on_step: Callable[[str], None] = lambda msg: None) -> dict:
    """질문에 필요한 외부 문서를 모아 wiki_docs 에 색인하고, 화면에 보여 줄 요약을 돌려준다."""
    item_id = drug["item_id"]
    collect_log = _load_log()
    done = collect_log.setdefault(item_id, {"keywords": [], "pages": {}})
    asked = done.setdefault("questions", {})

    # 같은 약에 같은 질문이면 검색어도 같아야 재수집이 일어나지 않는다. LLM 결과는 매번 달라서 저장해 둔다.
    if question in asked:
        terms = asked[question]
    else:
        on_step("검색어를 정하는 중...")
        terms = extract_keywords(drug, question)
        asked[question] = terms
    new_ingredients = [k for k in terms["ingredients"] if k not in done["keywords"]]
    new_keywords = [k for k in terms["keywords"] if k not in done["keywords"]]
    summary = {**terms, "cached": [k for k in terms["ingredients"] + terms["keywords"]
                                   if k in done["keywords"]],
               "indexed": [], "rejected": []}
    if not new_ingredients and not new_keywords:
        _save_log(collect_log)
        return summary

    # ① 항목 자체 문서: 선별 · 길이 규칙보다 우선해 항상 색인한다.
    to_index = []
    for ing in new_ingredients:
        on_step(f"성분 문서 확인: {ing}")
        page = _self_doc(ing)
        if page:
            to_index.append((page, ing, True))

    # 성분 문서가 하나도 없으면 상위 개념(약효군) 문서로 대신한다. (예: 자일로메타졸린 → 충혈 완화제)
    category = terms.get("category", "")
    if new_ingredients and not to_index and category and category not in done["keywords"]:
        on_step(f"성분 문서가 없어 약효군 문서 확인: {category}")
        page = _self_doc(category)
        if not page:
            # 약효군 이름은 표현이 제각각이라 제목이 딱 맞는 문서가 드물다. 검색 후보 중 하나를 프롬프트 2로 고른다.
            picked = select_candidates(drug, question, wiki.search(category))[:1]
            page = wiki.fetch_page(picked[0]["title"]) if picked else None
        if page:
            to_index.append((page, category, True))
            new_ingredients.append(category)

    # ② 일반 검색어: 후보 제목 · 요약만 모아 프롬프트 2로 고른 뒤 본문을 받는다.
    seen = {str(p["page_id"]) for p, _, _ in to_index} | set(done["pages"])
    candidates = []
    for kw in new_keywords:
        on_step(f"위키백과 검색: {kw}")
        for c in wiki.search(kw):
            if str(c["page_id"]) not in seen:
                seen.add(str(c["page_id"]))
                candidates.append({**c, "keyword": kw})

    if candidates:
        on_step(f"후보 {len(candidates)}건 중 관련 문서를 고르는 중...")
    picked = select_candidates(drug, question, candidates)
    picked_ids = {c["page_id"] for c in picked}
    summary["rejected"] = [c["title"] for c in candidates if c["page_id"] not in picked_ids]

    for c in picked:
        page = wiki.fetch_page(c["title"])
        if not page or len(page["text"]) < config.MIN_DOC_CHARS:
            summary["rejected"].append(c["title"])
            continue
        page = {**page, "text": page["text"][: config.MAX_DOC_CHARS]}
        to_index.append((page, c["keyword"], False))

    # ③ 색인 (F2005)
    for page, keyword, is_self in to_index:
        if str(page["page_id"]) in done["pages"]:
            continue
        on_step(f"색인: {page['title']}")
        n = index_wiki_page(drug, page, keyword)
        done["pages"][str(page["page_id"])] = page["title"]
        summary["indexed"].append({"title": page["title"], "url": page["url"],
                                   "chunks": n, "self": is_self})

    done["keywords"] += new_ingredients + new_keywords
    _save_log(collect_log)
    return summary
