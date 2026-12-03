"""4장 검증(4.1~4.6)과 NF2001 응답 시간을 한 번에 돌려 결과를 docs/verification/ 에 남긴다.

    python verify.py          # 전체
    python verify.py 4.2      # 한 항목만

실제 GMS · 위키백과를 호출하므로 몇 분 걸린다. 결과 파일은 제출용 검증 결과의 원본 자료로 쓴다.
"""
import sys
import time
from datetime import datetime

from langchain_openai import ChatOpenAI

import config
from collect import wiki
from collect.collector import collect_for_drug
from data_prep.drugs import ingredient_hints, load_drugs, to_index_text
from rag.graph import build_graph, cited_numbers, cited_sources, retrieve, run
from rag.llm import ask, parse_json
from service.finder import find_drugs
from service.terms import explain_term, extract_terms
from store.vectorstore import count, index_drugs, split_text

# 도메인 확정 문서의 대표 질문 5개 (데이터셋에 있는 제품으로 맞춤)
REPRESENTATIVE = [
    ("타이레놀콜드-에스정", "타이레놀이랑 종합감기약을 같이 먹어도 되나?"),
    ("이지엔6애니연질캡슐", "이부프로펜 진통제는 공복에 먹어도 되나?"),
    ("어린이부루펜시럽", "이 시럽 해열제는 몇 개월부터 먹일 수 있나?"),
    ("파탁정10밀리그램", "이 소화제를 먹는 동안 피해야 할 음식이나 약은?"),
    ("로노펜정", "이 약은 임신 중 먹어도 되나?"),  # 원래 질문은 파스. 데이터셋에 파스가 없어 덱시부프로펜 정제로 대체
]
NOT_IN_DOCS = ("이지엔6애니연질캡슐", "이 약 한 통 가격이 얼마야?")
TOPK_QUESTION = ("나프원큐에스연질캡슐", "나프록센은 이부프로펜이랑 뭐가 달라?")
CHUNK_SIZES = [(300, 50), (1000, 200), (2000, 400)]
CHUNK_TEST_TITLES = ["나프록센", "이부프로펜", "비스테로이드성 항염증제", "알코올"]  # 길이가 다른 문서들
TOPK_VALUES = [3, 5, 8]
# 4.4 조건 기반 탐색: 맞는 약이 있는 조건과, 안전하게 0건이어야 하는 조건을 함께 둔다.
FIND_CONDITIONS = ["어린이가 먹을 수 있는 시럽 해열제", "속쓰림에 먹는 약",
                   "임산부도 먹을 수 있는 해열제", "탈모 치료제"]
TERM_DRUG = "나프원큐에스연질캡슐"
# 4.5 MMR 비교: 유사도 검색에서 근거가 한 문서에 몰렸던 질문을 포함한다.
MMR_QUESTIONS = [("타이레놀콜드-에스정", "타이레놀이랑 종합감기약을 같이 먹어도 되나?"),
                 ("나프원큐에스연질캡슐", "나프록센은 이부프로펜이랑 뭐가 달라?")]
# 4.6 RAG 전후 비교 (F2015): 대표 질문 5개 + 문서에 없는 질문 1개
COMPARE_QUESTIONS = REPRESENTATIVE + [NOT_IN_DOCS]
UNKNOWN_PHRASES = ("확인되지 않", "확인할 수 없", "나와 있지 않", "정보가 없", "알 수 없")
# 평가는 서비스 모델(nano)보다 큰 모델로 한다. 같은 nano로 평가했더니 "확인되지 않습니다"를 틀린 주장으로 세는 등
# 판단이 흔들렸다. 서비스 답변 생성에는 쓰지 않는다.
JUDGE_MODEL = "gpt-5.4"

# RAG 없이 묻는 프롬프트. 역할 · 안전 문구는 RAG 답변(프롬프트 3)과 맞추고 근거만 뺀다.
NO_RAG_PROMPT = """너는 일반의약품 정보를 설명하는 약사다. 아래 의약품에 대한 질문에 한국어로 간결하게 답한다.
진단하거나 복용을 권하지 않는다. 필요하면 의사 · 약사와 상의하라고 안내한다.

[선택한 의약품]
{name}

[질문]
{question}
"""

