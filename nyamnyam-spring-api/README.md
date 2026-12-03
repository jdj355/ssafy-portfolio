# 🥗 냠냠코치 — REST API (Framework Back)

> SSAFY 16기 Java Track · 관통 프로젝트 **Framework(Back)** (7회차) · 서울 17반 김태현, 전동재

Spring Boot, MyBatis, MySQL을 사용해 회원과 식단 관리의 기본 흐름을 공부하는 REST API 프로젝트입니다.
Swagger에서 요청을 보내고 JSON 응답을 확인합니다. 별도의 웹 화면은 포함하지 않습니다.

## 1. 구현 기능

| 구분 | 기능 |
|---|---|
| 회원 | 가입, 로그인, 로그아웃, 내 정보 조회·수정, 탈퇴 |
| 음식 | 이름 검색, 상세 조회 |
| 식단 | 등록, 내 목록 조회, 상세 조회, 수정, 삭제 |
| 분석 | 식단의 영양소 합계, 탄수화물·단백질·지방 열량 비율과 점수 계산 |
| 질환 | 회원 프로필에서 선택할 질환 목록 조회 |

로그인은 HttpSession으로 유지합니다. 회원탈퇴 시 해당 회원의 식단도 삭제됩니다.
복잡한 입력 검증과 별도 예외 처리 클래스는 생략하고, 로그인 여부와 없는 식단 확인 등 기본 조건만 처리합니다.

## 2. 준비 사항

- JDK 17 이상
- MySQL 8.x
- STS 또는 IntelliJ
- SQL 실행 도구: MySQL Workbench 등

## 3. MySQL 데이터 준비

같은 MySQL 서버에서 다음 순서로 SQL 파일 전체를 실행합니다.

| 순서 | 파일 | 설명 |
|---|---|---|
| 1 | `sql/01-schema.sql` | `nyamnyam_framework` DB와 기본 테이블 생성 |
| 2 | `sql/02-foods.sql` | 원본 음식 14,751건 등록. 이번 예시 데이터만 사용할 때는 생략 가능 |
| 3 | `03-sample-data.sql` | 별도로 제공된 JSON 예시 데이터 등록 |

`03-sample-data.sql`은 별도로 받은 SQL 파일입니다. 프로젝트의 `sql` 폴더에 넣어 관리해도 됩니다.
DB와 테이블을 이미 만들었다면 1번을 다시 실행할 필요는 없습니다.
**3번은 재실행하면 예시 데이터가 중복 추가되므로 한 번만 실행하세요.**

예시 SQL에 포함된 데이터:

- 식단 9개, 음식 23개, 식단과 음식 연결 24개
- 챌린지 5개, 게시글 3개, 댓글 5개
- 영양 목표와 주간 통계 각 1개
- 예시 회원: `sample01` / `study1234`

같은 아이디의 회원이 이미 있으면 기존 정보와 비밀번호를 유지합니다.
식단은 기본적으로 `sample01`에 연결됩니다.
**챌린지·커뮤니티·영양 목표·주간 통계는 DB 저장만 지원하며, 해당 기능의 Java API는 아직 없습니다.**

## 4. DB 연결 설정

`src/main/resources/application.properties`를 본인 MySQL 환경에 맞게 수정합니다.
간단하게 직접 값을 지정하려면 아래 설정을 사용하세요.

```properties
spring.application.name=nyamnyam-framework
server.port=8080

spring.datasource.driver-class-name=com.mysql.cj.jdbc.Driver
spring.datasource.url=jdbc:mysql://localhost:3306/nyamnyam_framework?connectionTimeZone=Asia/Seoul&characterEncoding=UTF-8
spring.datasource.username=root
spring.datasource.password=본인_MySQL_비밀번호

spring.sql.init.mode=never

mybatis.mapper-locations=classpath:mappers/*.xml
mybatis.type-aliases-package=com.ssafy.diet.model.dto
mybatis.configuration.map-underscore-to-camel-case=true

logging.level.com.ssafy.diet.model.dao=DEBUG

springdoc.swagger-ui.path=/swagger-ui.html
springdoc.swagger-ui.tags-sorter=alpha
server.servlet.session.timeout=30m
```

