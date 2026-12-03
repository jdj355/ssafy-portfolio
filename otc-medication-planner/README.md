# 💊 일반의약품 복약 플래너

> AI 코어 프로젝트 3회차 — **Agent 기반 도메인 플래너 서비스** · 서울 17반 전동재

> ⚠️ **면책 안내** — 이 서비스는 식약처 공공데이터(e약은요 · DUR)와 약국 정보를 정리해 보여 줄 뿐, 의사 · 약사의 진료나 복약지도를 대신하지 않습니다. 복용 전 반드시 약사와 상의하세요.
> (건강 도메인이므로 이 문구를 모든 최종 응답과 화면 상단에 고정 표시합니다. — F3011, F3018)

---

## 1. 프로젝트 개요

증상 · 나이 · 임신 여부 · 지금 먹는 약 · 지역 · 방문 시각을 대화로 말하면, Agent가 필요한 Tool을 스스로 골라 호출하고 결과를 사용자 제약과 비교해 다음 내용을 **복약 계획**으로 제안합니다.

- **먹어도 되는 일반의약품**: 연령금기 · 임부금기 · 성분 중복 · 병용금기를 확인한 약
- **그 시각에 문을 연 약국**: 방문 요일 운영시간 기준
- **늦어도 몇 시까지 도착해야 하는지**: 마감 시각 − 이동 여유 30분으로 역산

2회차 「일반의약품 복약 정보 RAG」 도메인을 이어 갑니다. 2회차가 "이 약에 대해 묻고 답하기"였다면, 3회차는 "내 조건에 맞는 약을 고르고, 어디서 언제 사서 언제 먹을지 계획하기"입니다. 2회차 Vector DB는 RAG 검색 Tool(F3022)로 붙였습니다.

### 도메인 선택 조건 충족 근거

| 조건 | 이 프로젝트 |
|---|---|
| Tool로 래핑할 외부 API 3종 이상 | 식약처 e약은요(후보) · 식약처 DUR 품목정보(상세/금기) · 국립중앙의료원 약국 정보(보조) + 카카오 로컬(지역 → 좌표) |
| 판단이 필요한 요청 | "7살 아이가 열나는데 토요일 밤 9시에 역삼역 근처에서 살 수 있는 시럽 해열제" → 연령금기, 방문 시각 운영 여부를 Tool 결과로 계산해야 답할 수 있음 |
| 재계획이 의미 있는 요청 | 후보 약이 모두 금기에 걸리면 다음 후보 → 상위 효능, 연 약국이 없으면 반경 1 → 2 → 3 → 5km |
| 저장 · 관리할 결과물 | 복약 계획: 약 · 날짜 · 약국 방문 시각 · 복용 시작/종료 시각 · 약국 · 판단 근거 · 생성 일시 |
| 위험 도메인 면책 | 건강 도메인 → 면책 문구 고정 표시 |

### 기술 스택

| 영역 | 사용 |
|---|---|
| 언어 | Python 3.10+ (개발 환경 3.12) |
| Agent | LangGraph 1.2.10, LangChain 1.3.14, langchain-openai 1.4.3 |
| LLM · 임베딩 | SSAFY GMS (`gpt-5.4-nano`, `text-embedding-3-small`) |
| 백엔드 | FastAPI 0.141.1, Uvicorn 0.52.4, Pydantic 2.13.5 |
| 저장소 | SQLite (계획 · 실행 로그), Chroma 1.5.9 (2회차 Vector DB) |
| 프론트엔드 | HTML5 · CSS3 · JavaScript (Vanilla) |

전체 버전은 [`requirements.txt`](requirements.txt)에 명세서의 필수 라이브러리 버전 그대로 고정했습니다.

---

## 2. 실행 방법

