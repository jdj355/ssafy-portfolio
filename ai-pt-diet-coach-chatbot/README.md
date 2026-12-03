# 💪 AI PT 식단 코치 (ChatBot PJT 6회차)

> 사용자의 운동 목표(다이어트·벌크업·체중 유지)와 신체 정보를 바탕으로,
> 영양 가이드 문서를 근거(RAG)로 식단을 추천하는 AI PT 챗봇

- 팀: 서울 17반 김태현, 전동재
- 프론트엔드: HTML, CSS, JavaScript (fetch, async/await)
- 서버: FastAPI + GMS(OpenAI) + ChromaDB
- LLM: `gpt-5.4-mini` / 임베딩: `text-embedding-3-large`

---

## 1. 실행 방법

### 1) 서버 준비
```bash
cd servers
python -m venv .venv
source .venv/Scripts/activate      # Windows Git Bash  (PowerShell: .venv\Scripts\Activate.ps1)
pip install -r requirements.txt
```

### 2) GMS 키 설정
`servers/.env.example`을 복사해 `servers/.env`를 만들고 키를 넣습니다.
```bash
copy .env.example .env             # Mac: cp .env.example .env
```
```
GMS_KEY=발급받은_GMS_키
```
> `.env`는 `.gitignore`에 포함되어 있어 Git에 올라가지 않습니다. `.env.example`에는 키를 넣지 마세요.

### 3) 서버 실행
```bash
python main.py
```
아래 로그가 나오면 성공입니다. API 문서: http://localhost:8000/docs
```
LLM: gpt-5.4-mini / 임베딩: text-embedding-3-large
  [성공] 목표별_식단_가이드.md (15개 청크)
  [성공] 성인_권장섭취량_운동지침.md (8개 청크)
  [성공] 주요식품_영양성분.md (14개 청크)
준비 완료! (총 37개 청크)
```

### 4) 화면 실행
VS Code에서 `front/index.html`을 **Live Server**로 엽니다.

---

## 2. 폴더 구조

```
ChatBot_PT/
├── README.md
├── docs/
│   └── 고찰보고서.md              # RAG 실험 결과와 고찰
├── front/
│   ├── index.html                 # 화면 뼈대 (내 정보 패널, 채팅창, 추천 질문, 업로드)
│   ├── style.css                  # 화면 스타일
│   ├── script_v4.js               # 최종 동작 (RAG 채팅 + 업로드 + 내 정보 + 추천 질문)  ← index.html에서 사용
│   └── script.js, script_v1~v3.js # 단계별 학습 코드 (Step 0~3)
└── servers/
    ├── main.py                    # FastAPI 서버 (채팅, 검색, RAG, 업로드 API)
    ├── document_utils.py          # 파일 읽기(txt/md/pdf) + 청크 나누기
    ├── requirements.txt
    ├── .env.example               # 환경변수 템플릿 (키 없음)
    └── data/                      # RAG가 참고하는 문서
        ├── 목표별_식단_가이드.md
        ├── 주요식품_영양성분.md
        └── 성인_권장섭취량_운동지침.md
```

---

## 3. 주요 기능

### 요구사항 구현 현황

| 번호 | 기능 | 구현 내용 |
|---|---|---|
| F601 | 생성형 AI 챗봇 | 질문을 서버로 보내 GPT 답변을 받아 출력, 네트워크·서버 오류 시 빨간 말풍선으로 안내 |
| F602 | 채팅 UI | 사용자(오른쪽)/AI(왼쪽) 말풍선 구분, 전송 버튼·Enter 입력, 로딩 표시, 답변 대기 중 중복 전송 방지 |
| F603 | fetch 통신 | `fetch` + `async/await`, JSON 요청·응답, `parseResponse()`로 오류 응답 처리 |
| F604 | 문서 업로드 | `.txt` `.md` `.pdf` 업로드(FormData), `servers/data`에 저장 후 즉시 학습, 학습된 문서 목록 표시 |
| F605 | 벡터 검색 | 문서를 제목 단위 청크(최대 250자)로 나눠 임베딩 → ChromaDB 저장, 질문 벡터와 코사인 유사도 검색 |
| F606 | RAG 응답 | 유사도 0.22 이상 청크만 GPT에 근거로 전달, `[문서 참고]` / `[일반 지식 (문서 없음)]` 배지와 출처 표시 |
| F607 | 고찰 보고서 | [docs/고찰보고서.md](docs/고찰보고서.md) |

