# Agent 설계 문서 — 일반의약품 복약 플래너

## 1. 전체 구조

```
 [프론트엔드]  대화 · 계획 관리 · 실행 로그 화면  (frontend/, Vanilla JS)
      │ HTTP (JSON)
 [백엔드 FastAPI]  /api/chat  /api/plans  /api/logs  /api/status  /api/tools
      │
      ├─ 메인 Agent (LangGraph)  agents/graph.py
      │     analyze → plan → execute → judge → replan … → respond
      │     │  Tool 호출                     │ 이벤트 발행 (Emitter → events/bus.py)
      │     ▼                                 ▼
      │  Tool 레지스트리 tools/registry.py   EventBus ──구독──► 로깅 서브 Agent  agents/logging_agent.py
      │   ├ search_drugs      (외부: e약은요)                       ├ 이벤트 저장 (LLM 없음)
      │   ├ get_drug_safety   (외부: DUR)                           ├ 이상 징후 규칙 판정 (LLM 없음, F3020)
      │   ├ search_pharmacies (외부: 약국 + 카카오)                  └ 이상 실행만 LLM 진단
      │   └ rag_search        (로컬: 2회차 Vector DB, F3022)
      │
      └─ 저장소 store/db.py (SQLite)  plans · run_events · run_verdicts · run_diagnoses
```

| 모듈 | 책임 |
|---|---|
| `agents/graph.py` | 메인 Agent 실행 루프 (상태 · 노드 · 분기) |
| `agents/judge.py` | 제약 적합성 계산 (규칙, LLM 없음) |
| `agents/memory.py` | 대화 맥락 (세션별) |
| `agents/prompts.py`, `agents/llm.py` | 프롬프트, GMS 호출 (오류 원문 숨김) |
| `events/bus.py` | 이벤트 발행 · 구독 (발행자는 구독자를 모름) |
| `agents/logging_agent.py` | 로깅 서브 Agent |
| `tools/` | Tool 명세 · 구현 |
| `store/db.py` | 계획 · 실행 로그 저장소 |

## 2. 메인 Agent 실행 단계와 입출력

LangGraph 그래프 (`GRAPH.get_graph().draw_mermaid()` 출력):

```mermaid
graph TD;
  __start__ --> analyze;
  analyze -.-> plan;    analyze -.-> respond;
  plan -.-> execute;    plan -.-> respond;
  execute -.-> judge;   execute -.-> respond;
  judge -.-> replan;    judge -.-> respond;
  replan -.-> execute;  replan -.-> respond;
  respond --> __end__;
```

| 단계 | 입력 | 하는 일 | 출력(상태에 기록) | LLM |
|---|---|---|---|---|
| **analyze** (F3005) | 메시지, Memory 요약 | 의도 분류(plan/fact/save/chat)와 이유, 조건 추출. 날짜(요일 · 오늘/내일)는 규칙으로 계산. 부족한 조건(증상, 아이 나이, 제품명) 판정. 로깅 Agent 의 직전 판정 참조 | `intent`, `intent_reason`, `conditions`, `changed`, `missing` | ✅ 1회 |
| **plan** (F3006) | conditions | plan 의도: 규칙으로 Tool 순서 구성 (지금 먹는 약 → 후보 조회 → DUR → 지역이 있으면 약국). fact 의도: 모델이 Tool 선택 | `steps[{tool, args, purpose}]` | fact 만 ✅ |
| **execute** (F3007) | steps | 순서대로 Tool 호출. 앞 Tool 결과(item_id)를 다음 입력으로. 후보 DUR 은 동시 호출. 실패는 기록하고 진행. 이미 조회한 약은 재사용 | `results{tool: [...]}`, `candidates`, `safety{item_id: data}`, `pharmacy`, `tool_failures` | ❌ |
| **judge** (F3008) | 결과 + 제약 | 약별 · 약국별 통과/제외와 사유 계산 | `judged_drugs`, `judged_pharmacies`, `satisfied` | ❌ |
| **replan** (F3009) | 미충족 사유 | 대안 단계 구성 (아래 4절) | 새 `steps`, `replan_count`, `replans` | ❌ |
| **respond** (F3011) | 판정 결과 | 판정 결과만 근거로 답변 생성 + 면책 문구. save 는 서버가 직접 저장 | `answer`, `recommendations`, `saved`, `notice` | ✅ 1회 (save 제외) |

