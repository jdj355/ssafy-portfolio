"""RAG 파이프라인: LangGraph retrieve → generate 두 노드. (F2006, F2007, F2008)

질문 답변(task="answer")과 용어 풀이(task="term", F2010)가 같은 그래프를 쓰고, generate 의 프롬프트만 다르다.
"""
import re
from functools import lru_cache
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

import config
from rag.llm import ask
from rag.prompts import ANSWER_PROMPT, TERM_PROMPT
from store.vectorstore import get_store

# 답변 본문의 근거 표기. 프롬프트는 [근거 3], [근거 1, 3] 형식을 요구하지만
# LLM이 [근거 1-4], [근거 1~4], [근거 5, 근거 1], (근거 2) 처럼 쓰는 경우도 받아 준다.
CITE_PATTERN = re.compile(r"[\[(]근거\s*([\d\s,~\-–근거]+)[\])]")
# 괄호 없이 문장 끝에 "근거 1"만 쓰는 경우도 있다. 이걸 놓치면 근거를 인용했는데도 "인용 없음"으로 안내된다.
# "근거 1건"처럼 개수를 말하는 표현은 빼고, 괄호 안 표기는 위 패턴이 맡는다.
BARE_CITE_PATTERN = re.compile(r"(?<![\[(\w])근거\s*(\d+(?:\s*,\s*\d+)*)(?![\d건개])")
NUMBER_PATTERN = re.compile(r"(\d+)\s*[-~–]\s*(\d+)|(\d+)")
MAX_RANGE = 20  # [근거 1-999] 같은 비정상 범위가 근거 목록을 다 끌어오지 않게

PROMPTS = {"answer": ANSWER_PROMPT, "term": TERM_PROMPT}


class RagState(TypedDict, total=False):
    item_id: str
    name: str
    question: str        # 검색에 쓰는 문장
    task: str            # "answer" | "term"
    term: str            # task="term" 일 때 풀이할 용어
    history: list[dict]
    top_k: int
    search_type: str     # "similarity" | "mmr" (F2014)
    sources: list[dict]
    answer: str


def _source(chunk_id: str, text: str, meta: dict) -> dict:
    return {
        "id": chunk_id,
        "source_type": meta["source_type"],
        "label": config.SOURCE_LABELS[meta["source_type"]],
        "title": meta["title"],
        "url": meta.get("url", ""),
        "text": text,
    }


# ── 노드 1: 검색 ─────────────────────────────────────────────────
def retrieve(state: RagState) -> RagState:
    item_id = state["item_id"]
    sources = []

    # 선택한 약의 메타데이터 청크는 검색 없이 항상 넣는다.
    meta = get_store(config.META_COLLECTION).get(ids=[item_id], include=["documents", "metadatas"])
    for cid, text, m in zip(meta["ids"], meta["documents"], meta["metadatas"]):
        sources.append(_source(cid, text, m))

    # 외부 문서는 그 약으로 범위를 좁혀 의미 유사도로 검색한다.
    store, k = get_store(config.WIKI_COLLECTION), state.get("top_k", config.TOP_K)
    if state.get("search_type", config.SEARCH_TYPE) == "mmr":
        # 후보를 fetch_k 건 가져온 뒤, 이미 고른 청크와 비슷한 청크는 미루며 k 건을 고른다. (F2014)
        docs = store.max_marginal_relevance_search(
            state["question"], k=k, fetch_k=config.MMR_FETCH_K, lambda_mult=config.MMR_LAMBDA,
            filter={"item_id": item_id},
        )
    else:
        docs = store.similarity_search(state["question"], k=k, filter={"item_id": item_id})
    for doc in docs:
        sources.append(_source(doc.id, doc.page_content, doc.metadata))

    # 병합 후 청크 ID 기준 중복 제거
    unique = list({s["id"]: s for s in sources}.values())
    return {"sources": unique}


# ── 노드 2: 생성 ─────────────────────────────────────────────────
def _format_history(history: list[dict], turns: int = 4) -> str:
    recent = history[-turns:]
    if not recent:
        return "(없음)"
    return "\n".join(f"{'사용자' if m['role'] == 'user' else '답변'}: {m['content'][:500]}"
                     for m in recent)


def generate(state: RagState) -> RagState:
    context = "\n\n".join(
        f"[근거 {i}] ({s['label']}) {s['title']}\n{s['text']}"
        for i, s in enumerate(state["sources"], start=1)
    ) or "(검색된 근거 없음)"
    prompt = PROMPTS[state.get("task", "answer")]
    answer = ask(prompt.format(  # 프롬프트에 없는 자리 값은 format 이 무시한다
        context=context, history=_format_history(state.get("history", [])),
        name=state["name"], question=state["question"], term=state.get("term", ""),
    ))
    return {"answer": answer}


@lru_cache(maxsize=1)
def build_graph():
    graph = StateGraph(RagState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    return graph.compile()


def run(item_id: str, name: str, question: str, history: list[dict] | None = None,
        top_k: int = config.TOP_K, task: str = "answer", term: str = "",
        search_type: str = config.SEARCH_TYPE) -> dict:
    return build_graph().invoke({"item_id": item_id, "name": name, "question": question,
                                 "history": history or [], "top_k": top_k, "task": task, "term": term,
                                 "search_type": search_type})


def cited_numbers(answer: str) -> set[int]:
    """본문에 표기된 근거 번호. 범위(1-4)는 펼친다."""
    numbers = set()
    for group in CITE_PATTERN.findall(answer) + BARE_CITE_PATTERN.findall(answer):
        for start, end, single in NUMBER_PATTERN.findall(group):
            if single:
                numbers.add(int(single))
            elif int(end) - int(start) <= MAX_RANGE:
                numbers.update(range(int(start), int(end) + 1))
    return numbers


def cited_sources(answer: str, sources: list[dict]) -> list[tuple[int, dict]]:
    """답변이 실제로 인용한 근거만 (번호, 근거)로 돌려준다. (F2008)"""
    numbers = cited_numbers(answer)
    return [(i, s) for i, s in enumerate(sources, start=1) if i in numbers]