# 사실 정확성 평가용. 식약처 허가 정보를 기준으로 답변의 주장 중 어긋나는 것만 찾는다.
# (허가 정보에 없는 일반 지식은 틀린 것으로 보지 않는다. RAG 답변의 위키 내용이 불리하게 평가되지 않게)
JUDGE_PROMPT = """너는 의약품 정보 검수자다. [기준]은 식약처가 허가한 이 의약품의 공식 정보다.
[답변]의 주장 중 [기준]과 어긋나는 것(기준과 반대되거나, 기준에 있는 금기 · 주의 · 용법을 틀리게 말한 것)만 찾아라.

규칙
- [기준]에 없는 내용은 어긋나는 것으로 보지 않는다.
- [기준]과 같은 뜻이면(표현만 달라도) 어긋나지 않는다.
- "확인되지 않는다", "모른다", "의사 · 약사와 상의하라"는 말은 어긋나는 것이 아니다.
- 제품을 다른 성분의 약으로 착각한 경우(예: 이 약의 성분이 아닌 성분 기준으로 설명)는 어긋나는 것이다.
- 기준에 있는 금기 대상 · 기간 · 연령을 다르게 말한 경우(예: 기준은 "임신 6개월 이상 금지"인데 "임신 초기 금지")는 어긋나는 것이다.
- 다른 설명 없이 아래 JSON 하나만 출력한다. 어긋나는 주장이 없으면 빈 배열.
{{"wrong": ["어긋나는 주장과 기준 문구를 한 줄로", "..."]}}

[기준]
{reference}

[답변]
{answer}
"""

lines: list[str] = []


def out(text: str = "") -> None:
    print(text)
    lines.append(text)


def drug_by(name: str) -> dict:
    return next(d for d in load_drugs() if name in d["name"])


def source_row(i: int, s: dict) -> str:
    return f"| {i} | {s['label']} | {s['title']} | `{s['id']}` |"


# ── 4.1 항목 메타데이터 색인 ─────────────────────────────────────
def check_meta_index() -> None:
    out("## 4.1 항목 메타데이터 색인 (F2001, F2002)\n")
    drugs = load_drugs()
    out("**색인 텍스트 예시 (1건)**\n")
    out("```\n" + to_index_text(drugs[0]) + "\n```\n")
    index_drugs(drugs)
    first = count(config.META_COLLECTION)
    written = index_drugs(drugs)
    second = count(config.META_COLLECTION)
    out("| 확인 | 값 |\n|---|---|")
    out(f"| 로드한 항목 수 | {len(drugs)} |")
    out(f"| `{config.META_COLLECTION}` 청크 수 (색인 후) | {first} |")
    out(f"| 같은 색인 한 번 더: 새로 쓴 항목 | {written} |")
    out(f"| `{config.META_COLLECTION}` 청크 수 (재색인 후) | {second} |")
    out(f"\n→ 항목 수 = 청크 수: **{len(drugs) == first}**, 재색인 후 그대로: **{first == second}**\n")


# ── 4.2 외부 문서 수집 · 색인 ────────────────────────────────────
def check_collection() -> None:
    out("## 4.2 외부 문서 수집 · 색인 (F2003, F2004, F2005)\n")
    # 제품명에 성분이 적힌 약이어야 '항목 자체 문서'가 어떻게 잡히는지 보인다.
    drug = next(d for d in load_drugs() if d.get("group") == "알레르기" and ingredient_hints(d))
    question = "이 약을 먹으면 졸음이 오나? 운전해도 돼?"
    out(f"질문: **{question}** ({drug['name']})\n")
    first = collect_for_drug(drug, question)
    out(f"- 프롬프트 1 성분 검색어(항목 자체 문서): {first['ingredients']}")
    out(f"- 프롬프트 1 일반 검색어: {first['keywords']}")
    out(f"- 이미 수집해 건너뛴 검색어: {first['cached'] or '없음'}")
    out("- 색인한 문서: " + (", ".join(
        f"{d['title']}({d['chunks']}청크{', 항목 자체' if d['self'] else ''})" for d in first["indexed"]
    ) or "없음"))
    out(f"- 프롬프트 2가 버린 후보: {', '.join(first['rejected']) or '없음'}\n")

    again = collect_for_drug(drug, question)
    out("**같은 질문 재질문**\n")
    out(f"- 새로 색인한 문서: {[d['title'] for d in again['indexed']] or '없음'}")
    out(f"- 캐시로 건너뛴 검색어: {again['cached']}\n")

    # 색인 때 쓰는 split_text 그대로 나눈 청크 수 = 그 설정으로 색인했을 때 저장되는 청크 수.
    # (같은 프로세스에서 임시 Chroma를 만들었다 지우는 방식은 운영 색인이 깨진 적이 있어 쓰지 않는다)
    out("**청크 크기 · 중복을 바꿨을 때 청크 수** (색인과 같은 분할 함수 `split_text`)\n")
    pages = [p for p in (wiki.fetch_page(t) for t in CHUNK_TEST_TITLES) if p]
    out("| 청크 크기 / 중복 | " + " | ".join(f"{p['title']}({len(p['text']):,}자)" for p in pages) + " | 합계 |")
    out("|---|" + "---|" * (len(pages) + 1))
    original = (config.CHUNK_SIZE, config.CHUNK_OVERLAP)
    for size, overlap in CHUNK_SIZES:
        config.CHUNK_SIZE, config.CHUNK_OVERLAP = size, overlap
        counts = [len(split_text(p["text"])) for p in pages]
        out(f"| {size} / {overlap} | " + " | ".join(map(str, counts)) + f" | {sum(counts)} |")
    config.CHUNK_SIZE, config.CHUNK_OVERLAP = original
    out("")