분기 규칙
- analyze → respond: 치명적 오류(키 없음), 부족한 조건(되묻기), chat · save 의도 → **계획 단계를 건너뜀**
- execute → respond: fact 의도, 또는 plan 의도에서 치명적 실패
- judge → respond: 충족, 치명적 실패, 재계획 상한 도달 / judge → replan: 그 밖의 미충족
- replan → respond: 더 넓힐 대안이 없음

## 3. 제약 판단 계산식 (F3008)

| 대상 | 계산 | 근거 Tool |
|---|---|---|
| 연령 | DUR 특정연령대금기 "N세 미만" 이고 나이 < N → 제외. 용법에 "만 N세 이상"만 있고 나이 < N → 제외 | get_drug_safety, search_drugs |
| 임부 | 임신 중 && 임부금기 등록 → 제외 | get_drug_safety |
| 지금 먹는 약 | 성분 교집합 ≠ ∅ → 성분 중복 제외 / 병용금기 성분과 겹침 → 제외 / 성분 미상 → 판단하지 않고 제외 / 허가 문서에 복용 중 성분이 나옴 → 제외 | get_drug_safety, search_drugs |
| 약국 | `open ≤ 방문 시각` 이고 `방문 시각 + 30분 ≤ close` (자정 넘김 처리) | search_pharmacies |
| 역산 | 재고 · 혼잡은 API 로 알 수 없음 → 지어내지 않고 **늦어도 `close − 30분`까지 도착** 제시 | search_pharmacies |

확인할 수 없는 값(DUR 조회 실패, 운영시간 미등록)은 '안전' · '영업 중'으로 채우지 않고 **판단하지 않은 채 제외**하며 사유를 표시한다.

## 4. 계획 수립과 재계획 판단 조건

**재계획 하는 경우** — 충족하는 결과가 없을 때만
1. 통과한 약이 0개 → 이미 받은 후보 목록의 다음 5개 확인(재조회 없음) → 그것도 없으면 효능을 넓혀 재조회(해열 → 진통 등)
2. 지역이 있는데 방문 시각에 연 약국이 0곳 → 반경 1km → 2km → 3km → 5km

**재계획 하지 않는 경우**
- `INVALID_KEY` 등 치명적 실패: 다시 해도 같음 → 바로 설정 안내
- 약국 Tool 이 `NOT_FOUND` · `AMBIGUOUS`: 반경을 넓혀도 같음 → 약 추천은 하고 위치를 되묻기
- 상한 `MAX_REPLAN = 3` 도달 → 멈추고 무엇을 몇 번 바꿨는지 밝힌 뒤 조건 조정을 되묻기 (NF3004)

**재사용**: DUR 결과는 `safety[item_id]`에 보관해 재계획 때 다시 부르지 않는다(`decision: reuse` 이벤트). 약국 목록은 (시도, 시군구, 요일) 단위로 캐시해 반경만 바꿔 다시 거른다.

## 5. 메인 Agent 와 로깅 Agent 의 관계 · 이벤트 흐름

```
메인 Agent ──emit()──► Emitter(session_id, run_id, seq) ──► EventBus.publish ──► [구독자 0..n]
                           └─ trace (이번 응답의 화면 표시용)                     └─ LoggingAgent.on_event → SQLite
```

- 발행자는 구독자를 모른다. 구독자가 없거나 예외를 내도 발행은 계속된다. → `LOGGING_ENABLED=0` 으로 로깅 Agent 없이 실행해도 정상 응답 (`check_logging.py` 1번)
- 이벤트 형식: `{session_id, run_id, seq, ts, type, stage, payload}`

