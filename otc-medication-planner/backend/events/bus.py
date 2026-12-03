"""이벤트 영역 (F3012): 발행 · 구독.

발행하는 쪽(메인 Agent)은 누가 구독하는지 모른다. 구독자가 없거나, 구독자가 예외를 내도 발행은 계속된다.
이벤트: {session_id, run_id, seq, ts, type, stage, payload}
  type = stage_start | stage_end | tool_call | tool_result | decision | replan | error
"""
from datetime import datetime
from typing import Callable

_subscribers: list[Callable[[dict], None]] = []


def subscribe(fn: Callable[[dict], None]):
    if fn not in _subscribers:
        _subscribers.append(fn)


def unsubscribe(fn: Callable[[dict], None]):
    if fn in _subscribers:
        _subscribers.remove(fn)


class Emitter:
    """실행 한 번(run)에 하나. seq 를 매기고 버스에 발행한다. 이번 실행의 이벤트는 trace 로도 남긴다(화면 표시용)."""

    def __init__(self, session_id: str, run_id: str):
        self.session_id, self.run_id = session_id, run_id
        self.seq = 0
        self.trace: list[dict] = []

    def emit(self, type_: str, stage: str | None = None, **payload):
        self.seq += 1
        e = {"session_id": self.session_id, "run_id": self.run_id, "seq": self.seq,
             "ts": datetime.now().isoformat(timespec="milliseconds"), "type": type_, "stage": stage,
             "payload": payload}
        self.trace.append(e)
        for fn in list(_subscribers):
            try:
                fn(e)
            except Exception:       # 구독자 고장이 메인 Agent 를 멈추지 않는다
                pass
        return e
