# 냠냠코치 — 기본 기능 연결 학습판

**회원 CRUD·로그인·로그아웃, 식단 CRUD·분석만 연결한 간단한 버전입니다.**
요청 → Controller → Service → DAO → Mapper XML → DB 순서로 읽으면 됩니다.

## 이전 버전에서 줄인 것

- DTO 13개 → **User, Food, Diet, DietFood 4개**
- 요청/응답/DB에 같은 DTO 사용. DTO 복사 코드 삭제
- 별도 분석 Service 삭제 → DietServiceImpl의 analyze 메서드에서 계산
- 분석 응답은 `Map<String, Object>` 사용
- 별도 예외 클래스, 전역 예외 처리, 공통 오류 DTO 삭제
- 복잡한 날짜·범위·중복·소수 자릿수 검증 삭제
- 음식 Service를 DietService에 합침

로그인 여부와 없는 식단 확인 정도의 간단한 `if`만 남겼습니다.
**정상적인 입력으로 기본 기능을 연결하며 공부하는 버전입니다.** 잘못된 입력/DB 오류는 Spring 기본 오류로 표시됩니다.
사용자 요청에 따라 명세서의 요청/응답 DTO 분리와 일관된 오류 응답 규칙은 이 학습판에서 생략했습니다.

## 실행

1. JDK 17 이상과 MySQL 8.x를 준비합니다.
2. Workbench에서 `sql/01-schema.sql` → `sql/02-foods.sql`을 전체 실행합니다.
3. `run.cmd`를 메모장으로 열고 DB 계정/비밀번호를 수정합니다. 기본값 `root / ssafy`.
4. `run.cmd`를 실행합니다.
5. http://localhost:8080/swagger-ui.html 에 접속합니다.

DB 이름은 `nyamnyam_framework`이며 이전 완성판과 같습니다. 이전 완성판 SQL을 이미 실행했다면 다시 만들 필요 없습니다.
기존 서버가 켜져 있다면 종료 후 실행하세요. 기본 포트가 8080으로 같습니다.
새 폴더에 압축을 풀어 사용하세요. 이전 복잡한 버전 위에 덮어쓰면 삭제한 클래스가 남을 수 있습니다.

### STS에서 소스 실행

`File → Import → Maven → Existing Maven Projects` → 이 폴더 선택.
`application.properties`의 DB 설정 수정 → `DietApplication.java`를 Spring Boot App으로 실행합니다.
코드를 수정한 뒤 JAR로 실행하려면 `build.cmd` → `run.cmd` 순서입니다.
별도 Maven 설치 없이 `mvnw.cmd`를 사용합니다. 첫 빌드에는 인터넷이 필요합니다.

## DTO 4개

| DTO | 담는 것 |
|---|---|
| User | 아이디·비밀번호·이름·키·몸무게·질환 등 |
| Food | DB에 있는 음식 이름과 기준 영양소 |
| Diet | 식단 번호·회원·날짜·식사 유형·음식 목록 |
| DietFood | 선택한 음식 번호·섭취량, 조회 시 음식 이름·영양소 |

**식단 입력:** Diet에는 date/type/foods만, 각 DietFood에는 foodId/amountG만 넣습니다.
**식단 응답:** 같은 DTO에 id/userId/음식 이름/영양소가 채워져 돌아옵니다.
User의 password는 저장과 로그인에 사용하고, 조회 응답에는 null로 돌려줍니다.

## 실습 순서

Swagger에서 아래 JSON을 복사해 입력하면 됩니다. 같은 브라우저에서는 로그인 세션이 유지됩니다.

### 1. 회원가입 — POST /api/users

```json
{
  "userId": "ssafy01",
  "password": "study1234",
  "name": "김싸피",
  "age": 25,
  "height": 170,
  "weight": 65,
  "smoking": "N",
  "drinking": "N",
  "diseaseList": ["고혈압"],
  "address": "서울"
}
```

다른 아이디로 가입할 때 userId를 바꾸세요. 질환이 없으면 빈 배열 `[]`을 보냅니다.

### 2. 로그인 — POST /api/users/login

