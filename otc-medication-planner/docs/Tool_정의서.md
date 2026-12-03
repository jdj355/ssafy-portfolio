# Tool 정의서

## 1. 공통 약속 (F3001) — `backend/tools/base.py`

```jsonc
// 성공
{"ok": true,  "data": { ... }}
// 실패
{"ok": false, "error": {"code": "NO_DATA", "message": "사람이 읽을 사유"}}
```

- 예외를 밖으로 던지지 않는다. `Tool.run()` 이 `TypeError` → `BAD_ARGUMENT`, 그 밖의 예외 → `UPSTREAM_ERROR` 로 바꾼다.
- 응답 원본을 통째로 넘기지 않고 판단에 쓸 값만 뽑는다.
- 비어 있는 값은 `""` · `0` 으로 채우지 않고 `null` 로 둔다.
- 오류 원문(키가 든 URL)은 메시지에 넣지 않는다.

| 코드 | 뜻 | Agent 처리 |
|---|---|---|
| `BAD_ARGUMENT` | 입력 규격 위반 | 기록 후 진행 |
| `INVALID_KEY` | 키 없음 · 틀림 · **활용신청 안 됨**(공공데이터 `SERVICE_KEY_IS_NOT_REGISTERED`) | 치명적 실패 → 재계획 없이 설정 안내 |
| `NOT_FOUND` | 대상 없음 (위치 · 품목코드) | 약국이면 재계획 대신 위치 되묻기 |
| `NO_DATA` | 조회 성공, 결과 없음 | 재계획 대상 |
| `NO_DUR_INFO` | DUR 5종을 하나도 확인 못 함 | 그 약은 판단하지 않고 제외 |
| `AMBIGUOUS` | 같은 이름 장소가 여러 시군구에 있음 | 되묻기 |
| `NO_INDEX` | RAG 색인 없음 | "아직 색인을 만들지 않았다" |
| `UPSTREAM_ERROR` | 외부 API 무응답 · 5xx · 형식 오류 | 기록 후 진행 |

## 2. Tool 목록

| 이름 | 구분 | 요구사항 | 출처 |
|---|---|---|---|
| `search_drugs` | 외부 API 툴 | F3002 후보 조회 | 식약처 의약품개요정보(e약은요) |
| `get_drug_safety` | 외부 API 툴 | F3003 상세정보 | 식약처 DUR 품목정보 (03) |
| `search_pharmacies` | 외부 API 툴 | F3004 보조 정보 | 국립중앙의료원 전국 약국 정보 + 카카오 로컬 |
| `rag_search` | 로컬 서버 API 툴 | F3022 (심화) | 2회차 Vector DB `drug_meta` |

모델에게는 이름 · 설명 · 입력 스키마만 넘긴다 (`registry.llm_schemas()`). 설명에는 기능이 아니라 **언제 부르는지**를 적었다.
모델 판단이 필요 없는 작업(계획 저장, 겹침 확인, 제약 계산)은 Tool 로 두지 않고 서버 · 실행 흐름이 직접 한다.

---

### 2.1 `search_drugs` — 후보 조회 (F3002)

> 사용자가 어떤 약을 살지 아직 정하지 않았을 때, 증상이나 효능으로 일반의약품 후보 목록과 품목기준코드(item_id)를 얻으려고 부른다.

| 입력 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `symptom` | string | symptom · item_name 중 하나 | 증상 · 효능 한 단어 (해열, 기침 …) |
| `item_name` | string | ″ | 제품명으로 찾을 때 (지금 먹는 약, 사실 질문) |
| `form` | string | | 시럽 · 정제 · 캡슐 … |
| `limit` | integer | | 기본 **10**, 1~50 |
| `exclude_ids` | string[] | | 이미 본 후보 제외 (재계획용) |