### 2-1. 설치

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env  → 값 채우기 (3장)
```

### 2-2. RAG 색인 만들기 (심화 F3022, 최초 1회)

```bash
cd backend
python build_index.py             # data/drugs.json(2회차 200건) → data/chroma_db 의 drug_meta 컬렉션. 다시 실행해도 중복 없음
```

색인을 만들지 않아도 서비스는 동작합니다. 이 경우 `rag_search`가 `NO_INDEX`로 응답합니다.

### 2-3. 백엔드 실행

```bash
cd backend
uvicorn api.main:app --port 8000
```

- API 문서(Swagger): http://localhost:8000/docs
- 상태 확인: http://localhost:8000/api/status (키 설정 여부, 색인 건수, 로깅 Agent 연결 여부)

### 2-4. 프론트엔드 실행 (다른 터미널)

```bash
cd frontend
python -m http.server 5500
```

- 화면: http://localhost:5500
- 백엔드가 8000번이 아니면 `http://localhost:5500/?api=http://localhost:8001` 처럼 주소를 넘깁니다.
- CORS 허용 주소는 기본 `localhost:5500`, `127.0.0.1:5500`입니다. 다른 포트에서 열면 `.env`의 `CORS_ORIGINS`에 추가합니다.

---

## 3. API 키 발급 및 설정

모든 키는 프로젝트 루트의 `.env`에만 적고, 소스코드에는 적지 않습니다 (NF3001). `.env`는 `.gitignore`에 들어 있습니다.

