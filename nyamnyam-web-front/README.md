# 냠냠코치 — 식단 분석을 활용한 개인 맞춤형 건강 코칭 서비스

> SSAFY 16기 Java Track · 3회차 Web(Front) 관통 프로젝트
> 1차 관통 프로젝트(Java 콘솔 식단 관리 프로그램)를 HTML · CSS · JavaScript 웹 화면으로 옮기고 기능을 넓혔습니다.

---

## 1. 프로젝트 개요

| 항목 | 내용 |
|---|---|
| 주제 | 끼니별 식단을 기록하고, 키·몸무게·목표에 맞춰 점수를 매기고, 식단·운동을 코칭하는 웹 서비스 |
| 개발 언어 | HTML5, CSS3, JavaScript (ES6+) |
| 라이브러리 | Bootstrap 5.3, Chart.js 4.4 (CDN) |
| 데이터 저장 | **JSON 파일** (`db/` 폴더) — 별도 DB 없음. 페이지 사이 작업용 사본은 LocalStorage |
| 음식 데이터 | **식품의약품안전처 음식 DB (20241227_음식DB.xlsx, 14,751건)** → `db/foods.json` |
| 통계 데이터 | **2023 국민건강통계** 영양소 섭취(성별·연령대 평균) → `db/health-stats.json` |

### 1차(Java) → 3차(Web) 대응

| Java 1차 | Web 3차 | 비고 |
|---|---|---|
| `UserManager` / `UserManagerImpl` | `js/service/userService.js` | add · getUser · update · delete · login · logout 그대로 |
| `LoginException` | `LoginError` 클래스 | 메시지 동일: "아이디 또는 비밀번호를 확인해주세요." |
| `DietManager` / `DietManagerImpl` | `js/service/dietService.js` | add · getDiets · getDiet · updateDiet · deleteDiet · getNextId · recommendDiet |
| `HashMap<Integer, Diet>` | `{ id: diet }` 해시맵 (`js/core/store.js`) | 단건 조회 `map[id]` → 평균 O(1) 유지 |
| `fileInput()` (JSON → List → HashMap) | `DB.ready()` (`js/core/db.js`) | `db/*.json` 을 읽어 해시맵으로 변환 |
| `fileOutput()` (HashMap → JSON) | `DB.persist()` | 등록·수정·삭제 때마다 해당 JSON 파일을 다시 씀 |
| `db/userData.json`, `db/diet-data.json`, `db/foods.json` | **같은 파일 이름 그대로** | foods.json 은 음식 DB 엑셀(14,751건)을 변환한 것 |
| `loadFoods()` safeGson 어댑터 | `DB` 의 음식 정규화 | 빈 값·이상값은 0으로 처리하는 규칙 동일 |
| 콘솔 메뉴(`dietCrud`, `UserTest`) | 페이지별 HTML + `js/pages/*.js` | |

> **옮기면서 고친 버그** — Java `recommendDiet()`의 정렬 비교식이
> `a.getCalories() / a.getCalories()`, `b.getProtein() / b.getProtein()` 으로 되어 있어 항상 1이 나와 **정렬이 되지 않았습니다.**
> 웹 버전에서는 README에 적힌 의도대로 `단백질 / 칼로리` 내림차순으로 정렬합니다.

---

## 2. 실행 방법

1. 폴더를 VS Code로 엽니다.
2. `index.html`을 **Live Server**로 엽니다.
   - 브라우저는 `file://` 로 연 페이지에서 JSON 파일을 읽지 못하게 막기 때문에 Live Server(또는 다른 로컬 서버)가 필요합니다.
3. 체험 계정: **`ssafy` / `ssafy1234`** (로그인 화면의 ‘체험 계정 채우기’ 버튼)
   - 게시판 글쓴이 계정: `cheolsu` / `cheolsu123`, `younghee` / `younghee123`, `jimin` / `jimin123`, `minsu` / `minsu123`

### 데이터 파일 (`db/`)