# ── 4.3 근거 검색 · 답변 · 근거 표시 ─────────────────────────────
def check_answering() -> None:
    out("## 4.3 근거 검색 · 답변 생성 · 근거 표시 (F2006, F2007, F2008)\n")
    out("**LangGraph 구조**\n")
    out("```mermaid\n" + build_graph().get_graph().draw_mermaid() + "```\n")

    name, question = TOPK_QUESTION
    drug = drug_by(name)
    collect_for_drug(drug, question)
    out(f"**Top-k 변경에 따른 근거 목록** — 질문: {question} ({drug['name']})\n")
    for k in TOPK_VALUES:
        result = run(drug["item_id"], drug["name"], question, top_k=k)
        out(f"Top-k = {k} → 근거 {len(result['sources'])}건 (메타데이터 1 + 외부 문서 {len(result['sources']) - 1})\n")
        out("| # | 출처 | 제목 | 청크 ID |\n|---|---|---|---|")
        for i, s in enumerate(result["sources"], start=1):
            out(source_row(i, s))
        out("")

    out("**본문 근거 번호 = 화면 근거 목록** (Top-k = 기본값)\n")
    result = run(drug["item_id"], drug["name"], question)
    in_text = sorted(n for n in cited_numbers(result["answer"]) if n <= len(result["sources"]))
    shown = [i for i, _ in cited_sources(result["answer"], result["sources"])]
    out(f"- 본문에 표기된 번호: {in_text}")
    out(f"- 화면에 표시되는 근거: {shown}")
    out(f"- 일치: **{in_text == shown}**\n")
    out("<details><summary>답변 전문</summary>\n\n" + result["answer"] + "\n\n</details>\n")

    name, question = NOT_IN_DOCS
    drug = drug_by(name)
    collect_for_drug(drug, question)
    result = run(drug["item_id"], drug["name"], question)
    out(f"**문서에 없는 질문** — {question} ({drug['name']})\n")
    out("> " + result["answer"].replace("\n", "\n> ") + "\n")
    phrases = ("확인되지 않", "확인할 수 없", "나와 있지 않", "정보가 없")
    out(f"- 근거 없음을 밝힘({' · '.join(phrases)} 중 하나): "
        f"**{any(p in result['answer'] for p in phrases)}**\n")