- `localhost:3306`: MySQL 서버 주소와 포트
- `nyamnyam_framework`: SQL을 실행한 DB 이름
- `root`: 실제 MySQL 계정
- `본인_MySQL_비밀번호`: 실제 비밀번호로 바꿉니다.

`spring.sql.init.mode=never`이므로 프로그램 실행 시 SQL 파일을 자동으로 실행하지 않습니다.
DB와 테이블은 앞 단계에서 직접 만들어야 합니다.
설정 파일은 UTF-8로 저장하세요. 한글 주석이 깨졌다면 삭제하거나 다시 입력해도 됩니다.

## 5. 실행 방법

### STS에서 실행

1. `File → Import → Maven → Existing Maven Projects`를 선택합니다.
2. `pom.xml`이 있는 프로젝트 폴더를 선택합니다.
3. Maven 의존성 다운로드가 끝날 때까지 기다립니다.
4. `DietApplication.java`를 `Run As → Spring Boot App`으로 실행합니다.
5. http://localhost:8080/swagger-ui.html 에 접속합니다.

### JAR로 실행

1. 설정이나 Java 소스를 수정했다면 `build.cmd`를 실행합니다.
2. 빌드 성공 후 `run.cmd`를 실행합니다.
3. Swagger 주소로 접속합니다.

`run.cmd`는 `dist/nyamnyam-framework-1.0.0.jar`를 실행합니다.
수정한 설정을 반영하려면 반드시 다시 빌드해야 합니다.
원래의 `${NYAM_DB_PASSWORD:ssafy}` 같은 환경변수 설정을 유지한 경우에는 `run.cmd`의 DB 설정도 확인하세요.
위 예시처럼 직접 값을 적으면 해당 환경변수 대신 파일에 적은 값을 사용합니다.

## 6. Swagger에서 기능 확인

각 API를 펼친 뒤 `Try it out`을 누르고 값을 입력한 다음 `Execute`를 누릅니다.

### ① 로그인

`POST /api/users/login`

```json
{
  "userId": "sample01",
  "password": "study1234"
}
```

응답 코드가 `200`이면 성공입니다. 기존 계정이면 기존 비밀번호를 사용하세요.
같은 브라우저에서 다음 요청을 보내면 세션 쿠키로 로그인 상태가 유지됩니다.

### ② 내 식단 목록 확인

`GET /api/diets`

예시 SQL을 한 번 실행한 새 예시 계정이라면 식단 9개가 조회됩니다.
응답의 `id`를 식단 상세·수정·삭제·분석 요청에 사용합니다.
DB에서 생성한 번호는 JSON 파일의 번호와 다를 수 있습니다.

### ③ 음식 검색

`GET /api/foods?keyword=현미밥`

검색 결과의 `foodId`를 확인합니다. 검색어가 없으면 앞의 30건을 반환합니다.

### ④ 식단 등록

`POST /api/diets`

```json
{
  "date": "2026-11-13",
  "type": "점심",
  "foods": [
    {"foodId": 1, "amountG": 150}
  ]
}
```

`foodId`의 1은 예시이므로 **음식 검색 결과에 있는 실제 번호로 변경하세요.**
식사 유형은 아침·점심·저녁·간식을 사용하고, 음식은 한 개 이상 입력합니다.
같은 음식 번호는 한 식단에 한 번만 넣고, 섭취량은 양수로 소수 둘째 자리까지만 입력합니다.
회원 아이디는 세션에서 가져오므로 식단 등록 JSON에 넣지 않습니다.

### ⑤ 상세와 분석 확인

- `GET /api/diets/{id}`: 음식·섭취량·영양소 확인
- `GET /api/diets/{id}/analysis`: 영양소 합계와 점수 확인

`{id}`에는 목록이나 등록 응답에서 받은 식단 번호를 넣습니다.

## 7. API 목록