| 파일 | 형식 | 내용 |
|---|---|---|
| `userData.json` | `[ User, ... ]` | 회원 (Java 1차와 같은 이름·형식) |
| `diet-data.json` | `{ "meals": [...], "nutritionGoals": {...}, "weeklyStats": {...} }` | 식단 — 제공받은 파일 형식 그대로 |
| `community.json` | `{ "posts": [ { ..., "comments": [...] } ] }` | 게시글·댓글 — 제공받은 파일 형식 그대로 |
| `challenges.json` | `{ "challenges": [...] }` | 챌린지 — 제공받은 파일 형식 그대로 |
| `foods.json` | `[ Food, ... ]` | 음식 DB 14,751건 (엑셀 변환, 100g 기준) |
| `health-stats.json` | `{ "intake": {...} }` | 2023 국민건강통계 1일 평균 섭취량 (읽기 전용) |

- 제공받은 JSON 파일에 없는 값은 **필드를 덧붙이는 방식으로만** 추가했습니다. 기존 필드는 이름·형식을 바꾸지 않습니다.
  - `diet-data.json`: 각 식사에 `userId` (원본은 한 사람 기준이라 체험 계정 `ssafy`의 기록으로 넣음). 앱에서 새로 기록하면 `amount`(인분), `memo`, 음식 DB에서 고른 음식의 `sodium`·`sugar`·`weight`가 함께 저장됩니다. `nutritionGoals`, `weeklyStats`는 그대로 보존합니다.
  - `community.json`: 앱에서 쓴 글·댓글에는 `authorId`(회원 아이디)가 붙습니다. `authorId`가 없는 기존 글은 **이름이 같은 회원**을 글쓴이로 봅니다. 그래서 `userData.json`에 김철수·이영희·박지민·최민수 계정을 만들어 두었습니다. 좋아요는 `likes` 숫자를 그대로 쓰고 누른 사람은 `likedBy`에 남깁니다.
  - `challenges.json`: 웹에서 참여한 회원은 `members`에 남고 `participants` 숫자가 1 늘어납니다. `status`는 파일 값을 그대로 씁니다.
- 게시판 분류는 `community.json`의 `category` 값(식단·정보·질문)에 ‘자유’를 더했습니다.
- 챌린지 달성도는 참여한 회원의 식단 기록으로 **자동 계산**합니다. (예: 칼로리 제한 2,000kcal → 기간 중 기록한 날의 하루 합계가 2,000kcal 이하면 달성)

### 음식 DB · 국민건강통계 변환 (엑셀 → JSON)

```bash
pip install openpyxl
python tools/convert_food_db.py "20241227_음식DB.xlsx" db/foods.json
python tools/convert_health_stats.py "09-2. 영양소 섭취.xlsx" db/health-stats.json
```

- 음식 DB는 **100g(ml) 기준** 값입니다. 앱은 `식품중량`(1회 제공량)을 1인분으로 보고 환산합니다. (예: 김밥 100g 140kcal, 식품중량 230g → 1인분 322kcal) 식품중량이 없거나 1kg을 넘으면 100g을 1인분으로 봅니다.
- 약 8,800건(주로 빵·음료)은 지방·탄수화물이 비어 있습니다. 자바 버전처럼 계산은 0으로 하고, 검색 결과에 ‘일부 성분 없음’으로 표시합니다.
- 이름이 같은 음식(업체만 다름)이 많아서 검색 결과에 업체명을 같이 보여 주고, 완전히 같은 줄은 한 번만 보여 줍니다.
- 국민건강통계는 ‘09-2. 영양소 섭취.xlsx’의 2023년 1일 평균(에너지·단백질·지방·탄수화물·당·나트륨)을 성별·연령대별로 뽑아, **AI 코치**의 ‘같은 성별·연령대 한국인 평균과 비교’에 씁니다.

### 데이터 저장 방식