### 추가 기능 (PT 코치 콘셉트)

| 기능 | 설명 |
|---|---|
| 운동 목표 선택 | 🔥다이어트 / 🏋️벌크업 / ⚖️유지 버튼 (다시 누르면 해제) |
| 내 정보 입력 | 체중(kg), 성별을 입력하면 질문과 함께 `profile`로 전송, 내 말풍선 아래에 표시 |
| 추천 질문 | "하루 식단 짜줘" 등 버튼 클릭 한 번으로 질문 |
| 검색/답변 분리 | 문서 **검색은 질문만**, GPT **답변에는 내 정보까지** 사용 (`with_profile()`) |
| PT 프롬프트 | 수치는 문서 값 사용, 문서에 없으면 "일반 지식"임을 명시, 진단·치료는 전문가 상담 권유 |

### API

| Method | 주소 | 설명 |
|---|---|---|
| POST | `/chat` | 일반 채팅 (문서 없이 GPT만) |
| POST | `/search` | 문서 검색만 (GPT 없이 유사도 상위 청크) |
| POST | `/integrated-chat` | RAG 채팅 (검색 + GPT 답변) |
| POST | `/upload` | 문서 업로드 (form-data, 필드명 `file`) |
| GET | `/documents` | 학습된 문서 목록 |

요청 예시 (`/integrated-chat`)
```json
{ "message": "하루 식단 짜줘", "profile": "목표: 벌크업, 체중: 70kg, 성별: 남성" }
```
응답 예시
```json
{
  "answer": "벌크업 목표라면 ... 아침 백미밥 200g, 계란 3개, 우유 200ml ...",
  "source": "목표별_식단_가이드.md, 주요식품_영양성분.md",
  "rag_used": true,
  "references": [{ "source": "목표별_식단_가이드.md", "similarity": 0.5072 }]
}
```

---

## 4. 동작 흐름

```
[화면] 목표·체중·성별 선택 + 질문 입력
   │  fetch POST /integrated-chat  {message, profile}
   ▼
[FastAPI] ① message만 임베딩 → ChromaDB에서 비슷한 청크 5개 검색
          ② 유사도 0.22 이상인 청크만 고르기
          ③ [내 정보] + 질문 + [참고 문서]를 GPT에게 전달 (GMS 경유)
   ▼
[화면] 답변 + [문서 참고]/[일반 지식] 배지 + 출처 표시
```

---

## 5. 실행 화면

| 화면 | 캡처 |
|---|---|
| 벌크업 식단 추천 ([문서 참고]) | ![](docs/images/01_bulk.png) |
| 문서 밖 질문 ([일반 지식]) | ![](docs/images/02_general.png) |
| 문서 업로드 · 문서 목록 | ![](docs/images/03_upload.png) |
| 업로드 전/후 비교 | ![](docs/images/04_before_after.png) |
| 오류 안내 (서버 꺼짐) | ![](docs/images/05_error.png) |

---

## 6. 참고 자료
- 보건복지부·한국영양학회, 「2020 한국인 영양소 섭취기준」
- 보건복지부·한국건강증진개발원, 「한국인을 위한 신체활동 지침서」
- USDA FoodData Central (식품 영양성분 근사값), 식품의약품안전처 식품영양성분 데이터베이스
- FastAPI, OpenAI, ChromaDB 공식 문서

> 본 챗봇의 식단 정보는 학습용 참고 자료이며, 질환이 있는 경우 의사·영양사와 상담해야 합니다.