출력 `data`
```jsonc
{
  "requested": {"symptom": "열", "item_name": null, "form": null},
  "queried":   {"efficacy_keyword": "해열", "form": null},   // 요청 ≠ 조회 기준
  "total": 23,
  "items": [{"item_id": "200608160", "name": "맥시부펜시럽(덱시부프로펜)", "company": "한미약품(주)",
             "form": "시럽", "efficacy": "...", "usage": "...", "warning": "...", "interaction": "..."}],
  "notes": ["'열'은 허가 문구에 쓰이는 '해열'(으)로 바꿔 조회했습니다."],
  "source": "식약처 의약품개요정보(e약은요)"
}
```
- **정렬**: e약은요의 응답 순서는 관련도와 무관하므로, ① 효능 문장에서 증상 단어가 앞에 나올수록 위로, ② 비타민 · 영양 보급 · 육체피로처럼 보조 효능인 약은 맨 뒤로, ③ 종합감기약은 감기 증상이 아니면 뒤로, ④ 같은 성분 · 같은 효능 문장의 약은 하나만 앞에 두고 나머지는 뒤로 보낸다 (증상만 말해도 서로 다른 약이 추천되도록).
- **기본값**: limit 생략 시 10. 효능 별칭(열 → 해열, 코감기 → 콧물 …)으로 바꿔 조회하면 `notes` 에 밝힌다.
- 원하는 제형이 하나도 없으면 제형 조건 없이 돌려주고 `notes` 에 밝힌다.
- 다음 Tool 로 넘기는 값: `items[].item_id`, `items[].name` → `get_drug_safety`.
- 실패: 입력 둘 다 없음 `BAD_ARGUMENT`, 결과 없음 `NO_DATA`, 키 없음 `INVALID_KEY`.

### 2.2 `get_drug_safety` — 상세정보 (F3003)

> 후보 약을 나이 · 임신 · 지금 먹는 약과 함께 먹어도 되는지 판단해야 할 때, item_id 로 DUR 과 성분을 조회한다. 약마다 한 번씩 부른다.

| 입력 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `item_id` | string | ✅ | 숫자 품목기준코드 |
| `item_name` | string | | 제품명 (괄호 속 성분 추출) |

내부적으로 DUR 5종을 **동시에** 조회한다 (각 20초 대기, 1회 재시도).

| 필드 | DUR 오퍼레이션 |
|---|---|
| `age_taboo` | getSpcifyAgrdeTabooInfoList03 (특정연령대금기) → `[{under_years, inclusive, text}]` |
| `pregnancy_taboo` | getPwnmTabooInfoList03 (임부금기) |
| `combination_taboo` | getUsjntTabooInfoList03 (병용금기) → `[{with_item, with_ingredient, reason}]` |
| `efficacy_group` | getEfcyDplctInfoList03 (효능군중복) |
| `dose_caution` | getCpctyAtentInfoList03 (용량주의) |

출력 `data` (맥시부펜시럽 실제 응답 요약)
```jsonc
{"item_id": "200608160", "item_name": "맥시부펜시럽(덱시부프로펜)", "ingredients": ["덱시부프로펜"],
 "age_taboo": [], "pregnancy_taboo": ["임부에 대한 안전성 미확립. ..."],
 "combination_taboo": [{"with_item": "케토라신정(케토롤락트로메타민)", "with_ingredient": "케토롤락트로메타민",
                        "reason": "중증의 위장관계 이상반응"}, ...],
 "efficacy_group": [], "dose_caution": [], "unknown_fields": [], "source": "식약처 DUR 품목정보"}
```
- `[]` = 해당 금기가 **등록되지 않음**, `null` = **조회 실패로 판단하지 않음** (`unknown_fields` 에 이름).
- DUR 이 모두 `[]` 이면 '금기 없음'과 '없는 약'을 구분할 수 없으므로 e약은요로 품목 존재를 확인하고, 없으면 `NOT_FOUND`.
- 성분은 제품명 괄호 + DUR `INGR_KOR_NAME`. 둘 다 없으면 `ingredients: []` (judge 가 '성분 미상'으로 처리).
- 5종 모두 실패 → `NO_DUR_INFO`. 성공 결과는 6시간 메모리 캐시 (`cached: true`).

### 2.3 `search_pharmacies` — 보조 정보 (F3004)

> 사용자가 지역이나 장소를 말했고 약을 살 약국을 함께 알려 줘야 할 때, 근처 약국의 이름 · 주소 · 거리와 방문 요일의 운영시간을 조회한다. 약국별 재고는 알려 주지 않는다.

| 입력 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `location` | string | ✅ | 역 · 장소 · 지역 이름 ("근처/부근/앞"은 떼고 검색) |
| `visit_date` | string | | YYYY-MM-DD, 기본 **오늘** (응답 notes 에 밝힘) |
| `radius_m` | integer | | 기본 1000, 100~10000 |
| `open_at` | string | | HH:MM. 주면 그 시각에 영업 중인 약국만 |

