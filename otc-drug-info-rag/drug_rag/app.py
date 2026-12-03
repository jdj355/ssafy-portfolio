"""UI 영역: 약 선택과 채팅 화면, 진행 상태와 안내. (F2009, F2012)

    streamlit run app.py
"""
import logging

import streamlit as st

import config
from collect.collector import collect_for_drug
from data_prep.drugs import display_name, get_drug, load_drugs
from service.finder import find_drugs
from service.terms import explain_term, extract_terms
from rag.graph import cited_sources, run
from store.vectorstore import count

# 오류 추적 정보는 화면이 아니라 로그 파일로만 남긴다. (NF2004)
config.LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(filename=config.LOG_DIR / "app.log", level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")


def md_safe(text: str) -> str:
    """LLM 글을 화면에 그대로 쓸 때 물결표를 이스케이프한다.

    Streamlit 마크다운은 "1~2세 ... 3~4회"의 물결표 두 개 사이를 취소선으로 그린다. 용량에 취소선이 그어지면
    틀린 용량처럼 읽히므로 위험하다.
    """
    return text.replace("~", r"\~")


def render_sources(answer: str, sources: list[dict]) -> None:
    """답변이 실제로 인용한 근거만 보여 준다. 인용이 없으면 안내한다. (F2008)"""
    used = cited_sources(answer, sources)
    if not used:
        st.caption("ⓘ 답변에 인용된 근거가 없습니다. 문서로 확인된 내용이 아닐 수 있습니다.")
        return
    with st.expander(f"답변에 사용한 근거 {len(used)}건"):
        for number, s in used:
            link = f" · [원문]({s['url']})" if s["url"] else ""
            st.markdown(f"**[근거 {number}]** `{s['label']}` {s['title']}{link}")


def select_drug(item_id: str) -> None:
    """탐색 결과 카드에서 고른 약으로 바꾼다. 사이드바 선택 상자와 같은 키라 그 약의 대화로 바로 이어진다.

    위젯 키는 위젯이 그려진 뒤에 바꿀 수 없어서, 버튼의 on_click(다음 실행 전에 호출됨)에서 바꾼다.
    """
    st.session_state.item_id = item_id


def render_finder() -> None:
    """자연어 조건으로 약을 찾고, 조건에 맞는 약만 카드로 보여 준다. (F2011)"""
    with st.form("find_form", border=False):
        condition = st.text_input("원하는 약의 조건", placeholder="예) 어린이가 먹을 수 있는 시럽 해열제")
        submitted = st.form_submit_button("찾기")

    if submitted and condition.strip():
        try:
            # st.status 는 expander 라서 이 영역(expander) 안에 넣을 수 없다.
            with st.spinner("검색어를 정하고, 후보마다 허가 정보를 대조하는 중..."):
                st.session_state.found = {"condition": condition.strip(), **find_drugs(condition.strip())}
        except Exception:
            log.exception("조건 탐색 실패: %s", condition)
            st.error("약을 찾지 못했습니다. 잠시 뒤 다시 시도하거나 키와 네트워크를 확인해 주세요.")
            return

    found = st.session_state.get("found")
    if not found:
        return
    st.caption(f"‘{found['condition']}’ — 후보 {found['candidates']}건을 허가 정보와 대조해 "
               f"조건에 맞는 약 {len(found['results'])}건을 골랐습니다.")
    if not found["results"]:
        st.info("조건에 맞는 약을 찾지 못했습니다. 허가 정보에서 조건을 확인할 수 없는 약은 보여 주지 않습니다.")
    for r in found["results"]:
        drug = r["drug"]
        with st.container(border=True):
            st.markdown(f"**{drug['name']}**  \n{drug['company']} · {drug.get('group', '')}")
            st.caption(f"근거(식약처 e약은요): {md_safe(r['reason'])}")
            st.button("이 약에 대해 질문하기", key=f"pick_{drug['item_id']}",
                      on_click=select_drug, args=(drug["item_id"],))


def queue_term(term: str) -> None:
    """풀이할 용어를 기록만 한다. 풀이는 진행 상태(st.status)를 쓸 수 있는 대화 영역에서 만든다."""
    st.session_state.pending_term = term


def render_terms(drug: dict) -> None:
    """허가 정보의 어려운 용어를 버튼으로 보여 주고, 직접 입력도 받는다. (F2010)"""
    terms_by_item = st.session_state.setdefault("terms", {})
    item_id = drug["item_id"]
    # 용어 추출도 LLM 호출이라, 약을 고를 때마다 하지 않고 버튼을 눌렀을 때만 한다.
    if item_id not in terms_by_item and st.button("이 약 정보에서 어려운 용어 찾기"):
        with st.spinner("허가 정보(경고 · 주의사항 · 상호작용 · 부작용)에서 어려운 용어를 찾는 중..."):
            terms_by_item[item_id] = list(extract_terms(item_id))
        st.rerun()  # 이미 그려진 '용어 찾기' 버튼을 지우고 용어 버튼으로 다시 그린다

    terms = terms_by_item.get(item_id)
    if terms:
        st.caption("용어를 누르면 위키백과와 이 약의 허가 정보를 근거로 풀이합니다.")
        cols = st.columns(3)
        for i, term in enumerate(terms):
            cols[i % 3].button(term, key=f"term_{item_id}_{i}", on_click=queue_term, args=(term,),
                               width="stretch")
    elif terms is not None:
        st.caption("허가 정보에서 고를 만한 용어를 찾지 못했습니다. 아래에 직접 입력해 보세요.")

    with st.form(f"term_form_{item_id}", border=False, clear_on_submit=True):
        typed = st.text_input("직접 입력", placeholder="예) 소화성궤양")
        if st.form_submit_button("풀이 보기") and typed.strip():
            queue_term(typed.strip())


def render_collected(summary: dict) -> None:
    if summary["indexed"]:
        st.caption("새로 수집: " + " · ".join(d["title"] for d in summary["indexed"]))
    elif summary["cached"]:
        st.caption("이미 수집한 문서를 사용했습니다.")
    else:
        st.caption("새로 수집한 문서가 없습니다.")


st.set_page_config(page_title="일반의약품 RAG", page_icon="💊")
st.title("💊 일반의약품 복약 정보")
st.warning(config.DISCLAIMER, icon="⚠️")

# ── 실행 전 점검 (F2012) ─────────────────────────────────────────
if not config.GMS_KEY:
    st.error("GMS_KEY가 설정되지 않았습니다. `.env.example`을 복사해 `.env`를 만들고 키를 넣어 주세요.")
    st.stop()

meta_count = count(config.META_COLLECTION)
wiki_count = count(config.WIKI_COLLECTION)

drugs = load_drugs()
st.session_state.setdefault("chats", {})

with st.sidebar:
    st.header("색인 현황")
    st.metric("의약품 메타데이터", f"{meta_count}건")
    st.metric("외부 문서 청크", f"{wiki_count}건")
    if not config.WIKI_CONTACT:
        st.caption("ⓘ WIKI_CONTACT가 없어 위키백과 호출이 분당 10회로 제한됩니다.")

    st.header("검색 설정")
    search_type = st.radio(
        "외부 문서 검색 방식", config.SEARCH_TYPES, key="search_type",
        index=config.SEARCH_TYPES.index(config.SEARCH_TYPE), horizontal=True,
        format_func={"similarity": "유사도", "mmr": "MMR(다양성)"}.get,
        help="MMR은 후보를 넉넉히 가져온 뒤 서로 겹치지 않는 근거를 고릅니다. (F2014)",
    )

    st.header("의약품 선택")
    item_id = st.selectbox(
        "질문할 의약품", [d["item_id"] for d in drugs], index=None, key="item_id",
        format_func=lambda i: display_name(get_drug(i)), placeholder="제품명을 검색하세요",
    )
    if item_id and st.button("이 약의 대화 지우기", width="stretch"):
        st.session_state.chats[item_id] = []

if meta_count == 0:
    st.error("색인된 의약품이 없습니다. 터미널에서 `python build_index.py`를 먼저 실행해 주세요.")
    st.stop()

# 약을 고르기 전에는 펼쳐 두고, 고른 뒤에는 접어서 대화가 위에 보이게 한다.
with st.expander("🔎 조건으로 약 찾기", expanded=not item_id):
    render_finder()

if not item_id:
    st.info("왼쪽에서 질문할 의약품을 고르거나, 위에서 조건으로 찾아보세요.")
    st.stop()

drug = get_drug(item_id)
st.subheader(drug["name"])
st.caption(f"{drug['company']} · {drug.get('group', '')} · {drug['efficacy'][:80]}…")

with st.expander("📖 어려운 용어 풀이"):
    render_terms(drug)

# 약마다 대화 기록을 따로 유지한다. (F2009)
messages = st.session_state.chats.setdefault(item_id, [])
for m in messages:
    with st.chat_message(m["role"]):
        st.markdown(md_safe(m["content"]))
        if m["role"] == "assistant":
            render_sources(m["content"], m.get("sources", []))

# 용어 풀이 결과도 그 약의 대화 기록에 남겨, 질문 답변과 같은 방식으로 근거를 보여 준다. (F2010)
term = st.session_state.pop("pending_term", None)
if term:
    label = f"📖 ‘{term}’ 용어 풀이"
    with st.chat_message("user"):
        st.markdown(label)

    answer, sources = "", []
    with st.chat_message("assistant"):
        try:
            with st.status(f"‘{term}’ 문서를 확인하는 중...", expanded=False) as status:
                result = explain_term(drug, term, history=messages, on_step=lambda msg: status.update(label=msg),
                                      search_type=search_type)
                if result["collected"]:
                    st.caption(f"새로 수집: {result['collected']['title']}")
                answer, sources = result["answer"], result["sources"]
                status.update(label=f"완료 · 근거 후보 {len(sources)}건", state="complete")
        except Exception:
            log.exception("용어 풀이 실패: item=%s term=%s", item_id, term)
            st.error("용어 풀이를 만들지 못했습니다. 잠시 뒤 다시 시도하거나 키와 네트워크를 확인해 주세요.")

        if answer:
            st.markdown(md_safe(answer))
            render_sources(answer, sources)

    if answer:
        messages.append({"role": "user", "content": label})
        messages.append({"role": "assistant", "content": answer, "sources": sources})
        st.rerun()

question = st.chat_input("이 약에 대해 궁금한 점을 물어보세요")
if question:
    with st.chat_message("user"):
        st.markdown(md_safe(question))

    answer, sources = "", []
    with st.chat_message("assistant"):
        try:
            with st.status("검색어를 정하는 중...", expanded=False) as status:
                summary = collect_for_drug(drug, question,
                                           on_step=lambda msg: status.update(label=msg))
                render_collected(summary)
                status.update(label="근거를 찾아 답변을 만드는 중...")
                result = run(item_id, drug["name"], question, history=messages, search_type=search_type)
                answer, sources = result["answer"], result["sources"]
                status.update(label=f"완료 · 근거 후보 {len(sources)}건", state="complete")
        except Exception:
            log.exception("답변 생성 실패: item=%s", item_id)
            st.error("답변을 만들지 못했습니다. 잠시 뒤 다시 시도하거나 키와 네트워크를 확인해 주세요.")

        if answer:
            st.markdown(md_safe(answer))
            render_sources(answer, sources)

    if answer:
        messages.append({"role": "user", "content": question})
        messages.append({"role": "assistant", "content": answer, "sources": sources})
        st.rerun()  # 사이드바 색인 건수를 새로 수집한 문서까지 반영해 다시 그린다