| 기능 | 메서드 | 주소 |
|---|---|---|
| 회원가입 | POST | `/api/users` |
| 로그인 | POST | `/api/users/login` |
| 로그아웃 | POST | `/api/users/logout` |
| 내 정보 조회 | GET | `/api/users/me` |
| 내 정보 수정 | PUT | `/api/users/me` |
| 회원탈퇴 | DELETE | `/api/users/me` |
| 질환 목록 | GET | `/api/diseases` |
| 음식 검색 | GET | `/api/foods?keyword=검색어` |
| 음식 상세 | GET | `/api/foods/{id}` |
| 식단 등록 | POST | `/api/diets` |
| 내 식단 목록 | GET | `/api/diets` |
| 식단 상세 | GET | `/api/diets/{id}` |
| 식단 수정 | PUT | `/api/diets/{id}` |
| 식단 삭제 | DELETE | `/api/diets/{id}` |
| 식단 분석 | GET | `/api/diets/{id}/analysis` |

식단 수정은 등록과 동일한 형태로 날짜·유형·음식 목록 전체를 보냅니다.
회원정보 수정도 프로필 전체를 보내며, 비밀번호를 빈 문자열로 보내면 기존 비밀번호를 유지합니다.
요청 예시는 프로젝트의 `requests.http`에서도 확인할 수 있습니다.

## 8. 코드 읽는 순서

```text
Swagger에서 JSON 요청
  → Controller: 요청과 세션 처리
  → Service: 기능 처리와 영양소 계산
  → DAO: MyBatis가 구현하는 인터페이스
  → Mapper XML: SQL 실행
  → MySQL: 저장·조회
  → JSON 응답
```

DTO는 네 개만 사용합니다.

| DTO | 역할 |
|---|---|
| User | 회원 정보 |
| Food | 음식과 기준 영양소 |
| Diet | 식단 정보와 음식 목록 |
| DietFood | 식단에 포함된 음식과 섭취량 |

식단 등록을 공부할 때는 `DietRestController.create` → `DietServiceImpl.create` → `DietDao.insert` → `dietDaoMapper.xml` 순서로 읽으세요.
요청과 응답에 같은 DTO를 사용하며 Service 인터페이스와 구현 클래스는 교재 구조를 유지했습니다.
`@Transactional`은 식단과 음식 연결 등 여러 SQL을 한 작업으로 처리하는 곳에 사용합니다.

## 9. 분석 데이터의 기준

- 원본 음식 데이터에 기준 중량이 없어 100g으로 가정했습니다.
- 새 예시 JSON도 중량이 없어 기준 중량과 섭취량을 모두 100g으로 저장합니다.
- 계산식: `기준 영양소 × 섭취량 ÷ 기준 중량`
- 점수 기준: 탄수화물 55 : 단백질 20 : 지방 25
- 영양소가 누락된 음식은 알려진 값만 합산하고 점수는 `null`로 반환합니다.
- 주간 통계 예시는 식단에서 다시 계산하지 않고 JSON 값을 그대로 저장합니다.
- 키·몸무게·질환은 프로필 저장용입니다. 개인 맞춤 추천과 AI 기능은 없습니다.

## 10. 자주 발생하는 문제

| 현상 | 확인할 내용 |
|---|---|
| `Unknown database 'nyamnyam_framework'` | 같은 MySQL 서버에서 `01-schema.sql` 전체를 먼저 실행했는지 확인 |
| `Access denied for user` | MySQL 계정·비밀번호·접속 권한 확인 |
| `Communications link failure` | MySQL 실행 여부와 서버 주소·포트 확인 |
| 8080 포트 사용 중 | 기존 서버 종료 또는 `server.port` 변경 |
| API 응답이 401 | 같은 브라우저에서 먼저 로그인. 서버 재시작 후에는 다시 로그인 |
| 식단 목록이 비어 있음 | 예시 SQL 실행 여부와 로그인한 회원 아이디 확인 |
| 수정한 설정이 적용되지 않음 | 서버 재시작. JAR 실행이면 `build.cmd`로 다시 빌드 |

## 11. 검증 정보

기본 학습판은 빌드와 기본 API 검사 31개를 통과했습니다.
예시 SQL은 MySQL 8에서 행 개수, 한글·줄바꿈, 음식 영양소 값과 외래 키 연결을 확인했습니다.
Windows 실행 스크립트는 검증에 사용한 Linux 환경에서 직접 실행하지 않았습니다.

## 참고 문서

- [`docs/학습판_README.md`](./docs/학습판_README.md) — 기능을 줄인 학습판 설명과 `run.cmd` 실행 방법
- [`docs/검증결과.md`](./docs/검증결과.md) — 기능 검증 결과