- **읽기**: 처음 열 때 `db/*.json` 을 읽어 `{ id: 객체 }` 해시맵으로 만듭니다. (Java `fileInput()`)
- **쓰기**: 브라우저는 보안상 사용자가 허락한 폴더에만 파일을 쓸 수 있습니다.
  화면 하단 또는 **내 정보 → 데이터 파일**에서 **db 폴더 연결**을 한 번 누르고 프로젝트의 `db` 폴더를 고르면,
  그 뒤로는 등록·수정·삭제할 때마다 해당 JSON 파일이 바로 바뀝니다. (Java `add()` 안의 `fileOutput()`과 같은 흐름 · File System Access API, Chrome·Edge)
- **연결 전**: 바뀐 내용은 브라우저에 임시로 남고, 하단에 ‘저장되지 않은 변경 N건’이 표시됩니다. 폴더를 연결하면 그때 파일에 씁니다.
- **다른 브라우저(Firefox·Safari)**: **JSON 내려받기**로 받은 파일을 `db` 폴더에 덮어쓰면 됩니다.
- **파일에서 다시 불러오기**: 브라우저 사본을 버리고 `db/*.json` 을 다시 읽습니다. 시연 전에 원래 데이터로 되돌릴 때도 씁니다.
- `.vscode/settings.json` 에서 Live Server가 `db/` 변경을 무시하도록 해 두었습니다. (JSON 파일이 바뀔 때마다 페이지가 새로고침되는 것 방지)

> 로그인 상태(누가 로그인했는지)는 데이터가 아니므로 JSON 파일이 아니라 브라우저에만 둡니다.
> 회원의 `loginStatus` 필드는 Java 버전처럼 로그인/로그아웃 때 `Y`/`N` 으로 바뀌어 userData.json 에 저장됩니다.

> 음식 DB를 CSV로 받은 경우에는 **내 정보 → 데이터 파일 → 음식 DB(CSV) 불러오기**로도 foods.json을 만들 수 있습니다. (UTF-8 / EUC-KR)

> Bootstrap·Chart.js·웹폰트는 CDN에서 불러오므로 인터넷 연결이 필요합니다. Chart.js를 못 불러오면 그래프 대신 표로 보여 줍니다.

---

## 3. 기능 설명

### 기본 기능 (필수)

| 번호 | 기능 | 화면 | 구현 내용 |
|---|---|---|---|
| F301 | 식단 작성 | `diet-form.html` | 음식 이름 자동완성(↑↓ Enter), 0.5인분 단위 조절, 없는 음식 직접 입력, 저장 전 점수 미리보기 |
| F302 | 식단 조회 | `diets.html`, `diet-detail.html` | 날짜별로 묶은 전체 목록 + 기간·끼니·음식명 필터, **식단 ID로 바로 찾기**, 상세 화면 |
| F303 | 식단 수정 | `diet-form.html?id=` | 기존 값 불러와 수정, 본인 식단만 수정 가능 |
| F304 | 식단 삭제 | 목록·상세 | 확인 모달 후 삭제 |
| F305 | 식단 분석 | `diet-detail.html` | 100점 = 칼로리 40점 + 탄·단·지 비율 60점, 도넛 차트, 개선 코멘트 |
| F306 | 회원 가입 | `signup.html` | 아이디 중복 확인, 비밀번호 확인, 키·몸무게·질환 등 프로필 |
| F307 | 회원 조회 | `mypage.html` | BMI·기초대사량·하루 권장 칼로리·탄단지 목표(g) 계산 |
| F308 | 회원 수정 | `mypage.html` | 비밀번호는 입력할 때만 변경 |
| F309 | 회원 탈퇴 | `mypage.html` | 비밀번호 확인 → **삭제 대신 비활성화(delYn = 'Y')** |
| F310 | 로그인/로그아웃 | `login.html` | 로그인 상태에 따라 상단 메뉴가 바뀜, 비로그인 접근 시 로그인 후 원래 화면으로 복귀 |

