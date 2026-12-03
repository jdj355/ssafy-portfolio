"""2.7 도구 연결 확인 — LLM 1회 호출 + Tool 명세를 넘겼을 때 Tool 호출을 고르는지.

실행 (backend 폴더에서):  python check_llm.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")

from openai import OpenAI  # noqa: E402

import config  # noqa: E402
from tools.registry import llm_schemas  # noqa: E402


def main():
    key = config.key(config.GMS_KEY_NAME)
    if not key:
        print("GMS_KEY 가 없습니다. .env 를 확인하세요.")
        return
    client = OpenAI(api_key=key, base_url=config.GMS_BASE_URL)

    t = time.time()
    r = client.chat.completions.create(model=config.CHAT_MODEL,
                                       messages=[{"role": "user", "content": "한 문장으로 인사해 줘."}])
    print(f"[1] LLM 호출 OK ({time.time() - t:.1f}s, {config.CHAT_MODEL}): {r.choices[0].message.content}")

    for q in ["7살 아이가 열나는데 역삼역 근처에서 살 수 있는 시럽 해열제 알려 줘", "안녕! 넌 뭘 할 수 있어?"]:
        t = time.time()
        r = client.chat.completions.create(model=config.CHAT_MODEL, tools=llm_schemas(),
                                           messages=[{"role": "user", "content": q}])
        calls = r.choices[0].message.tool_calls or []
        picked = [(c.function.name, json.loads(c.function.arguments)) for c in calls]
        print(f"[2] '{q}' ({time.time() - t:.1f}s) → Tool 선택: {picked or '없음'}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                       # 키가 섞일 수 있는 원문 대신 종류만
        print("LLM 호출 실패:", type(e).__name__, getattr(e, "status_code", ""))
