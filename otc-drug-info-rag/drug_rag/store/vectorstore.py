"""Vector Store 영역: 컬렉션 생성·조회, 청킹·임베딩 색인. (F2002, F2005)"""
from datetime import date
from functools import lru_cache

from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

import config
from data_prep.drugs import to_index_text


@lru_cache(maxsize=1)
def get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=config.EMBED_MODEL, api_key=config.GMS_KEY, base_url=config.GMS_BASE_URL
    )


@lru_cache(maxsize=None)
def get_store(collection: str) -> Chroma:
    return Chroma(
        collection_name=collection,
        embedding_function=get_embeddings(),
        persist_directory=str(config.CHROMA_DIR),
    )


def count(collection: str) -> int:
    """저장된 청크 수. 색인 폴더가 없으면 0."""
    if not config.CHROMA_DIR.exists():
        return 0
    return get_store(collection)._collection.count()


# ── RAG 1: 항목 메타데이터 ───────────────────────────────────────
def index_drugs(drugs: list[dict]) -> int:
    """항목당 1청크, 청크 ID = item_id. 새로 생기거나 내용이 바뀐 항목만 upsert하고, 쓴 건수를 돌려준다.

    청크 ID가 고정이라 다시 실행해도 중복 저장되지 않는다. 바뀌지 않은 항목까지 매번 upsert하지 않는 이유:
    ChromaDB 1.5.9에서 한 프로세스가 이미 있는 항목 전체를 거듭 upsert하면 hnsw 색인 파일이 깨지는 것을 확인했다.
    """
    store = get_store(config.META_COLLECTION)
    stored = store.get(ids=[d["item_id"] for d in drugs], include=["documents"])
    current = dict(zip(stored["ids"], stored["documents"]))
    drugs = [d for d in drugs if current.get(d["item_id"]) != to_index_text(d)]
    if not drugs:
        return 0
    store.add_texts(
        texts=[to_index_text(d) for d in drugs],
        ids=[d["item_id"] for d in drugs],
        metadatas=[
            {
                "source_type": "meta",
                "item_id": d["item_id"],
                "title": d["name"],
                "company": d["company"],
                "group": d.get("group", ""),
                "url": config.DRUG_DETAIL_URL.format(item_id=d["item_id"]),
            }
            for d in drugs
        ],
    )
    return len(drugs)


# ── RAG 2: 외부 문서 ─────────────────────────────────────────────
def split_text(text: str) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP
    )
    return splitter.split_text(text)


def index_wiki_page(drug: dict, page: dict, keyword: str) -> int:
    """문서 1개를 청킹해 wiki_docs 에 넣는다. 청크 ID = item_id:page_id:순번.

    같은 문서를 다른 약이 수집해도 item_id 가 달라 서로 덮어쓰지 않는다.
    """
    chunks = split_text(page["text"])
    if not chunks:
        return 0
    get_store(config.WIKI_COLLECTION).add_texts(
        texts=chunks,
        ids=[f"{drug['item_id']}:{page['page_id']}:{i}" for i in range(len(chunks))],
        metadatas=[
            {
                "source_type": "wiki",
                "item_id": drug["item_id"],
                "product": drug["name"],
                "doc_id": str(page["page_id"]),
                "title": page["title"],
                "url": page["url"],
                "keyword": keyword,
                "collected_at": date.today().isoformat(),
            }
            for _ in chunks
        ],
    )
    return len(chunks)