#### 분석 점수 계산 (F305)
- 하루 권장 칼로리 = 기초대사량(Mifflin-St Jeor) × 활동량 × 목표 보정(감량 0.85 / 유지 1.0 / 근육 1.1)
- 끼니 기준량 = 하루 권장량 × (아침 25% · 점심 35% · 저녁 30% · 간식 10%)
- 칼로리 점수 40점: 기준량에서 50% 벗어나면 0점
- 비율 점수 60점: 탄·단·지 각 20점, 목표 비율과 20%p 차이 나면 0점
- 목표별 비율: 감량 40:30:30, 유지 50:20:30, 근육 50:30:20, 혈당 관리 40:25:35
- 나트륨: 음식 DB의 나트륨 값으로 끼니 몫(하루 2,000mg 기준)을 넘으면 경고
- 질환 반영: 당뇨 → 탄수화물 경고, 고혈압 → 나트륨·국물 요리 경고

### 추가 기능

| 번호 | 기능 | 화면 | 구현 내용 |
|---|---|---|---|
| F311 | 팔로우/팔로잉 | `people.html` | 팔로우 추가·취소, 전체/팔로잉/팔로워 목록, 맞팔로우 표시 |
| F312 | 챌린지 정보 관리 | `challenges.html` | 등록(종류·목표·기간·설명·이미지)·조회·삭제(만든 사람만) |
| F313 | 챌린지 참여 | `challenge.html` | 참여/취소, **식단 기록으로 날짜별 달성 자동 계산**, 달성률, 참여자 순위 |
| F314 | 게시판 | `board.html`, `post.html`, `post-form.html` | 식단 공유 / 정보 / 질문 / 자유 (community.json의 category), 글 CRUD, 검색, 페이지 나누기, 좋아요, **식단 글에 내 식단 첨부** |
| F315 | 댓글 | `post.html` | 댓글 작성·조회·수정·삭제 (본인 것만) |
| 1차 심화 | 목표 영양소 추천 | `recommend.html` | 그리디 추천(정렬 버그 수정), 분류 제외 옵션, 결과를 식단으로 바로 저장 |

### 심화 기능 (생성형 AI)

| 번호 | 기능 | 화면 | 구현 내용 |
|---|---|---|---|
| F316 | AI 식단 분석 | `coach.html` | ① 브라우저 안 규칙 기반 리포트(하루 합계·부족 영양소·아쉬운 끼니·7일 패턴·**국민건강통계 평균 비교**) ② 같은 데이터를 프롬프트로 만들어 Claude API 호출 |
| F317 | AI 운동 코칭 | `coach.html?mode=exercise` | 초과 칼로리(또는 목표별 기본량)를 MET 공식으로 운동 시간 환산, 질환·나이에 따라 저강도 운동만 추천, 주간 루틴 |

- API 키는 `sessionStorage`에만 두고 탭을 닫으면 사라집니다. 이름·연락처는 프롬프트에 넣지 않습니다.
- 키가 없어도 규칙 기반 리포트는 그대로 동작하고, ‘복사’ 버튼으로 프롬프트를 다른 AI 채팅에 붙여 넣을 수 있습니다.

### 비기능 요구사항

| 번호 | 대응 |
|---|---|
| NF301 사용자 편의성 | 체험 계정 버튼, 끼니 자동 선택(시간대), 자동완성 키보드 조작, 빈 화면마다 다음 행동 안내 |
| NF302 일관성 | 공통 레이아웃(`layout.js`) + 공통 스타일(`common.css`) |
| NF303 응답성 | 해시맵 단건 조회, 입력 즉시 필터·점수 미리보기, 파일 쓰기는 비동기로 화면을 막지 않음 |
| NF304 유효성 검사 | 모든 폼에 필드별 오류 메시지 (Bootstrap `is-invalid`) |
| NF305 구조화 | HTML / CSS / JS 역할별 분리, JS는 core · data · service · pages 계층 |

---

## 4. 화면 구성

