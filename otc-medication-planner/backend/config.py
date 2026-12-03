"""실행 설정. 키는 .env(환경변수)로만 읽는다. (NF3001)

.env 에 같은 이름으로 적으면 아래 기본값보다 우선한다.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent          # backend/
PROJECT_ROOT = ROOT.parent
load_dotenv(PROJECT_ROOT / ".env")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


def key(name: str) -> str:
    """키는 호출할 때마다 읽는다. 키 없음 시험(os.environ.pop)이 바로 반영되도록."""
    return os.getenv(name, "").strip()


# ── 키 이름 (값은 .env) ──────────────────────────────────────────
GMS_KEY_NAME = "GMS_KEY"
DATA_GO_KR_KEY_NAME = "DATA_GO_KR_KEY"   # e약은요 · DUR 품목정보 · 약국 정보 (공공데이터포털 키 하나)
KAKAO_KEY_NAME = "KAKAO_REST_KEY"        # 카카오 로컬 (지역명 → 좌표)

# ── 모델 ─────────────────────────────────────────────────────────
GMS_BASE_URL = "https://gms.ssafy.io/gmsapi/api.openai.com/v1/"
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-5.4-nano")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")

# ── 외부 API 주소 ────────────────────────────────────────────────
EASY_DRUG_URL = "https://apis.data.go.kr/1471000/DrbEasyDrugInfoService/getDrbEasyDrugList"
DUR_BASE_URL = "https://apis.data.go.kr/1471000/DURPrdlstInfoService03"
PHARMACY_BASE_URL = "https://apis.data.go.kr/B552657/ErmctInsttInfoInqireService"
KAKAO_KEYWORD_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
HTTP_TIMEOUT = _int("HTTP_TIMEOUT", 10)

# ── Tool 기본값 ──────────────────────────────────────────────────
DRUG_SEARCH_LIMIT = _int("DRUG_SEARCH_LIMIT", 10)     # 후보 약 최대 수 (F3002)
PHARMACY_RADIUS_M = _int("PHARMACY_RADIUS_M", 1000)   # 약국 검색 기본 반경 (F3004, Tool 단독 호출 기본값)
PHARMACY_LIMIT = _int("PHARMACY_LIMIT", 50)          # 반경 안 약국을 넉넉히 넘겨야 방문 시각에 연 곳을 놓치지 않는다

# ── Agent ────────────────────────────────────────────────────────
MAX_REPLAN = _int("MAX_REPLAN", 3)                    # 재계획 상한 (NF3004)
TRAVEL_BUFFER_MIN = _int("TRAVEL_BUFFER_MIN", 30)     # 약국 마감 전 도착 여유 (F3008 역산)
RADIUS_STEPS_M = (1000, 2000, 3000, 5000)             # 첫 검색 반경과 재계획 때 넓히는 반경 (최대 3회 확대 = 재계획 상한)

# ── 서버 ─────────────────────────────────────────────────────────
LOGGING_ENABLED = os.getenv("LOGGING_ENABLED", "1") != "0"
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500").split(",")

# ── 저장소 ───────────────────────────────────────────────────────
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = Path(os.getenv("DB_PATH") or DATA_DIR / "planner.db")

DISCLAIMER = (
    "이 서비스는 식약처 공공데이터(e약은요 · DUR)와 약국 정보를 정리해 보여 줄 뿐, "
    "의사 · 약사의 진료나 복약지도를 대신하지 않습니다. 복용 전 반드시 약사와 상의하세요."
)
