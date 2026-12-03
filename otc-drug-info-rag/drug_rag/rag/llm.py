"""LLM 호출과 JSON 응답 파싱."""
import json
import re
from functools import lru_cache

from langchain_openai import ChatOpenAI

import config


@lru_cache(maxsize=1)
def get_chat() -> ChatOpenAI:
    return ChatOpenAI(model=config.CHAT_MODEL, api_key=config.GMS_KEY, base_url=config.GMS_BASE_URL)


def ask(prompt: str) -> str:
    return get_chat().invoke(prompt).content


def ask_batch(prompts: list[str], max_concurrency: int = 10) -> list[str]:
    """여러 프롬프트를 동시에 보내고, 보낸 순서대로 응답을 돌려준다."""
    outputs = get_chat().batch(prompts, config={"max_concurrency": max_concurrency})
    return [o.content for o in outputs]


def parse_json(text: str):
    """JSON만 출력하라고 한 프롬프트의 응답을 파싱한다. ```json 울타리나 앞뒤 설명은 걷어낸다."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    match = re.search(r"[\[{].*[\]}]", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"JSON 형식이 아닌 응답: {text[:200]}")
    return json.loads(match.group(0))


def ask_json(prompt: str):
    return parse_json(ask(prompt))
