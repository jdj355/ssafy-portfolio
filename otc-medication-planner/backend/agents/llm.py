"""LLM 호출 (GMS). 오류 원문(키가 섞일 수 있음)은 밖으로 내지 않고 LLMError 로 바꾼다."""
import json
import re
from functools import lru_cache

from openai import OpenAI

import config


class LLMError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@lru_cache(maxsize=4)
def _client(key: str) -> OpenAI:
    return OpenAI(api_key=key, base_url=config.GMS_BASE_URL, timeout=60, max_retries=1)


def client() -> OpenAI:
    key = config.key(config.GMS_KEY_NAME)
    if not key:
        raise LLMError("NO_KEY", "GMS_KEY 가 설정되지 않았습니다.")
    return _client(key)


def _create(**kw):
    try:
        return client().chat.completions.create(model=config.CHAT_MODEL, **kw)
    except LLMError:
        raise
    except Exception as e:
        status = getattr(e, "status_code", None)
        if status in (401, 403):
            raise LLMError("INVALID_KEY", "GMS 키가 올바르지 않습니다.")
        raise LLMError("LLM_ERROR", f"LLM 호출에 실패했습니다. ({type(e).__name__})")


def chat_text(prompt: str, system: str | None = None, max_tokens: int | None = None) -> str:
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    kw = {"max_completion_tokens": max_tokens} if max_tokens else {}
    r = _create(messages=msgs, **kw)
    return r.choices[0].message.content or ""


def chat_json(system: str, user: str) -> dict:
    r = _create(messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                response_format={"type": "json_object"})
    text = r.choices[0].message.content or "{}"
    try:
        return json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except ValueError:
                pass
        raise LLMError("BAD_JSON", "LLM 응답을 JSON 으로 읽지 못했습니다.")


def choose_tools(system: str, user: str, tools: list[dict]) -> list[tuple[str, dict]]:
    """Tool 명세를 주고 모델이 고른 (이름, 인자) 목록을 돌려준다."""
    r = _create(messages=[{"role": "system", "content": system}, {"role": "user", "content": user}], tools=tools)
    out = []
    for c in r.choices[0].message.tool_calls or []:
        try:
            out.append((c.function.name, json.loads(c.function.arguments or "{}")))
        except ValueError:
            continue
    return out
