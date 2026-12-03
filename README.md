# SSAFY 16기 프로젝트 포트폴리오

SSAFY 16기 Java Track에서 진행한 관통 프로젝트와 AI 코어 프로젝트 중 완성도 있는 결과물을 모았습니다.

관통 프로젝트는 회차마다 **같은 서비스를 새 기술로 다시 만드는** 방식으로 진행했습니다. 식단 코칭 서비스 **냠냠코치**를 알고리즘 콘솔 앱에서 시작해 웹 화면, Servlet/JSP 서버, Spring Boot REST API, AI 챗봇까지 확장했습니다.

## 🥗 냠냠코치 — 식단 분석 기반 개인 맞춤형 건강 코칭

| 프로젝트 | 기술 | 내용 |
|---|---|---|
| [Algorithm](./nyamnyam-algorithm) | Java | 콘솔 식단 CRUD + 자료구조·알고리즘으로 조회 성능 개선, 목표 영양소 기반 식단 자동 추천 |
| [Web Front](./nyamnyam-web-front) | HTML, CSS, JavaScript | 식단 기록·점수, 식단/운동 코칭, 챌린지, 커뮤니티, 마이페이지 화면 |
| [Web Back](./nyamnyam-web-back) | Servlet, JSP, Tomcat | MVC 구조 웹 서비스 — 식단 기록과 탄단지 비율·영양 점수 분석 |
| [Spring Boot REST API](./nyamnyam-spring-api) | Spring Boot, MyBatis, MySQL, Swagger | 회원·음식·식단·영양 분석 REST API (API 검사 31개 통과) |
| [AI PT 식단코치 챗봇](./ai-pt-diet-coach-chatbot) | FastAPI, OpenAI, ChromaDB | 운동 목표·신체 정보에 맞춰 영양 가이드 문서를 근거로 식단을 추천하는 RAG 챗봇 |

## 💊 AI 코어 프로젝트 (개인)

| 프로젝트 | 기술 | 내용 |
|---|---|---|
| [일반의약품 복약정보 RAG](./otc-drug-info-rag) | RAG, Vector DB, OpenAI | 식약처 e약은요·위키백과를 근거로 출처를 붙여 답하는 의약품 Q&A |
| [일반의약품 복약 플래너](./otc-medication-planner) | LangGraph Agent, FastAPI | 공공데이터(e약은요·DUR) 기반 Agent 복약 플래너 |

## 팀

- 냠냠코치: 김태현, 전동재 (Algorithm은 김보경, 전동재)
- AI 코어 프로젝트: 전동재 (개인)
