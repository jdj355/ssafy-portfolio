"""FastAPI 서버 (F3017)

실행 (backend 폴더에서):  uvicorn api.main:app --reload --port 8000
API 문서: http://localhost:8000/docs
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import config
from agents.logging_agent import logging_agent
from api.routers import chat_router, log_router, meta_router, plan_router
from store import db

app = FastAPI(title="일반의약품 복약 플래너", version="3.0",
              description="Agent 기반 도메인 플래너 — AI Core 3회차")

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def startup():
    db.init()
    if config.LOGGING_ENABLED:           # LOGGING_ENABLED=0 이면 로깅 Agent 없이 실행 (4.3 분리 확인)
        logging_agent.attach()


@app.exception_handler(Exception)
async def hide_details(request: Request, exc: Exception):
    """오류 상세(스택 · 키가 든 URL)를 화면에 보내지 않는다. (NF3002)"""
    return JSONResponse(status_code=500, content={"detail": "서버 처리 중 오류가 났습니다."})


for r in (chat_router, plan_router, log_router, meta_router):
    app.include_router(r)