| 환경변수 | 필수 | 발급 절차 |
|---|---|---|
| `GMS_KEY` | ✅ | [SSAFY GMS](https://gms.ssafy.io/web/)에서 키 발급. LLM과 임베딩에 사용 |
| `DATA_GO_KR_KEY` | ✅ | [공공데이터포털](https://www.data.go.kr/) 회원가입 → 아래 3개 API를 **각각 활용신청** → 마이페이지의 **일반 인증키(Decoding)** 를 입력 |
| `KAKAO_REST_KEY` | ✅ | [Kakao Developers](https://developers.kakao.com/) → 내 애플리케이션 → 애플리케이션 추가 → 앱 키의 **REST API 키** |

공공데이터포털에서 활용신청할 API는 다음 3개입니다. 키 하나로 쓰지만 API마다 신청해야 하며, 신청하지 않은 API를 부르면 `SERVICE_KEY_IS_NOT_REGISTERED` 오류(403)가 납니다.

1. [식품의약품안전처_의약품개요정보(e약은요)](https://www.data.go.kr/data/15075057/openapi.do)
2. [식품의약품안전처_의약품안전사용서비스(DUR)품목정보](https://www.data.go.kr/data/15059486/openapi.do)
3. [국립중앙의료원_전국 약국 정보 조회 서비스](https://www.data.go.kr/data/15000576/openapi.do)

### 선택 설정 (`backend/config.py` 기본값을 덮어씀)

| 환경변수 | 기본값 | 뜻 |
|---|---|---|
| `CHAT_MODEL` | `gpt-5.4-nano` | 대화 모델 |
| `EMBED_MODEL` | `text-embedding-3-small` | 임베딩 모델 |
| `MAX_REPLAN` | `3` | 재계획 상한 (NF3004) |
| `TRAVEL_BUFFER_MIN` | `30` | 약국 마감 전 도착 여유(분). "늦어도 도착 시각" 역산에 사용 |
| `PHARMACY_RADIUS_M` | `1000` | 약국 Tool 단독 호출 시 기본 반경(m) |
| `DRUG_SEARCH_LIMIT` | `10` | 후보 약 최대 수 |
| `PHARMACY_LIMIT` | `50` | 반경 안 약국 최대 수 |
| `HTTP_TIMEOUT` | `10` | 외부 API 타임아웃(초) |
| `LOGGING_ENABLED` | `1` | `0`이면 로깅 Agent 없이 실행 (메인 · 로깅 Agent 분리 확인용) |
| `CORS_ORIGINS` | `http://localhost:5500,http://127.0.0.1:5500` | 프론트엔드 주소 |
| `DB_PATH` | `data/planner.db` | SQLite 파일 위치 |

키가 비어 있으면 Tool은 `INVALID_KEY`로 실패하고, 화면에는 키 원문이나 오류 상세 대신 설정 안내만 표시됩니다 (NF3002).

---

## 4. 전체 기능

### 4-1. 필수 기능 (F3001 ~ F3019)

| 번호 | 분류 | 요구사항 | 구현 내용 | 위치 |
|---|---|---|---|---|
| F3001 | Tool | Tool 명세 정의 및 등록 | 이름 · 설명(언제 쓰는지) · 입력 스키마로 레지스트리에 등록하고, 외부 API 툴과 로컬 서버 API 툴을 구분. 공통 응답 `{"ok": true, "data"}` / `{"ok": false, "error": {code, message}}`. 예외를 밖으로 던지지 않음 | `backend/tools/base.py`, `registry.py` |
| F3002 | Tool | 후보 조회 Tool | `search_drugs`: e약은요로 증상 · 효능 · 제품명별 후보와 `item_id` 확보. 기본 10건. 요청 기준과 실제 조회 기준이 다르면(예: "열" → "해열") `notes`로 밝힘 | `tools/drug_search.py` |
| F3003 | Tool | 상세정보 조회 Tool | `get_drug_safety`: DUR 연령금기 · 임부금기 · 병용금기 · 효능군중복 · 용량주의 + 성분. 확인 못 한 항목은 `null`로 두고 임의 값으로 채우지 않음. 없는 품목은 `NOT_FOUND` | `tools/drug_dur.py` |
| F3004 | Tool | 보조 정보 검색 Tool | `search_pharmacies`: 카카오 로컬(지역 → 좌표) + 국립중앙의료원 약국(이름 · 주소 · 전화 · 링크 · 요일별 운영시간). 결과 없음은 `NO_DATA`. 약국 재고는 알 수 없으므로 약과 약국을 임의로 묶지 않음 | `tools/pharmacy.py` |
| F3005 | Agent | 사용자 요청 분석 | 기준(날짜 · 시각) · 선호(지역 · 증상 · 제형) · 제약(나이 · 임신 · 복용 중인 약) 추출. 요일 · 오늘/내일은 규칙으로 계산. 말하지 않은 조건은 비워 두고, 판단에 꼭 필요한 값이 없으면 Tool 호출 전에 되물음 | `agents/graph.py` `analyze` |
| F3006 | Agent | 작업 계획 수립 | `search_drugs → get_drug_safety(후보마다) → search_pharmacies(지역이 있을 때)`. 인사 · 사용법 질문은 계획 단계를 건너뜀 | `agents/graph.py` `plan` |
| F3007 | Agent | Tool 호출 및 결과 통합 | 앞 Tool의 `item_id`를 다음 Tool 입력으로 전달, 결과를 Tool 이름별로 모음. 한 Tool이 실패해도 사유를 기록하고 진행. DUR은 동시 호출 + 캐시 | `agents/graph.py` `execute` |
| F3008 | Agent | 제약 적합성 판단 | 규칙으로 계산(LLM 없음): 연령 · 임부 · 성분 중복 · 병용금기, 약국 `open ≤ 방문 시각`이고 `방문 시각 + 30분 ≤ close`. 재고는 지어내지 않고 **늦어도 `close − 30분`까지 도착**을 역산해 제시 | `agents/judge.py` |
| F3009 | Agent | 재계획 | 충족 후보가 0일 때만: 다음 후보(이미 받은 목록 재사용) → 상위 효능 / 반경 1 → 2 → 3 → 5km. 이미 받은 DUR 결과는 다시 부르지 않음. `INVALID_KEY` · 위치 오류(`NOT_FOUND`, `AMBIGUOUS`)는 재계획하지 않고 안내 · 되묻기. 상한 3회에 닿으면 멈추고 조건 조정을 되물음 | `agents/graph.py` `replan` |
| F3010 | Agent | 대화 맥락 유지 | 세션별로 누적 조건과 직전 추천 요약(약 이름 · `item_id` · 약국)만 보관. Tool 원본 응답은 보관하지 않음. 후속 요청은 바뀐 조건만 갱신 | `agents/memory.py` |
| F3011 | Agent | 최종 응답 생성 | 추천 약 · 약국 · 판단 기준 · 근거 Tool · 제외 사유 + 면책 문구 | `agents/graph.py` `respond` |
| F3012 | 로깅 | 실행 이벤트 발행 | `run_start/end` · `stage_start/end` · `tool_call/result`(소요 시간) · `decision`(LLM 판단 + 이유) · `replan` · `error`. 모든 이벤트에 `session_id`, `run_id`, `seq`. 발행자는 구독자를 모름 | `events/bus.py` |
| F3013 | 로깅 | 실행 로그 저장 | 로깅 서브 Agent가 구독 → SQLite `run_events`에 세션 단위로 발생 순서대로 저장. 수집 · 저장에 LLM 미사용. 저장에 실패해도 대화는 정상 동작 | `agents/logging_agent.py`, `store/db.py` |
| F3014 | 로깅 | 실행 로그 조회 및 삭제 | 세션 목록 · 상세(실행 순서) · 삭제만 제공. **수정 API 없음** | `api/routers.py` |
| F3015 | 계획 | 계획 저장 및 조회 | 약 · 날짜 · 방문/복용 시각 · 약국 · 근거 · 생성 일시 저장. 같은 날짜에 시간이 겹치면(자정 넘김 포함) 저장은 하되 겹치는 계획을 함께 알리고, 성분까지 같으면 "성분 중복 가능" 표시 | `store/db.py`, `api/routers.py` |
| F3016 | 계획 | 계획 수정 및 삭제 | 날짜 · 시각 등 핵심 값 수정, 삭제. 결과가 계획 관리 화면 목록에 바로 반영 | `api/routers.py`, `frontend/app.js` |
| F3017 | 서버 | 백엔드 API 서버 | FastAPI, 대화 · 계획 · 실행 로그 · 상태 경로 분리, 요청/응답은 Pydantic 모델 (5장) | `backend/api/` |
| F3018 | UI | 프론트엔드 화면 | 대화 화면 · 계획 관리 화면 · 실행 로그 화면, 모두 백엔드 API 호출 | `frontend/` |
| F3019 | UI | 실행 과정 및 상태 표시 | 답변과 함께 실행 단계 · Tool 호출 이력을 순서대로 타임라인으로 표시, 재계획 지점 🔁 구분, 처리 중 표시, Tool 실패 · API 키 누락 안내 | `frontend/app.js` |

### 4-2. 심화 기능 (선택: F3020, F3022)

| 번호 | 요구사항 | 구현 내용 | 위치 |
|---|---|---|---|
| F3020 | 이상 징후 판단 | 로깅 Agent가 실행 로그를 **규칙으로** 판정: 같은 Tool · 같은 입력 반복 호출(`repeated_call`), 재계획 상한 도달(`excessive_replan`), 계획에 없던 Tool 호출(`unplanned_call`). 근거 이벤트가 없으면 '이상 없음'이 아니라 **'판정 불가'**. **이상으로 판정한 실행에만** LLM이 원인을 3문장 이내로 진단하고, 진단은 판정과 별도 테이블(`run_verdicts` / `run_diagnoses`)에 저장. 메인 Agent는 직전 판정을 참조 | `agents/logging_agent.py` |
| F3022 | RAG 검색 Tool | 로컬 서버 API 툴 `rag_search`: 2회차 `drug_meta` 색인(식약처 e약은요 200건)을 검색. 복용법 · 보관법처럼 DUR로 확인할 수 없는 질문에 Agent가 선택. 근거 문서와 출처를 함께 제시. 색인이 없으면 `NO_INDEX` | `tools/rag_search.py`, `rag/index.py`, `build_index.py` |

F3021(Planner · Worker 구조 전환)과 F3023(캘린더 연동 Tool)은 선택하지 않았습니다.

### 4-3. 비기능 요구사항 (NF3001 ~ NF3007)

| 번호 | 요구사항 | 적용 |
|---|---|---|
| NF3001 | API 키 관리 | 키는 `.env`에서만 읽음(`config.key()`), `.env`는 형상관리 제외 |
| NF3002 | 화면 노출 제한 | 전역 예외 처리기가 스택 · 키가 든 URL 대신 일반 안내만 반환, LLM 오류 원문 숨김 |
| NF3003 | Tool 실패 처리 | 모든 Tool이 예외 대신 실패 응답을 반환, 실패해도 다음 단계 진행 |
| NF3004 | 재계획 상한 | `MAX_REPLAN=3` |
| NF3005 | 응답 시간 | 대표 요청 10개 1.5 ~ 18.3초 (DUR 동시 호출 + 캐시로 36초 → 10 ~ 25초로 단축) |
| NF3006 | 모듈 분리 | `frontend/` · `backend/` 분리, Agent · Tool · 이벤트 · 저장소를 파일 단위로 분리 |
| NF3007 | 출처와 이용 조건 | 6장 |

---

## 5. 백엔드 API 요약

자세한 요청/응답 형식은 [API 명세서](docs/API_명세서.md)에 있습니다.

| 분류 | 메서드 · 경로 | 설명 |
|---|---|---|
| 대화 | `POST /api/chat` | 메시지 처리, 답변 + 실행 단계 · Tool 호출 이력 · 재계획 정보 반환 |
| 계획 | `GET /api/plans` | 계획 목록 |
| | `POST /api/plans` | 계획 저장 (201, 겹치는 계획 함께 반환) |
| | `GET /api/plans/{plan_id}` | 계획 상세 |
| | `PUT /api/plans/{plan_id}` | 계획 수정 (겹치는 계획 함께 반환) |
| | `DELETE /api/plans/{plan_id}` | 계획 삭제 (204) |
| 실행 로그 | `GET /api/logs` | 세션 단위 실행 로그 목록 |
| | `GET /api/logs/{session_id}` | 세션 실행 로그 상세 (실행 순서, 이상 징후 판정 포함) |
| | `DELETE /api/logs/{session_id}` | 실행 로그 삭제 (204). 수정 API는 두지 않음 |
| 상태 | `GET /api/status` | 키 설정 여부, RAG 색인 건수, 로깅 Agent 연결 여부 |
| | `GET /api/tools` | 등록된 Tool 이름 · 종류 · 설명 · 입력 스키마 |

---

## 6. 사용한 외부 API의 출처와 이용 조건

| 출처 | 제공 기관 | 사용 Tool | 이용 조건 |
|---|---|---|---|
| [의약품개요정보(e약은요)](https://www.data.go.kr/data/15075057/openapi.do) | 식품의약품안전처 / 공공데이터포털 | `search_drugs` | 이용허락범위 제한 없음. 활용신청 필요 |
| [의약품안전사용서비스(DUR) 품목정보](https://www.data.go.kr/data/15059486/openapi.do) | 식품의약품안전처 / 공공데이터포털 | `get_drug_safety` | 이용허락범위 제한 없음. 활용신청 필요 |
| [전국 약국 정보 조회 서비스](https://www.data.go.kr/data/15000576/openapi.do) | 국립중앙의료원 / 공공데이터포털 | `search_pharmacies` | 공공데이터포털 이용약관. 활용신청 필요 |
| [카카오 로컬 API (키워드 검색)](https://developers.kakao.com/docs/latest/ko/local/dev-guide) | 카카오 | `search_pharmacies` 내부 (지역 → 좌표) | Kakao Developers 운영정책 · 약관 |
| 2회차 Vector DB (e약은요 200건) | 식품의약품안전처 원천 데이터 | `rag_search` | e약은요와 동일 |

**호출 한도**: 공공데이터포털 3개 API는 마이페이지 → 활용신청 현황의 "일일 트래픽", 카카오 로컬은 Kakao Developers 앱 설정의 쿼터에서 확인합니다. 한도 수치는 아직 기록하지 못했습니다(검증 기록의 NF3007 WARN). 확인한 뒤 이 표와 [요구사항 정의서](docs/요구사항_정의서.md) 2.1에 적습니다.

**한도 · 약관 준수 방법**: DUR 조회 결과는 6시간 메모리 캐시로 재사용하고, 재계획 때 이미 받은 결과는 다시 부르지 않습니다. 외부 API 원본 응답은 저장하지 않고 판단에 필요한 값만 사용합니다. 한도 초과(`LIMITED_NUMBER_OF_SERVICE_REQUESTS`)는 실패 응답으로 바꿔 안내합니다.

---

## 7. 프로젝트 구조

```
├── .env.example              환경변수 견본 (.env 로 복사해 사용)
├── requirements.txt
├── backend/
│   ├── config.py             실행 설정 (키는 환경변수로만)
│   ├── agents/
│   │   ├── graph.py          메인 Agent (LangGraph: analyze → plan → execute → judge → replan → respond)
│   │   ├── judge.py          제약 적합성 계산 (규칙)
│   │   ├── memory.py         대화 맥락
│   │   ├── prompts.py, llm.py
│   │   └── logging_agent.py  로깅 서브 Agent (이벤트 저장, 이상 징후 판정 · 진단)
│   ├── tools/
│   │   ├── base.py           공통 응답 · 실패 코드
│   │   ├── registry.py       Tool 등록
│   │   ├── drug_search.py    search_drugs      (외부: e약은요)
│   │   ├── drug_dur.py       get_drug_safety   (외부: DUR)
│   │   ├── pharmacy.py       search_pharmacies (외부: 약국 + 카카오)
│   │   └── rag_search.py     rag_search        (로컬: 2회차 Vector DB)
│   ├── events/bus.py         이벤트 발행 · 구독
│   ├── rag/index.py          Chroma 색인
│   ├── store/db.py           SQLite (plans · run_events · run_verdicts · run_diagnoses)
│   ├── api/                  FastAPI (main.py, routers.py, schemas.py)
│   ├── build_index.py        RAG 색인 생성
│   └── check_*.py            검증 스크립트
├── frontend/                 index.html, app.js, style.css
├── data/drugs.json           2회차 수집 데이터 (200건)
└── docs/                     요구사항 정의서 · Agent 설계 문서 · Tool 정의서 · API 명세서 · 검증 결과
```

### Tool 목록

| Tool | 종류 | 언제 쓰는지 | 주요 입력 | 실패 코드 |
|---|---|---|---|---|
| `search_drugs` | 외부 API | 살 약을 아직 정하지 않았을 때 후보 확보 | `symptom`, `item_name`, `form`, `limit`, `exclude_ids` | `BAD_ARGUMENT` · `INVALID_KEY` · `NO_DATA` · `UPSTREAM_ERROR` |
| `get_drug_safety` | 외부 API | 나이 · 임신 · 복용 중인 약과 함께 먹어도 되는지 판단할 때 | `item_id`(필수), `item_name` | `NOT_FOUND` · `NO_DUR_INFO` 등 |
| `search_pharmacies` | 외부 API | 지역을 말했고 약을 살 약국을 알려 줘야 할 때 | `location`(필수), `visit_date`, `radius_m`, `open_at` | `NOT_FOUND` · `AMBIGUOUS` · `NO_DATA` 등 |
| `rag_search` | 로컬 서버 API | 복용법 · 보관법 등 DUR로 확인할 수 없는 문서 내용을 물을 때 | `query`(필수), `k` | `NO_INDEX` 등 |

실패 코드 전체와 처리 방식은 [Tool 정의서](docs/Tool_정의서.md)에 있습니다.

---

## 8. 산출물 문서

| 산출물 | 문서 |
|---|---|
| 요구사항 정의서 | [docs/요구사항_정의서.md](docs/요구사항_정의서.md): 도메인 조건 근거, 시나리오 · Tool · 실행 흐름 설계, 요구사항 표, 기획 검증 결과와 설계 변경 |
| Agent 설계 문서 | [docs/Agent_설계문서.md](docs/Agent_설계문서.md): 실행 단계 · 입출력, 제약 계산식, 재계획 조건, 이벤트 흐름, Memory, LLM 호출 조건 |
| Tool 정의서 | [docs/Tool_정의서.md](docs/Tool_정의서.md): Tool 4종 입출력 · 실패 코드 · 데이터 흐름 · 등록 및 확장 방법 |
| API 명세서 | [docs/API_명세서.md](docs/API_명세서.md): 백엔드 API 11개 경로와 요청 · 응답 |
| 검증 결과 | [docs/verification/](docs/verification/): Tool · 로깅/F3020 · 대표 시나리오 10개 · 필수 요구사항 점검 |

---

## 9. 검증

### 검증 스크립트 (`backend` 폴더에서 실행, 결과는 `docs/verification/`에 저장)

| 스크립트 | 명세서 확인 항목 |
|---|---|
| `python check_tools.py` | 4.1 Tool 목록 · 정상/실패 호출 |
| `python check_llm.py` | 2.7 LLM 연결 · Tool 선택 |
| `python check_logging.py` | 4.3 로깅 분리 · LLM 미사용 · 세션 분리, 4.6 F3020 |
| `python check_api.py http://localhost:8000` | 4.2 ~ 4.5 대화 · 계획 · 로그 API (서버 실행 필요) |
| `python check_scenarios.py` | 4.7 대표 시나리오 10개 |
| `python check_requirements.py` | 4.1 ~ 4.5 · 4.8 필수 확인 항목 일괄 PASS/FAIL 판정 (서버 없이 실행) |

**필수 요구사항 점검 결과** (2026-11-18): PASS 55 · WARN 1 · FAIL 0
WARN 1건은 NF3007 호출 한도 수치 미기록입니다(6장).

### 대표 시나리오 (명세서 4.7)

| # | 경우 | 요청 | 재계획 | Tool 호출 | 시간 | 결과 |
|---|---|---|---|---|---|---|
| S1 | 한 번에 충족 | 30살인데 두통약 필요해. 오늘 오후 3시에 강남구청 근처 약국에서 살게 | 0 | 7 | 16.1s | ✅ |
| S2 | 후속 요청(Memory) | 같은 조건에서 시간만 밤 10시로 바꿔줘 | 1 | 8 | 9.6s | ✅ |
| S3 | 계획 저장 | 1번으로 저장해 줘 | 0 | 0 | 1.8s | ✅ |
| S4 | 재계획 필요 | 7살 아이가 열나는데 일요일 저녁 7시에 도봉산역 근처에서 살 수 있는 시럽 해열제 알려줘 | 2 | 9 | 14.7s | ✅ |
| S5 | 상한 도달 | 일요일 새벽 4시에 도봉산역 근처에서 기침약 사고 싶어. 40살이야 | 3 | 10 | 18.3s | ✅ |
| S6 | Tool 하나 실패 | 35살이야. 오늘 저녁 7시에 zzqq없는동네 근처에서 소화제 사려고 | 0 | 7 | 13.2s | ✅ |
| S7 | 성분 중복 제외 | 타이레놀 먹는 중인데 30살이고 두통약 추천해줘 | 0 | 8 | 11.5s | ✅ |
| S8 | Tool 불필요 | 이 서비스 어떻게 써? | 0 | 0 | 2.6s | ✅ |
| S9 | 되묻기 | 아이가 기침을 해요 | 0 | 0 | 1.5s | ✅ |
| S10 | 사실 조회(RAG) | 어린이부루펜시럽 보관법 알려줘 | 0 | 1 | 6.2s | ✅ |

요청별 최종 응답, 실행 로그 전체, 재계획 사례(S4 · S5)는 [scenarios 검증 기록](docs/verification/scenarios_20261118_1701.md)에 있습니다.

---

## 10. 참고자료

- 공공데이터포털 https://www.data.go.kr/
- 카카오 로컬 API https://developers.kakao.com/docs/latest/ko/local/dev-guide
- LangChain https://python.langchain.com/ · LangGraph https://langchain-ai.github.io/langgraph/
- Chroma https://docs.trychroma.com/ · FastAPI https://fastapi.tiangolo.com/
- SSAFY GMS https://gms.ssafy.io/web/