처리: ① 카카오 키워드 검색 → 좌표 · 시도 · 시군구 ② 국립중앙의료원 `getParmacyListInfoInqire(Q0=시도, Q1=시군구, QT=요일)` ③ 좌표 거리 계산 → 반경 필터 → (open_at 필터) → 가까운 순 최대 50곳.
(시도, 시군구, 요일) 목록은 캐시해 재계획 때 반경만 바꿔 다시 거른다.

출력 `data`
```jsonc
{"location": {"place": "역삼역 2호선", "address": "서울 강남구 역삼동 804", "lat": 37.5007, "lon": 127.0365,
              "sido": "서울특별시", "sigungu": "강남구"},
 "visit_date": "2026-11-21", "weekday": "토", "radius_m": 1000, "in_radius": 73, "open_at": null, "total": 73,
 "pharmacies": [{"pharmacy_id": "C1109798", "name": "365역삼역약국", "address": "...", "tel": "...",
                 "distance_m": 13, "open": "10:00", "close": "19:00", "map_url": "https://map.kakao.com/link/map/..."}],
 "notes": ["공휴일 여부는 확인하지 않고 요일 운영시간으로 봤습니다.", "강남구 안의 약국만 봅니다. ..."],
 "source": "국립중앙의료원 전국 약국 정보 · 카카오 로컬"}
```
- 그 요일 운영시간이 비어 있으면 `open/close: null` (휴무 또는 미등록, 판단하지 않음).
- 약과 약국을 임의로 묶지 않는다 (재고 정보 없음).
- 실패: 반경 안 0곳 `NO_DATA`, 위치 못 찾음 `NOT_FOUND`, 같은 이름 여러 시군구 `AMBIGUOUS`, 날짜 · 시각 형식 `BAD_ARGUMENT`, 키 없음 `INVALID_KEY`.

### 2.4 `rag_search` — RAG 검색 (F3022, 로컬 서버 API 툴)

> 특정 약의 복용법 · 보관법 · 부작용 · 효능 설명처럼 DUR 로 확인할 수 없는 허가 문서 내용을 물었을 때, 서비스가 가진 의약품 문서 색인(2회차 Vector DB)을 검색한다.

| 입력 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `query` | string | ✅ | 제품명 + 궁금한 점 |
| `k` | integer | | 기본 4, 1~10 |

출력 `data`: `{"query", "documents": [{"title", "item_id", "url", "score", "text", "source"}], "source"}`
- 색인: 2회차 `drugs.json` 200건, 약 1건 = 1청크, ID = 품목기준코드 (`python build_index.py`, 재실행해도 중복 없음).
- 실패: 색인 없음 `NO_INDEX`, 결과 없음 `NO_DATA`, GMS 키 없음 `INVALID_KEY`.

## 3. Tool 사이 데이터 흐름

```
요청 분석 ─ symptom, form ──────────► search_drugs ─ items[].item_id, name ─► get_drug_safety (후보마다, 동시)
          ─ current_drugs ─► search_drugs(item_name, limit=1) ─► get_drug_safety ─► 지금 먹는 약 성분
          ─ location, visit_date, visit_time ─► search_pharmacies(open_at=visit_time, radius_m=1000→…)
          ─ (fact) drug_name + 질문 ─► rag_search / get_drug_safety
```

## 4. 등록 · 확장 방법

1. `backend/tools/새파일.py` 에 함수를 만든다. 성공은 `ok(data)`, 실패는 `fail(code, message)` 로만 돌려준다.
2. `backend/tools/registry.py` 의 `TOOLS` 목록에 `Tool(name, description, parameters, func, kind, source)` 를 더한다.
   - `description` 은 "언제 부르는지"로 쓴다. `kind` 는 `external` / `local`.
3. 메인 Agent 계획(plan 노드)에서 쓰려면 단계에 `{"tool": 이름, "args": {...}}` 를 넣는다. fact 의도는 모델이 스키마를 보고 고른다.
4. `python check_tools.py` 로 목록과 정상 · 실패 호출을 확인한다.

## 5. 확인 결과

`docs/verification/tools_*.md` (실제 API, 2026-11-18): 정상 · 기본값 · 요청≠조회 기준 · 이어받기 · 빈 입력 · 결과 없음 · 위치 없음 · 날짜 형식 · 키 없음을 모두 실패 형식대로 확인했다.
