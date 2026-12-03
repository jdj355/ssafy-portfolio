"""2회차 Vector DB 재사용 (F3022)

2회차 drug_rag 의 drug_meta 색인 방식을 그대로 옮겼다.
  - 약 1건 = 1청크, 청크 ID = 품목기준코드 → 다시 색인해도 중복 없음
  - 색인 텍스트 = 제품명 · 업체명 · 분류 · 효능 · 사용법 · 경고 · 주의사항 · 상호작용 · 부작용 · 보관법
"""
import json
from functools import lru_cache

import config

DRUGS_PATH = config.DATA_DIR / "drugs.json"
CHROMA_DIR = config.DATA_DIR / "chroma_db"
META_COLLECTION = "drug_meta"
DRUG_DETAIL_URL = "https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq={item_id}"

INDEX_FIELDS = [("name", "제품명"), ("company", "업체명"), ("group", "분류"), ("efficacy", "효능"),
                ("usage", "사용법"), ("warning", "경고"), ("caution", "주의사항"), ("interaction", "상호작용"),
                ("side_effect", "부작용"), ("storage", "보관법")]


def load_drugs() -> list[dict]:
    return json.loads(DRUGS_PATH.read_text(encoding="utf-8"))["items"]


def to_index_text(d: dict) -> str:
    return "\n".join(f"{label}: {d[k]}" for k, label in INDEX_FIELDS if d.get(k))


@lru_cache(maxsize=1)
def _store():
    from langchain_chroma import Chroma
    from langchain_openai import OpenAIEmbeddings
    emb = OpenAIEmbeddings(model=config.EMBED_MODEL, api_key=config.key(config.GMS_KEY_NAME),
                           base_url=config.GMS_BASE_URL)
    return Chroma(collection_name=META_COLLECTION, embedding_function=emb, persist_directory=str(CHROMA_DIR))


def count() -> int:
    """색인된 청크 수. 색인 폴더가 없으면 0 (Chroma 를 만들지 않는다)."""
    if not CHROMA_DIR.exists():
        return 0
    try:
        return _store()._collection.count()
    except Exception:
        return 0


def build() -> int:
    drugs = load_drugs()
    store = _store()
    stored = store.get(ids=[d["item_id"] for d in drugs], include=["documents"])
    current = dict(zip(stored["ids"], stored["documents"]))
    todo = [d for d in drugs if current.get(d["item_id"]) != to_index_text(d)]
    if todo:
        store.add_texts(
            texts=[to_index_text(d) for d in todo], ids=[d["item_id"] for d in todo],
            metadatas=[{"source_type": "meta", "item_id": d["item_id"], "title": d["name"],
                        "company": d.get("company") or "", "group": d.get("group") or "",
                        "url": DRUG_DETAIL_URL.format(item_id=d["item_id"])} for d in todo])
    return len(todo)


def search(query: str, k: int = 4) -> list[dict]:
    docs = _store().similarity_search_with_relevance_scores(query, k=k)
    return [{"title": d.metadata.get("title"), "item_id": d.metadata.get("item_id"),
             "url": d.metadata.get("url"), "score": round(float(s), 3), "text": d.page_content[:1200],
             "source": "식약처 e약은요 (2회차 색인 drug_meta)"} for d, s in docs]