| type | 언제 | payload |
|---|---|---|
| `run_start` / `run_end` | 실행 시작 · 끝 | message / duration_ms, intent, replan_count |
| `stage_start` / `stage_end` | 단계 진입 · 종료 | duration_ms, 단계 요약 (analyze 종료에 **의도 · 이유 · 추출 조건**) |
| `tool_call` / `tool_result` | Tool 호출 · 응답 | tool, args, purpose / ok, code, message, **duration_ms**, summary |
| `decision` | 흐름을 바꾸는 판단 | kind(intent · plan · constraint · reuse · replan_stop · drop_tool · skip_pharmacy_replan · save · prior_verdict), reason, **llm(true/false)** |
| `replan` | 재계획 | count, reasons, steps |
| `error` | 단계 예외 | 오류 종류만 (상세 숨김) |

**로깅 Agent (F3013, F3020)**
- 받는 즉시 세션 단위로 발생 순서대로 덧붙여 저장. 저장 실패해도 대화는 계속.
- 수집 · 저장 · 판정에는 LLM 을 쓰지 않음. 원본 이벤트를 요약으로 대신하지 않음.
- `run_end` 를 받으면 그 실행을 규칙으로 판정:

| 규칙 | 조건 |
|---|---|
| repeated_call | 같은 Tool · 같은 입력이 2회 이상 |
| excessive_replan | `replan` 이벤트 수 ≥ MAX_REPLAN |
| unplanned_call | `decision: plan` 의 steps 에 없던 Tool 호출 |
| no_evidence → **판정 불가** | 실행에 계획 이벤트가 없음 (chat · 되묻기 등) — '이상 없음'으로 두지 않음 |

- 이상(anomaly)으로 판정된 실행에만 LLM 이 실행 기록을 읽고 3문장 이내로 원인(어느 단계 문제인지, 무엇을 고칠지)을 진단 → `run_diagnoses` 에 판정과 따로 저장. 진단 실패해도 판정 · 로그는 남음.
- 메인 Agent 는 analyze 단계에서 `db.last_verdict(session_id)` 로 직전 판정을 참조하고, 이상이면 `decision: prior_verdict` 이벤트를 남긴다.

## 6. 대화 맥락 (Memory, F3010)

| 보관 | 보관하지 않음 |
|---|---|
| 누적 조건 (날짜 · 시각 · 지역 · 증상 · 제형 · 나이 · 임신 · 지금 먹는 약) | Tool 원본 응답 |
| 직전 추천 요약 (번호 · 제품명 · item_id · 성분 · 복용 간격 · 약국 이름) | DUR 전체 목록, 약국 전체 목록 |
| 최근 3턴 (질문 200자 · 답 300자) | |

갱신: analyze 가 **이번 메시지에 나온 조건만** 뽑고(`null` 은 무시) 누적 조건에 덮어쓴다. 바뀐 키는 `changed` 로 응답 · 이벤트에 남는다.
예) "같은 조건에서 시간만 밤 10시로" → `changed = ["visit_time"]`, 나이 · 증상 · 지역 유지 (시나리오 S2).

## 7. LLM 을 부르는 조건 · 부르지 않는 조건

| 주체 | 부름 | 부르지 않음 |
|---|---|---|
| 메인 analyze | 매 요청 의도 분류 · 조건 추출 1회 | 날짜 계산(규칙), 부족한 조건 판정(규칙) |
| 메인 plan | fact 의도에서 Tool 선택 | plan 의도 (조건으로 순서가 정해짐) |
| 메인 judge · replan | — | 항상 규칙 |
| 메인 respond | 판정 결과를 문장으로 (실패 시 규칙 템플릿) | 저장 · 되묻기 · 키 없음 안내 |
| 로깅 Agent | 이상 판정 실행의 원인 진단만 | 수집 · 저장 · 판정, 정상 · 판정 불가 실행 |

## 8. 안정성 · 보안

- Tool 은 예외를 던지지 않고 `ok=false` 로 돌려준다. 단계 예외는 `error` 이벤트 후 응답으로 이어진다. (NF3003)
- 키는 `.env` 에서만 읽고, 오류 메시지 · 화면 · 이벤트에 키가 든 URL 이나 스택을 넣지 않는다. FastAPI 전역 예외 처리기가 상세를 숨긴다. (NF3001, NF3002)
- 건강 도메인: 최종 응답 끝과 화면 상단에 면책 문구 고정. (F3011)
