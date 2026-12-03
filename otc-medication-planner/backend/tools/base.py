"""Tool 공통 약속 (F3001)

- 성공: {"ok": True, "data": ...}
- 실패: {"ok": False, "error": {"code": ..., "message": ...}}
- 예외를 밖으로 던지지 않는다. 오류 원문(키가 든 URL 등)은 메시지에 넣지 않는다. (NF3002)
- 비어 있는 값은 "" 나 0 으로 채우지 않고 None 으로 둔다.
"""
from dataclasses import dataclass, field
from typing import Callable, Literal

import requests

# 실패 코드
BAD_ARGUMENT = "BAD_ARGUMENT"      # 입력이 규격과 다르다
INVALID_KEY = "INVALID_KEY"        # 키가 없거나 틀렸다 → 재시도해도 같다. 재계획하지 않고 안내
NOT_FOUND = "NOT_FOUND"            # 찾는 대상(식별자)이 없다
NO_DATA = "NO_DATA"                # 조회는 됐지만 결과가 비었다
NO_DUR_INFO = "NO_DUR_INFO"        # (도메인) DUR 정보를 확인할 수 없다 → 판단하지 않고 제외
AMBIGUOUS = "AMBIGUOUS"            # 같은 이름의 지역이 여러 곳 → 사용자에게 되묻는다
UPSTREAM_ERROR = "UPSTREAM_ERROR"  # 외부 API 가 응답하지 않았다

FATAL_CODES = {INVALID_KEY}        # 다시 시도해도 결과가 같은 실패


def ok(data):
    return {"ok": True, "data": data}


def fail(code: str, message: str):
    return {"ok": False, "error": {"code": code, "message": message}}


@dataclass
class Tool:
    name: str
    description: str            # 언제 쓰는지 (모델이 읽는다)
    parameters: dict            # JSON Schema
    func: Callable
    kind: Literal["external", "local"] = "external"   # 외부 API 툴 / 로컬 서버 API 툴
    source: str = ""            # 출처 (NF3007)
    tags: list = field(default_factory=list)

    def run(self, **kwargs):
        try:
            return self.func(**kwargs)
        except TypeError:
            return fail(BAD_ARGUMENT, "입력값이 규약과 다릅니다.")
        except Exception:
            return fail(UPSTREAM_ERROR, "Tool 실행 중 오류가 났습니다.")

    def schema(self) -> dict:
        """LLM 에 넘기는 형식 (OpenAI function calling)"""
        return {"type": "function",
                "function": {"name": self.name, "description": self.description,
                             "parameters": self.parameters}}


def http_get(url: str, *, params=None, headers=None, timeout=10):
    """요청 실패를 (None, 실패응답) 으로 바꾼다. 예외 원문은 버린다 — URL에 키가 섞여 있다."""
    try:
        res = requests.get(url, params=params, headers=headers, timeout=timeout)
    except requests.RequestException:
        return None, fail(UPSTREAM_ERROR, "외부 API를 부르지 못했습니다.")
    if res.status_code in (401, 403):
        return None, data_go_kr_error(res.text) or fail(INVALID_KEY, "API 키가 올바르지 않습니다.")
    if res.status_code >= 400:
        return None, fail(UPSTREAM_ERROR, f"외부 API가 오류를 반환했습니다. (HTTP {res.status_code})")
    return res, None


def data_go_kr_error(text: str):
    """공공데이터포털은 키 오류도 HTTP 200 + XML 로 돌려준다."""
    if "SERVICE_KEY_IS_NOT_REGISTERED" in text or "SERVICE KEY IS NOT REGISTERED" in text.upper():
        return fail(INVALID_KEY, "공공데이터포털 키가 등록되지 않았거나 해당 API 활용신청이 안 됐습니다.")
    if "LIMITED_NUMBER_OF_SERVICE_REQUESTS" in text:
        return fail(UPSTREAM_ERROR, "공공데이터포털 일일 호출 한도를 넘었습니다.")
    return None