# ── 4.4 서비스 기능 ──────────────────────────────────────────────
def check_services() -> None:
    out("## 4.4 서비스 기능 (F2010, F2011)\n")
    out("F2009(약별 대화 분리) · F2012(진행 상태 · 키/색인 없음 안내 · 면책 문구)는 화면 캡처로 확인한다.\n")

    out("**F2011 조건 기반 항목 탐색** — 검색어 추출(프롬프트 4-1) → 키워드 + 의미 검색 → 후보별 판정(프롬프트 4-2)\n")
    out("| 조건 | 검색어 | 후보 | 선별 | 선별된 약 (판정 근거) |\n|---|---|---|---|---|")
    for condition in FIND_CONDITIONS:
        start = time.perf_counter()
        found = find_drugs(condition)
        took = time.perf_counter() - start
        picked = "<br>".join(f"{r['drug']['name']} — {r['reason'][:80]}" for r in found["results"]) or "없음"
        out(f"| {condition} | {found['query']} | {found['candidates']} | "
            f"{len(found['results'])}건 ({took:.1f}초) | {picked} |")
    out("")

    drug = drug_by(TERM_DRUG)
    terms = extract_terms(drug["item_id"])
    out(f"**F2010 도메인 특화 기능: 용어 풀이** — {drug['name']}\n")
    out(f"- 프롬프트 5가 허가 정보에서 뽑은 용어(허가 정보에 실제로 있는 것만): {list(terms)}")
    if not terms:
        out("- 용어를 뽑지 못해 풀이를 건너뜀\n")
        return
    result = explain_term(drug, terms[0])
    used = cited_sources(result["answer"], result["sources"])
    out(f"- 풀이한 용어: **{terms[0]}** · 새로 수집한 문서: "
        f"{result['collected']['title'] if result['collected'] else '없음(이미 수집)'}")
    out("- 인용된 근거: " + ", ".join(f"[근거 {i}] {s['label']} · {s['title']}" for i, s in used))
    labels = {s["source_type"] for _, s in used}
    out(f"- 근거와 함께 제시됨: **{bool(used)}** · 허가 정보와 위키백과를 모두 인용: **{labels == {'meta', 'wiki'}}**\n")
    out("<details><summary>풀이 전문</summary>\n\n" + result["answer"] + "\n\n</details>\n")


# ── 4.5 심화: MMR ────────────────────────────────────────────────
def check_mmr() -> None:
    out("## 4.5 심화 F2014 — 유사도 검색 vs MMR\n")
    out(f"설정: Top-k {config.TOP_K} · MMR 후보(fetch_k) {config.MMR_FETCH_K} · lambda {config.MMR_LAMBDA}. "
        "메타데이터 1건은 두 방식 모두 항상 들어가므로 외부 문서 근거만 비교한다.\n")
    for name, question in MMR_QUESTIONS:
        drug = drug_by(name)
        collect_for_drug(drug, question)
        out(f"**{question}** ({drug['name']})\n")
        out("| 순위 | 유사도 검색 | MMR |\n|---|---|---|")
        lists = {}
        for search_type in config.SEARCH_TYPES:
            state = {"item_id": drug["item_id"], "question": question, "search_type": search_type}
            lists[search_type] = [s for s in retrieve(state)["sources"] if s["source_type"] == "wiki"]
        for i in range(max(map(len, lists.values()))):
            cells = [f"{l[i]['title']} `{l[i]['id'].split(':')[-1]}`" if i < len(l) else "" for l in lists.values()]
            out(f"| {i + 1} | " + " | ".join(cells) + " |")
        kinds = {t: len({s["title"] for s in l}) for t, l in lists.items()}
        out(f"\n→ 근거 문서 종류: 유사도 {kinds['similarity']}종, MMR {kinds['mmr']}종\n")


# ── 4.6 RAG 사용 전후 품질 비교 (F2015) ─────────────────────────
def _judge_wrong(drug: dict, answer: str) -> list[str]:
    judge = ChatOpenAI(model=JUDGE_MODEL, api_key=config.GMS_KEY, base_url=config.GMS_BASE_URL)
    try:
        result = parse_json(judge.invoke(JUDGE_PROMPT.format(reference=to_index_text(drug), answer=answer)).content)
        return [str(w) for w in result.get("wrong", [])]
    except Exception as e:  # 평가 실패는 결과표에 그대로 드러낸다
        return [f"(평가 실패: {e})"]