```json
{"userId":"ssafy01", "password":"study1234"}
```

### 3. 음식 검색 — GET /api/foods?keyword=김밥

검색 결과의 foodId를 확인합니다. 검색어 없이 요청하면 앞의 30건을 보여줍니다.
음식은 DB에 저장된 데이터에서 선택하며 별도의 음식 등록 기능은 없습니다.

### 4. 식단 작성 — POST /api/diets

```json
{
  "date": "2026-11-13",
  "type": "점심",
  "foods": [
    {"foodId":1, "amountG":150},
    {"foodId":2, "amountG":100}
  ]
}
```

음식은 1개 이상, 같은 음식은 한 번만 넣으세요. 섭취량은 양수이며 소수 둘째 자리까지만 입력하세요.
식사 유형은 아침/점심/저녁/간식으로 사용합니다. 날짜는 실제 존재하는 yyyy-MM-dd 날짜를 입력하세요.
분석은 Service에서 처리하며, 사용자 입력의 영양소 값은 저장하지 않습니다.

### 5. 조회·수정·삭제

등록 응답의 id를 아래 `{id}`에 넣습니다. 수정은 date/type/foods 전체를 보냅니다.

| 기능 | 메서드 / 주소 |
|---|---|
| 내 식단 목록 | GET /api/diets |
| 상세 | GET /api/diets/{id} |
| 분석 | GET /api/diets/{id}/analysis |
| 수정 | PUT /api/diets/{id} |
| 삭제 | DELETE /api/diets/{id} |
| 내 회원정보 | GET /api/users/me |
| 회원정보 수정 | PUT /api/users/me |
| 회원탈퇴 | DELETE /api/users/me |
| 로그아웃 | POST /api/users/logout |
| 질환 목록 | GET /api/diseases |

회원정보 수정은 가입 때처럼 프로필 전체를 보냅니다. password를 `""`로 보내면 기존 비밀번호를 유지합니다.
회원탈퇴는 회원의 식단도 함께 지웁니다.
등록 201, 일반 조회/수정 200, 삭제/로그아웃 204입니다. 상세 식단이 없으면 404, 로그인하지 않았으면 401입니다.
`requests.http`에도 요청 예제가 들어 있습니다.

## 코드 읽는 순서

식단 등록 한 기능부터 다음 순서로 따라가세요.

1. `DietRestController.create`: JSON을 Diet로 받고 세션에서 userId를 넣음
2. `DietServiceImpl.create`: 식단 저장 → 음식 저장 순서로 DAO 호출
3. `DietDao.insert`: MyBatis가 구현해 주는 인터페이스
4. `dietDaoMapper.xml`의 `insert`: 실제 INSERT 실행
5. `useGeneratedKeys`가 DB의 새 번호를 Diet.id에 넣음
6. Controller가 저장 결과를 JSON으로 반환

`@Transactional`은 식단과 음식 저장을 한 번에 처리하기 위해 남겼습니다.
Service 인터페이스와 구현 클래스는 교재의 구조 그대로입니다.
`@Mapper`, 생성자 주입, `@RestController`, `@RequestBody`, `@PathVariable`이 주요 학습 문법입니다.

## 음식 데이터와 분석

원본 ZIP의 음식 14,751건을 사용합니다. 원본에 기준 중량이 없어 **100g으로 가정**했습니다.
Food의 referenceAmountAssumed와 분석의 dataNote로 이를 표시합니다.
영양소 × 섭취량 / 기준 중량으로 환산합니다. 점수는 기존 탄55:단20:지25 공식을 유지했습니다.
원본에 NULL 영양소가 있는 음식은 알려진 값만 합산하고 점수는 null로 반환합니다.
키·몸무게·질환은 프로필 저장용이며 개인 맞춤 분석이나 AI는 구현하지 않았습니다.

## 검증

`docs/검증결과.md` 참고. Python이 있다면 실행 중인 서버에 다음 명령으로 기본 흐름을 확인할 수 있습니다.

```text
python scripts/basic-check.py http://localhost:8080
```

평소 공부할 때는 scripts를 읽지 않고 Controller/Service/DAO/XML만 보셔도 됩니다.
