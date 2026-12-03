"""실행 설정. 경로 · 모델 · 청킹 · 검색 값은 코드가 아니라 여기(또는 .env)에서 바꾼다. (F2005, F2006)

.env 에 같은 이름으로 적으면 아래 기본값보다 우선한다.  예) CHUNK_SIZE=500
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


# ── 키 (NF2003: 환경변수로만 읽는다) ─────────────────────────────
GMS_KEY = os.getenv("GMS_KEY", "").strip()
WIKI_CONTACT = os.getenv("WIKI_CONTACT", "").strip()

# ── 모델 ─────────────────────────────────────────────────────────
GMS_BASE_URL = "https://gms.ssafy.io/gmsapi/api.openai.com/v1/"
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-5.4-nano")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")

# ── 경로 ─────────────────────────────────────────────────────────
DATA_DIR = ROOT / "data"
DRUGS_PATH = DATA_DIR / "drugs.json"
WIKI_CACHE_DIR = DATA_DIR / "wiki_cache"          # 검색 결과 · 문서 본문 캐시 (NF2002)
COLLECT_LOG_PATH = DATA_DIR / "collect_log.json"  # 항목별로 이미 수집한 검색어 (F2004)
CHROMA_DIR = Path(os.getenv("CHROMA_DIR") or ROOT / "chroma_db")  # 색인 없음 안내(F2012) 확인 때 빈 경로로 바꿔 본다
LOG_DIR = ROOT / "logs"

# ── 컬렉션 (F2002, F2005: 메타데이터와 외부 문서를 분리) ─────────
META_COLLECTION = "drug_meta"
WIKI_COLLECTION = "wiki_docs"

# ── 청킹 · 검색 ──────────────────────────────────────────────────
CHUNK_SIZE = _int("CHUNK_SIZE", 1000)
CHUNK_OVERLAP = _int("CHUNK_OVERLAP", 200)
TOP_K = _int("TOP_K", 5)                  # 외부 문서에서 가져올 근거 수

# 외부 문서 검색 방식 (F2014). similarity = 유사도 순 Top-k, mmr = 후보를 넉넉히 가져와 겹치지 않게 Top-k
SEARCH_TYPES = ("similarity", "mmr")
SEARCH_TYPE = os.getenv("SEARCH_TYPE", "similarity")
MMR_FETCH_K = _int("MMR_FETCH_K", 20)          # MMR이 먼저 가져올 후보 수
MMR_LAMBDA = float(os.getenv("MMR_LAMBDA", 0.5))  # 1에 가까울수록 유사도, 0에 가까울수록 다양성 우선

# ── 조건 기반 항목 탐색 (F2011) ──────────────────────────────────
FIND_CANDIDATES = _int("FIND_CANDIDATES", 20)  # 메타데이터 색인에서 먼저 가져올 후보 수
FIND_MAX_RESULTS = _int("FIND_MAX_RESULTS", 5)  # 프롬프트 4-2가 최종으로 고르는 약 수

# ── 용어 풀이 (F2010) ────────────────────────────────────────────
MAX_TERMS = _int("MAX_TERMS", 8)          # 프롬프트 5가 허가 정보에서 뽑는 어려운 용어 수

# ── 외부 문서 수집 ───────────────────────────────────────────────
MAX_KEYWORDS = _int("MAX_KEYWORDS", 3)    # 프롬프트 1이 뽑는 일반 검색어 수 (성분명 제외)
WIKI_SEARCH_LIMIT = _int("WIKI_SEARCH_LIMIT", 5)
MAX_SELECT = _int("MAX_SELECT", 3)        # 프롬프트 2가 고르는 문서 수
MIN_DOC_CHARS = _int("MIN_DOC_CHARS", 300)    # 이보다 짧은 문서는 버린다 (항목 자체 문서는 예외)
MAX_DOC_CHARS = _int("MAX_DOC_CHARS", 20000)  # 긴 문서는 앞부분만 쓴다 (항목 자체 문서는 예외)
WIKI_SLEEP_SEC = 0.3                      # 위키 호출 간격 (NF2006)

# ── 출처 표기 ────────────────────────────────────────────────────
SOURCE_LABELS = {"meta": "식약처 e약은요", "wiki": "위키백과"}
DRUG_DETAIL_URL = "https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq={item_id}"

DISCLAIMER = (
    "이 서비스는 식약처 e약은요와 위키백과 문서를 요약해 보여 줄 뿐, 의사·약사의 진료나 복약지도를 "
    "대신하지 않습니다. 복용 여부·용량은 반드시 의사 또는 약사와 상의하세요."
)