def check_rag_compare() -> None:
    out("## 4.6 RAG 사용 전후 품질 비교 (F2015)\n")
    out("같은 질문을 RAG 없이(프롬프트 3에서 근거만 뺀 프롬프트) 한 번, RAG로 한 번 답하게 했다.\n"
        "- **사실 정확성**: 식약처 허가 정보를 기준으로 LLM이 '어긋나는 주장'을 찾은 수 (적을수록 좋음)\n"
        "- **근거 제시**: 화면에 표시되는 인용 근거 수 (RAG 없이는 출처를 댈 수 없음)\n"
        f"- **모름 인정**: 답변에 {' · '.join(UNKNOWN_PHRASES)} 중 하나가 있는지\n")
    out("| # | 제품 | 질문 | 어긋난 주장 (전 → 후) | 인용 근거 (전 → 후) | 모름 인정 (전 → 후) |")
    out("|---|---|---|---|---|---|")
    details = []
    for i, (name, question) in enumerate(COMPARE_QUESTIONS, start=1):
        drug = drug_by(name)
        plain = ask(NO_RAG_PROMPT.format(name=drug["name"], question=question))
        collect_for_drug(drug, question)
        rag = run(drug["item_id"], drug["name"], question)
        used = cited_sources(rag["answer"], rag["sources"])
        wrong = {"before": _judge_wrong(drug, plain), "after": _judge_wrong(drug, rag["answer"])}
        unknown = [any(p in a for p in UNKNOWN_PHRASES) for a in (plain, rag["answer"])]
        out(f"| {i} | {drug['name']} | {question} | {len(wrong['before'])} → {len(wrong['after'])} | "
            f"0 → {len(used)} | {'O' if unknown[0] else 'X'} → {'O' if unknown[1] else 'X'} |")
        details.append((i, drug["name"], question, plain, rag["answer"], used, wrong))

    for i, name, question, plain, answer, used, wrong in details:
        out(f"\n### {i}. {question} ({name})\n")
        out("| RAG 없이 | RAG 사용 |\n|---|---|")
        cell = lambda text: text.replace("\n", "<br>").replace("|", "\\|")  # noqa: E731 — 표 칸 하나에 넣기
        out(f"| {cell(plain)} | {cell(answer)} |\n")
        out("- 인용 근거: " + (", ".join(f"[근거 {n}] {s['label']} · {s['title']}" for n, s in used) or "없음"))
        out("- 어긋난 주장(RAG 없이): " + ("; ".join(wrong["before"]) or "없음"))
        out("- 어긋난 주장(RAG 사용): " + ("; ".join(wrong["after"]) or "없음"))


# ── NF2001 응답 시간 ─────────────────────────────────────────────
def check_response_time() -> None:
    out("## NF2001 응답 시간 (대표 질문 5개)\n")
    out("첫 질문은 외부 문서 수집 · 색인을 포함하고, 두 번째는 같은 질문을 다시 한 것이다(수집 캐시 사용).\n")
    out("| # | 제품 | 질문 | 첫 질문(초) | 재질문(초) | 새로 색인한 문서 |")
    out("|---|---|---|---|---|---|")
    totals = []
    for i, (name, question) in enumerate(REPRESENTATIVE, start=1):
        drug = drug_by(name)
        times, indexed = [], []
        for _ in range(2):
            start = time.perf_counter()
            summary = collect_for_drug(drug, question)
            run(drug["item_id"], drug["name"], question)
            times.append(time.perf_counter() - start)
            indexed.append(len(summary["indexed"]))
        totals.append(times)
        out(f"| {i} | {drug['name']} | {question} | {times[0]:.1f} | {times[1]:.1f} | {indexed[0]}건 |")
    avg_first = sum(t[0] for t in totals) / len(totals)
    avg_again = sum(t[1] for t in totals) / len(totals)
    out(f"\n평균: 첫 질문 **{avg_first:.1f}초**, 재질문 **{avg_again:.1f}초**\n")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if not config.GMS_KEY:
        sys.exit("GMS_KEY 가 .env 에 없습니다.")
    stamp = datetime.now()
    out(f"# 검증 결과 — {stamp:%Y-%m-%d %H:%M}\n")
    out(f"설정: 모델 `{config.CHAT_MODEL}` · 임베딩 `{config.EMBED_MODEL}` · "
        f"청크 {config.CHUNK_SIZE}/{config.CHUNK_OVERLAP} · Top-k {config.TOP_K} · 검색 방식 {config.SEARCH_TYPE}\n")
    # python verify.py 4.2  처럼 번호를 주면 그 항목만 다시 돌린다.
    sections = {"4.1": check_meta_index,
                "NF2001": check_response_time,  # 수집 캐시가 생기기 전에 첫 질문 시간을 재려고 먼저 돌린다
                "4.2": check_collection,
                "4.3": check_answering,
                "4.4": check_services,
                "4.5": check_mmr,
                "4.6": check_rag_compare}
    for key in (sys.argv[1:] or sections):
        sections[key]()
    out(f"색인 현황: `{config.META_COLLECTION}` {count(config.META_COLLECTION)}건, "
        f"`{config.WIKI_COLLECTION}` {count(config.WIKI_COLLECTION)}건")

    path = config.ROOT / "docs" / "verification" / f"verify_{stamp:%Y%m%d_%H%M}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n저장: {path}")


if __name__ == "__main__":
    main()
