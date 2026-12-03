"""Tool 등록 (F3001). Agent 에는 이름 · 설명 · 입력 스키마만 넘긴다.

새 Tool 을 더하려면: 함수를 만들고(ok/fail 약속), 아래 TOOLS 목록에 Tool(...) 하나를 더한다.
"""
from tools.base import Tool
from tools.drug_dur import get_drug_safety
from tools.drug_search import search_drugs
from tools.pharmacy import search_pharmacies
from tools.rag_search import rag_search

TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool(
        name="search_drugs",
        description=("사용자가 어떤 약을 살지 아직 정하지 않았을 때, 증상이나 효능(예: 해열, 기침, 소화)으로 "
                     "일반의약품 후보 목록과 품목기준코드(item_id)를 얻으려고 부른다. "
                     "후보의 안전성은 알려 주지 않으므로 뒤이어 get_drug_safety 로 확인해야 한다."),
        parameters={"type": "object", "properties": {
            "symptom": {"type": "string", "description": "증상 또는 효능 키워드 한 개. 예: 해열, 기침, 콧물, 소화"},
            "item_name": {"type": "string", "description": "제품명을 알 때 제품명으로 찾는다. 예: 타이레놀"},
            "form": {"type": "string", "description": "원하는 제형. 예: 시럽, 정제, 캡슐. 말하지 않았으면 생략"},
            "limit": {"type": "integer", "description": "최대 후보 수 (기본 10)"},
            "exclude_ids": {"type": "array", "items": {"type": "string"},
                            "description": "이미 본 후보의 item_id. 재계획 때 대안만 받으려고 쓴다"},
        }, "required": []},
        func=search_drugs, source="식약처 의약품개요정보(e약은요)"),
    Tool(
        name="get_drug_safety",
        description=("후보 약을 나이 · 임신 · 지금 먹는 약과 함께 먹어도 되는지 판단해야 할 때, "
                     "search_drugs 가 준 item_id 로 DUR(연령금기 · 임부금기 · 병용금기 · 효능군중복 · 용량주의)과 "
                     "성분을 조회한다. 약마다 한 번씩 부른다."),
        parameters={"type": "object", "properties": {
            "item_id": {"type": "string", "description": "품목기준코드 (search_drugs 결과의 item_id)"},
            "item_name": {"type": "string", "description": "제품명 (성분 추출에 쓴다)"},
        }, "required": ["item_id"]},
        func=get_drug_safety, source="식약처 DUR 품목정보"),
    Tool(
        name="search_pharmacies",
        description=("사용자가 지역이나 장소를 말했고 약을 살 약국을 함께 알려 줘야 할 때, "
                     "그 근처 약국의 이름 · 주소 · 거리와 방문 요일의 운영시간을 조회한다. "
                     "약국별 재고는 알려 주지 않는다."),
        parameters={"type": "object", "properties": {
            "location": {"type": "string", "description": "지역 · 역 · 장소 이름. 예: 역삼역, 강남구청"},
            "visit_date": {"type": "string", "description": "방문 날짜 YYYY-MM-DD. 없으면 오늘"},
            "radius_m": {"type": "integer", "description": "검색 반경(m). 기본 1000"},
            "open_at": {"type": "string", "description": "HH:MM. 주면 그 시각에 영업 중인 약국만 돌려준다"},
        }, "required": ["location"]},
        func=search_pharmacies, source="국립중앙의료원 전국 약국 정보 · 카카오 로컬"),
    Tool(
        name="rag_search",
        description=("특정 약의 복용법 · 보관법 · 부작용 · 효능 설명처럼 DUR 로 확인할 수 없는 허가 문서 내용을 물었을 때, "
                     "서비스가 가진 의약품 문서 색인(2회차 Vector DB)을 검색한다."),
        parameters={"type": "object", "properties": {
            "query": {"type": "string", "description": "검색 문장. 제품명과 궁금한 점을 함께. 예: 타이레놀 보관 방법"},
            "k": {"type": "integer", "description": "가져올 문서 수 (기본 4)"},
        }, "required": ["query"]},
        func=rag_search, kind="local", source="2회차 Vector DB (식약처 e약은요 200건)"),
]}


def catalog() -> list[dict]:
    return [{"name": t.name, "kind": t.kind, "description": t.description,
             "parameters": t.parameters, "source": t.source} for t in TOOLS.values()]


def llm_schemas() -> list[dict]:
    return [t.schema() for t in TOOLS.values()]


def call(name: str, args: dict) -> dict:
    from tools.base import BAD_ARGUMENT, fail
    tool = TOOLS.get(name)
    if tool is None:
        return fail(BAD_ARGUMENT, f"등록되지 않은 Tool 입니다: {name}")
    return tool.run(**(args or {}))