| 화면 | 파일 | 설명 |
|---|---|---|
| 소개 / 오늘의 식단 | `index.html` | 비로그인: 서비스 소개 · 로그인: 칼로리·탄단지 진행, 끼니별 기록, 코치 한마디, 7일 그래프 |
| 식단 목록 | `diets.html` | 날짜별 장부형 목록 |
| 식단 작성·수정 | `diet-form.html` | |
| 식단 상세·분석 | `diet-detail.html` | 점수 도장, 항목별 점수, 도넛 차트 |
| 식단 추천 | `recommend.html` | |
| AI 코치 | `coach.html` | 식단 분석 / 운동 코칭 탭 |
| 챌린지 목록·상세 | `challenges.html`, `challenge.html` | |
| 게시판 | `board.html`, `post.html`, `post-form.html` | |
| 사람들 | `people.html` | |
| 로그인·회원가입·내 정보 | `login.html`, `signup.html`, `mypage.html` | |

화면 캡처는 `docs/screenshots/` 에 있습니다.

### 디자인
종이 식단 노트를 모티프로 했습니다. 미색 바탕에 먹색 글씨, 장부처럼 점선으로 나눈 표, 점수는 도장 모양으로 찍습니다.
색은 탄수화물(겨자)·단백질(잎사귀)·지방(토마토) 세 가지만 쓰고, 같은 색을 경고·좋음 표시에도 그대로 씁니다.
제목은 고운바탕, 본문은 Pretendard. Bootstrap은 그리드·모달·콜랩스·폼 검증 상태에 쓰고 겉모습은 `common.css`에서 덮어썼습니다.

---

## 5. 폴더 구조

```
yumyum-coach/
├── index.html · login.html · signup.html · mypage.html
├── diets.html · diet-form.html · diet-detail.html · recommend.html · coach.html
├── challenges.html · challenge.html · board.html · post.html · post-form.html · people.html
├── css/
│   ├── common.css        # 공통 (변수, 메뉴, 버튼, 폼, 표, 도장 …)
│   ├── home.css · account.css · diet.css · community.css · coach.css   # 페이지별
├── db/                   # ★ 데이터 JSON 파일 (userData · diet-data · community · challenges · foods · health-stats)
├── tools/                # 엑셀 → JSON 변환 스크립트 (음식 DB, 국민건강통계)
├── js/
│   ├── core/             # db.js(JSON 읽기·쓰기) · store.js(해시맵·Repo) · util.js · ui.js · layout.js · app.js(시작)
│   ├── service/          # user · diet · food · challenge · board · coach  ← 비즈니스 로직
│   └── pages/            # 화면별 DOM 조작·이벤트
├── docs/screenshots/
└── .vscode/settings.json # Live Server가 db/ 변경을 무시하도록
```

### 브라우저에 두는 값 (LocalStorage)

| 키 | 내용 |
|---|---|
| `nn.users` · `nn.diets` · `nn.posts` · `nn.challenges` | JSON 파일에서 읽은 해시맵 사본 (페이지 이동 간 유지용) |
| `nn.diets.meta` 등 | 묶음 파일의 나머지 키 (`nutritionGoals`, `weeklyStats`) |
| `nn.dirty` | 아직 파일에 쓰지 못한 표 목록 |
| `nn.session` | 로그인한 아이디 |

---

## 6. 한계와 다음 단계
- 비밀번호를 JSON 파일에 평문으로 저장합니다. 프론트 과제 범위라 그대로 두었고, 백엔드 단계에서 해시 처리 예정입니다.
- JSON 파일에 직접 쓰는 기능은 Chrome·Edge에서만 됩니다. 다른 브라우저는 내려받기로 대신합니다.
- 제공된 식단 기록 날짜가 2024~2025년이라 ‘오늘’ 화면은 비어 있습니다. 대시보드에 가장 최근 기록 날짜로 가는 안내가 나옵니다.
- 음식 DB의 일부 항목은 지방·탄수화물 값이 비어 있어 점수가 실제와 다를 수 있습니다.
- 추천은 그리디 근사해입니다. 0-1 배낭 DP, 다중 영양소 목표는 다음 단계로 남겨 둡니다.
