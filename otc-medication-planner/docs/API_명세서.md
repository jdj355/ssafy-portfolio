# API 명세서

- Base URL: `http://localhost:8000` (자동 문서: `/docs`, 스키마: `/openapi.json`)
- 형식: JSON (UTF-8). 요청 · 응답 모델은 `backend/api/schemas.py` (Pydantic)
- 오류: 입력 형식 오류 `422`, 대상 없음 `404 {"detail": "..."}`, 서버 오류 `500 {"detail": "서버 처리 중 오류가 났습니다."}` — 스택 · 키는 노출하지 않는다 (NF3002)
- CORS: `http://localhost:5500` (환경변수 `CORS_ORIGINS`)

| 분류 | 메서드 | 경로 | 설명 | 성공 |
|---|---|---|---|---|
| 대화 | POST | `/api/chat` | 메시지 1건을 메인 Agent 로 처리 | 200 |
| 계획 | GET | `/api/plans` | 목록 (`?plan_date=YYYY-MM-DD` 선택) | 200 |
| 계획 | POST | `/api/plans` | 저장 + 겹침 알림 | 201 |
| 계획 | GET | `/api/plans/{plan_id}` | 상세 | 200 |
| 계획 | PUT | `/api/plans/{plan_id}` | 핵심 값 수정 + 겹침 알림 | 200 |
| 계획 | DELETE | `/api/plans/{plan_id}` | 삭제 | 204 |
| 실행 로그 | GET | `/api/logs` | 세션 목록 | 200 |
| 실행 로그 | GET | `/api/logs/{session_id}` | 세션 상세 (실행 순서) + 이상 징후 판정 (`?run_id=` 선택) | 200 |
| 실행 로그 | DELETE | `/api/logs/{session_id}` | 세션 로그 삭제 | 204 |
| 상태 | GET | `/api/status` | 키 설정 여부 · 색인 수 · 로깅 Agent 사용 여부 | 200 |
| 상태 | GET | `/api/tools` | 등록된 Tool 목록 (이름 · 구분 · 설명 · 입력 스키마) | 200 |

> 실행 로그에는 **수정 API 가 없다** (PUT · PATCH → 405). 기록을 고칠 수 있으면 관찰의 의미가 사라지기 때문이다. (F3014)

---

## 1. 대화 — `POST /api/chat`

요청 `ChatIn`
| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `message` | string (1~1000) | ✅ | 사용자 메시지 |
| `session_id` | string | | 없으면 새 세션. 같은 값을 보내면 대화 맥락 유지 |

```json
{"message": "7살 아이가 열나는데 일요일 저녁 7시에 도봉산역 근처에서 살 수 있는 시럽 해열제", "session_id": null}
```

응답 `ChatOut`
| 필드 | 타입 | 설명 |
|---|---|---|
| `session_id`, `run_id` | string | 세션 · 이번 실행 식별자 |
| `answer` | string | 최종 응답 (마크다운, 면책 문구 포함) |
| `intent`, `intent_reason` | string | LLM 의도 판단과 이유 (plan · fact · save · chat · error) |
| `conditions` | object | 누적 조건 (visit_date, visit_time, location, symptom, form, age, pregnant, current_drugs, drug_name …) |
| `changed` | string[] | 이번 메시지로 바뀐 조건 |
| `missing` | string[] | 되물어야 할 조건 (symptom · age · drug_name) |
| `recommendations` | object[] | `{no, item_id, name, form, ingredients, checks[], usage, interval_h, pharmacy{name, distance_m, open, close, latest_arrival}, evidence[]}` |
| `excluded` | object[] | `{name, reasons[]}` 제외한 약과 사유 |
| `pharmacies` | object[] | 판정한 약국 `{…, passed, reason, latest_arrival}` |
| `replan_count`, `replans` | int, object[] | 재계획 횟수, `{count, reasons[]}` |
| `tool_failures` | object[] | `{tool, code, message}` |
| `saved` | object \| null | save 의도일 때 `{plan, overlaps}` |
| `notice` | string \| null | 키 누락 등 화면 안내 |
| `disclaimer` | string | 면책 문구 |
| `duration_ms` | int | 처리 시간 |
| `trace` | object[] | 이번 실행 이벤트 `{seq, ts, type, stage, payload}` (화면의 실행 과정 표시용) |

