"""도메인(일반의약품)에 묶인 부분: 항목 로드와 색인 텍스트 구성. (F2001)"""
import json
import re
from functools import lru_cache

import config

# 색인 텍스트에 넣을 속성과 표시 이름. 빠진 속성으로는 검색이 걸리지 않는다(2.2).
INDEX_FIELDS = [
    ("name", "제품명"),
    ("company", "업체명"),
    ("group", "분류"),
    ("efficacy", "효능"),
    ("usage", "사용법"),
    ("warning", "경고"),
    ("caution", "주의사항"),
    ("interaction", "상호작용"),
    ("side_effect", "부작용"),
    ("storage", "보관법"),
]


@lru_cache(maxsize=1)
def load_drugs() -> list[dict]:
    data = json.loads(config.DRUGS_PATH.read_text(encoding="utf-8"))
    return data["items"]


def get_drug(item_id: str) -> dict | None:
    return next((d for d in load_drugs() if d["item_id"] == item_id), None)


def to_index_text(drug: dict) -> str:
    """항목 1건 = 검색에 쓸 텍스트 1개."""
    return "\n".join(f"{label}: {drug[key]}" for key, label in INDEX_FIELDS if drug.get(key))


# 조건 탐색(F2011) 판정에 쓰는 필드. 자르지 않는다: 소아 용법은 사용법 끝부분(예: 354자 이후)에,
# 임부 금기는 주의사항 뒤쪽에 있다. 네 필드를 합쳐도 약 1건에 최대 2,200자 정도다.
JUDGE_FIELDS = [("efficacy", "효능"), ("usage", "사용법"), ("warning", "경고"), ("caution", "주의사항")]
# 용어 풀이(F2010)에서 어려운 용어를 찾는 필드. 효능 · 사용법은 쉬운 말이 대부분이라 뺀다.
TERM_FIELDS = [("warning", "경고"), ("caution", "주의사항"), ("interaction", "상호작용"), ("side_effect", "부작용")]


def to_judge_text(drug: dict) -> str:
    """조건에 맞는지 판정할 때 LLM에 보여 줄 약 1건의 허가 정보."""
    lines = [f"제품명: {drug['name']}"]
    lines += [f"{label}: {drug[key]}" for key, label in JUDGE_FIELDS if drug.get(key)]
    return "\n".join(lines)


def to_term_source_text(drug: dict) -> str:
    """어려운 용어를 찾을 허가 정보."""
    return "\n".join(f"{label}: {drug[key]}" for key, label in TERM_FIELDS if drug.get(key))


def ingredient_hints(drug: dict) -> list[str]:
    """e약은요에는 성분 필드가 없어, 제품명 괄호 안의 성분명을 힌트로 뽑는다.

    예) 이지엔6애니연질캡슐(이부프로펜) → ["이부프로펜"]
        ...(수출명:PANALTab.) 처럼 성분이 아닌 괄호는 버린다.
    """
    hints = []
    for inner in re.findall(r"\(([^()]+)\)", drug["name"]):
        if "수출" in inner or not re.search(r"[가-힣]", inner):
            continue
        if re.fullmatch(r"[\d.,]+\s*(밀리그램|밀리그람|mg|g)?", inner):
            continue
        hints.append(inner.strip())
    return hints


def display_name(drug: dict) -> str:
    return f"{drug['name']} · {drug['company']}"
