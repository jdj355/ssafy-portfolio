# 필수 요구사항 점검 (2026-11-18 17:29)

`backend/check_requirements.py` 실행 결과 — PASS 55 · WARN 1 · FAIL 0

| 절 | 요구사항 | 확인 내용 | 결과 | 근거 |
|---|---|---|---|---|
| 4.1 | F3001 | 등록 Tool 목록 · 설명 · 입력 스키마 출력 | ✅ PASS | [('search_drugs', 'external'), ('get_drug_safety', 'external'), ('search_pharmacies', 'external'), ('rag_search', 'local')] |
| 4.1 | F3001 | 외부 API 툴 / 로컬 서버 API 툴 구분 | ✅ PASS |  |
| 4.1 | F3001 | search_drugs 잘못된 입력 → 예외 없이 실패 형식 | ✅ PASS | ['BAD_ARGUMENT', 'NO_DATA', 'BAD_ARGUMENT'] |
| 4.1 | F3001 | get_drug_safety 잘못된 입력 → 예외 없이 실패 형식 | ✅ PASS | ['BAD_ARGUMENT', 'NOT_FOUND', 'BAD_ARGUMENT'] |
| 4.1 | F3001 | search_pharmacies 잘못된 입력 → 예외 없이 실패 형식 | ✅ PASS | ['BAD_ARGUMENT', 'NOT_FOUND', 'BAD_ARGUMENT', 'BAD_ARGUMENT'] |
| 4.1 | F3001 | rag_search 잘못된 입력 → 예외 없이 실패 형식 | ✅ PASS | ['BAD_ARGUMENT', 'BAD_ARGUMENT'] |
| 4.1 | F3001 | API 키 없음 → INVALID_KEY 실패 형식 | ✅ PASS | {'search_drugs': 'INVALID_KEY', 'get_drug_safety': 'INVALID_KEY', 'search_pharmacies': 'INVALID_KEY', 'rag_search': 'INVALID_KEY'} |
| 4.1 | F3002 | 정상 호출 → 후보 목록 + item_id | ✅ PASS | [('201005606', '키즈부펜시럽(덱시부프로펜)'), ('201005800', '코코페디시럽(덱시부프로펜)'), ('201903568', '독립덱시부펜시럽(덱시부프로펜)')] |
| 4.1 | F3002 | 기준 미지정 시 기본값(limit=10) 적용 | ✅ PASS | 10 |
| 4.1 | F3002 | 요청 기준 ≠ 조회 기준이면 응답에 밝힘 | ✅ PASS | ["'열'은 허가 문구에 쓰이는 '해열'(으)로 바꿔 조회했습니다."] |
| 4.1 | F3003 | 후보 Tool 의 식별자 → 상세정보 Tool 로 이어짐 | ✅ PASS | {'item_id': '201005606', 'ingredients': ['덱시부프로펜']} |
| 4.1 | F3003 | 판단 속성은 목록 또는 null(확인 못 함) — 임의 값으로 채우지 않음 | ✅ PASS |  |
| 4.1 | F3003 | 없는 품목 → '금기 없음'으로 채우지 않고 NOT_FOUND | ✅ PASS |  |
| 4.1 | F3004 | 보조 정보: 이름 · 주소 · 링크 반환 | ✅ PASS | 365역삼역약국 |
| 4.1 | F3004 | 날짜 미지정 시 기본값(오늘) 적용 + 밝힘 | ✅ PASS | 방문 날짜가 없어 오늘(2026-11-18)로 조회했습니다. |
| 4.1 | F3004 | 운영시간이 없으면 null ("" · 00:00 으로 채우지 않음) | ✅ PASS |  |
| 4.1 | F3004 | 결과 없음 → 정의한 형식(NO_DATA) | ✅ PASS | {'code': 'NO_DATA', 'message': "'백록담' 반경 100m 안에서 약국을 찾지 못했습니다."} |
| 4.2 | 구조 | LangGraph: 분석 → 계획 → 실행 → 판단 → 응답 (+재계획) 노드 | ✅ PASS | ['analyze', 'execute', 'judge', 'plan', 'replan', 'respond'] |
| 4.2 | F3005 | 요청 조건 추출, 없던 조건(나이 · 날짜 · 지역)은 채우지 않음 | ✅ PASS | {'symptom': '두통'} |
| 4.2 | F3005 | 기준(날짜 · 시각) · 선호(지역 · 제형) · 제약(나이) 추출 | ✅ PASS | {'visit_date': '2026-11-21', 'visit_time': '21:00', 'location': '역삼역 근처', 'symptom': '해열', 'form': '시럽', 'age': 7} |
| 4.2 | F3006 | Tool 필요 요청과 불필요 요청의 계획이 다름 | ✅ PASS | 계획 ['search_drugs', 'get_drug_safety', 'search_pharmacies'] / chat 계획 단계 없음 |
| 4.2 | F3007 | 앞 Tool 결과(item_id)가 다음 Tool 입력으로 전달 | ✅ PASS | DUR 입력 item_id 5개 |
| 4.2 | F3007 | Tool 하나가 실패해도 나머지 단계 진행 | ✅ PASS | [{'tool': 'search_pharmacies', 'code': 'NOT_FOUND', 'message': "'zzqq없는동네' 위치를 찾지 못했습니다."}] |
| 4.2 | F3008 | 계산 값(늦어도 도착 = 마감 − 30분)과 충족 여부 일치 | ✅ PASS | {'name': '모두약국', 'open': '09:00', 'close': '23:00', 'latest_arrival': '22:30'} |
| 4.2 | F3008 | 확인 불가 값(재고)은 지어내지 않고 역산 기준 제시 | ✅ PASS | 응답에 재고 확인 불가 + 늦어도 도착 시각 |
| 4.2 | F3009 | 재계획 시 이미 받은 Tool 결과를 다시 부르지 않음 | ✅ PASS | 재계획 2회, 재계획 단계 ['search_pharmacies', 'search_pharmacies'], DUR 중복 0 |
| 4.2 | F3009 | 재계획 상한(3) 도달 시 멈추고 사유와 함께 응답 | ✅ PASS | 재계획 3회 |
| 4.2 | F3010 | 후속 요청에서 바뀐 조건만 갱신, 나머지 유지 | ✅ PASS | {'changed': ['visit_time'], 'conditions': {'visit_date': '2026-11-18', 'visit_time': '22:00', 'location': '강남구청 근처 약국', 'symptom': '두통', 'age': 30}} |
| 4.2 | F3011 | 추천 · 판단 기준 · 근거 Tool, 제외 후보의 제외 사유 | ✅ PASS | {'추천': ['바이엘아스피린정500밀리그람'], '제외': [('뇌선', '성분을 확인하지 못해 지금 먹는 약과의 성분 중복을 판'), ('게보린정(수출명:돌로린정)', "허가 문서에 '아세트아미노펜' 관련 주의가 있음 — 지")]} |
| 4.2 | F3011 | 위험 도메인: 전문가 조언을 대신하지 않는다는 안내 | ✅ PASS |  |
| 4.3 | F3012 | 단계 진입 · 종료, Tool 호출 요청 · 응답 · 소요 시간 이벤트 | ✅ PASS | ['decision', 'replan', 'run_end', 'run_start', 'stage_end', 'stage_start', 'tool_call', 'tool_result'] |
| 4.3 | F3012 | LLM 판단(의도)과 이유가 이벤트에 남음 | ✅ PASS | {'intent': 'plan', 'reason': '7살 아이가 열이 나서 일요일 저녁 7시(방문/구매 계획)와 도봉산역 근처에서 살 수 있는 시럽 해열제를 알려달라고 요청함.'} |
| 4.3 | F3013 | 로깅 Agent 는 수집 · 저장 · 판정에 LLM 미사용 (LLM 호출 수 = 이상 판정 실행 수) | ✅ PASS | 로깅 Agent LLM 호출 1회 = 이상 판정 1건 ['excessive_replan'] (정상 · 판정 불가 실행은 0회) |
| 4.3 | F3012 | 로깅 Agent 를 연결하지 않아도 메인 Agent 정상 동작 | ✅ PASS | 응답 110자, 저장 0건 |
| 4.3 | F3013 | 세션 단위 저장, 다른 세션 섞이지 않음, 발생 순서대로 | ✅ PASS |  |
| 4.3 | F3014 | 로그 목록 · 상세(실행 순서) 조회 | ✅ PASS | 목록 8세션, 상세 62이벤트 |
| 4.3 | F3014 | 로그 삭제 | ✅ PASS | 204 → 다시 조회 404 |
| 4.3 | F3014 | 로그 수정 API 없음 (PUT · PATCH → 405) | ✅ PASS |  |
| 4.4 | F3015 | 저장 → 목록 · 상세에 핵심 값(약 · 날짜 · 시각)과 생성 일시 | ✅ PASS | {'drug_name': '어린이타이레놀현탁액(아세트아미노펜)', 'plan_date': '2026-11-21', 'start_time': '21:00', 'created_at': '2026-11-18T17:29:49'} |
| 4.4 | F3015 | 같은 날 시간이 겹치면 저장은 하고 겹침을 알림 | ✅ PASS | [{'plan_id': 1, 'drug_name': '어린이타이레놀현탁액(아세트아미노펜)', 'start_time': '21:00', 'end_time': '01:00', 'same_ingredients': ['아세트아미노펜']}] |
| 4.4 | F3016 | 핵심 값 수정 → 목록에 반영 | ✅ PASS | {'plan_date': '2026-11-22', 'start_time': '09:00', 'updated_at': '2026-11-18T17:29:49'} |
| 4.4 | F3016 | 삭제 → 목록에서 사라짐 | ✅ PASS |  |
| 4.4 | F3015 | 대화로 계획 확정(저장) — Tool 없이 서버가 저장 | ✅ PASS | 뇌선 |
| 4.5 | F3017 | 대화 · 계획 · 로그 API 가 서로 다른 경로 | ✅ PASS | ['/api/chat', '/api/logs', '/api/logs/{session_id}', '/api/plans', '/api/plans/{plan_id}', '/api/status', '/api/tools'] |
| 4.5 | F3017 | 요청 · 응답이 정의한 형식(Pydantic)과 일치 | ✅ PASS | 빈 메시지 → 422 |
| 4.5 | F3018 | 대화 · 계획 관리 · 로그 화면이 백엔드 API 호출 | ✅ PASS | frontend/app.js |
| 4.5 | F3019 | 실행 단계 · Tool 호출 이력이 순서대로, 재계획 지점 구분 | ✅ PASS | trace seq 오름차순 + replan 이벤트 |
| 4.5 | F3019 | API 키 누락 시 안내 (응답 notice · 화면 배너) | ✅ PASS | 외부 API 키가 설정되지 않았거나 올바르지 않습니다. 관리자에게 .env 설정(공공데이터포털 · 카카오 키)을 확인해 달라고 해 주세요. |
| 4.5 | F3019 | 처리 중 상태 · Tool 실패 안내 표시 | ✅ PASS | frontend/app.js |
| 4.8 | NF3001 | 소스 · 제출물에 API 키 없음 (.env 만) | ✅ PASS | 키 값 검색 0건, .gitignore 에 .env |
| 4.8 | NF3002 | 화면 응답에 키 · 오류 상세(스택 · 키 든 URL) 없음 | ✅ PASS |  |
| 4.8 | NF3003 | Tool 실패해도 서비스 중단 없음 | ✅ PASS | Tool 실패 · 키 없음 요청 모두 응답 |
| 4.8 | NF3004 | 재계획 상한으로 무한 반복 없음 | ✅ PASS | MAX_REPLAN=3 |
| 4.8 | NF3005 | 대표 요청 처리 시간 (목표 20초 이내) | ✅ PASS | {'조건 추출': '12.6s', '재계획': '9.9s', '상한': '16.8s', '복용 중 약': '12.5s'} |
| 4.8 | NF3006 | 프론트 · 백엔드 분리, Agent · Tool 파일 분리 | ✅ PASS | ['frontend', 'backend/api', 'backend/agents', 'backend/tools', 'backend/events', 'backend/store'] |
| 4.8 | NF3007 | 외부 API 출처 · 이용 조건(호출 한도 · 약관) 기록 | ⚠️ WARN | 출처 기록됨 / 호출 한도 수치 미기록 |