```jsonc
{"session_id": "s-replan", "run_id": "…", "intent": "plan",
 "conditions": {"visit_date": "2026-11-22", "visit_time": "19:00", "location": "도봉산역 근처", "symptom": "해열", "form": "시럽", "age": 7},
 "replan_count": 2,
 "replans": [{"count": 1, "reasons": ["방문 시각에 열린 약국이 없어 반경을 1000m → 2000m 로 넓힘"]},
             {"count": 2, "reasons": ["방문 시각에 열린 약국이 없어 반경을 2000m → 3000m 로 넓힘"]}],
 "recommendations": [{"no": 1, "name": "맥시부펜시럽(덱시부프로펜)", "checks": ["DUR 연령금기 해당 없음 (7세)", "성분: 덱시부프로펜"],
                      "pharmacy": {"name": "팜코리아약국", "distance_m": 2191, "open": "09:00", "close": "20:00", "latest_arrival": "19:30"}}],
 "tool_failures": [{"tool": "search_pharmacies", "code": "NO_DATA", "message": "…반경 1000m 안에서 약국을 찾지 못했습니다."}],
 "notice": null, "duration_ms": 13870, "trace": [ … ]}
```

## 2. 계획 — `/api/plans`

계획(`PlanOut`) 필드
| 필드 | 타입 | 설명 |
|---|---|---|
| `plan_id` | int | 식별자 |
| `drug_name` | string | 약 (필수) |
| `item_id` | string \| null | 품목기준코드 |
| `ingredients` | string[] | 성분 (겹침 시 같은 성분 판단) |
| `plan_date` | date | 날짜 (필수) |
| `start_time` | "HH:MM" | 약국 방문 · 복용 시작 (필수) |
| `end_time` | "HH:MM" \| null | 복용 종료(다음 복용 가능 시각). 시작보다 이르면 자정 넘김 |
| `pharmacy`, `memo`, `session_id` | string \| null | |
| `created_at`, `updated_at` | datetime | 생성 · 수정 일시 |

### POST `/api/plans` → 201 `PlanSaveOut`
```json
{"drug_name": "챔프시럽(아세트아미노펜)", "ingredients": ["아세트아미노펜"], "plan_date": "2026-11-21", "start_time": "22:00", "end_time": "23:00"}
```
```jsonc
{"plan": {"plan_id": 8, "drug_name": "챔프시럽(아세트아미노펜)", "plan_date": "2026-11-21", "start_time": "22:00", "end_time": "23:00",
          "created_at": "2026-11-18T15:04:23", …},
 "overlaps": [{"plan_id": 7, "drug_name": "어린이타이레놀현탁액(아세트아미노펜)", "start_time": "21:00", "end_time": "01:00",
               "same_ingredients": ["아세트아미노펜"]}]}
```
- 같은 날짜에 시간이 겹치는 계획이 있어도 **저장은 하고** `overlaps` 로 알린다. 성분까지 같으면 `same_ingredients` 에 표시.
- `start_time: "25:00"` 처럼 형식이 틀리면 422.

### PUT `/api/plans/{plan_id}` → 200 `PlanSaveOut`
보낸 필드만 수정 (`PlanUpdate`: drug_name, plan_date, start_time, end_time, pharmacy, memo). 수정 후 겹침을 다시 계산해 돌려준다. 없으면 404.

### GET `/api/plans`, GET `/api/plans/{plan_id}`, DELETE `/api/plans/{plan_id}`
목록(날짜 · 시작 시각 순), 상세, 삭제(204). 없으면 404 `{"detail": "그런 복약 계획이 없습니다."}`.

> 대화에서 "1번 저장해 줘"라고 하면 메인 Agent 가 Tool 없이 같은 저장소 함수로 저장한다 (`ChatOut.saved`).

## 3. 실행 로그 — `/api/logs`

### GET `/api/logs` → `SessionSummary[]`
```json
[{"session_id": "s-main", "runs": 3, "events": 61, "started_at": "2026-11-18T16:14:02.120", "last_at": "2026-11-18T16:14:25.004"}]
```

### GET `/api/logs/{session_id}` → `SessionLog`
| 필드 | 설명 |
|---|---|
| `events` | `{id, session_id, run_id, seq, ts, type, stage, payload}` 저장 순서(= 발생 순서) |
| `verdicts` | 실행별 이상 징후 판정 `{run_id, status(normal · anomaly · undecidable), warnings[{rule, detail}], judged_at, diagnosis, diagnosis_ok}` — `diagnosis` 는 이상 판정에만 붙는 LLM 진단 (판정과 별도) |

### DELETE `/api/logs/{session_id}` → 204
세션의 이벤트 · 판정 · 진단을 함께 삭제. 없으면 404.

## 4. 상태 · Tool

### GET `/api/status`
```json
{"keys": {"GMS_KEY": true, "DATA_GO_KR_KEY": true, "KAKAO_REST_KEY": true}, "rag_index_count": 200, "logging_agent": true, "disclaimer": "…"}
```
키 **값**은 내보내지 않고 설정 여부만 준다. 화면은 이 값으로 키 누락 안내를 띄운다.

### GET `/api/tools`
`[{name, kind(external · local), description, parameters(JSON Schema), source}]` — Tool 정의서와 대조용.
