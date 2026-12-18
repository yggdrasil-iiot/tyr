# P4-F B1a: 해석 sidecar 저장 기반

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/sidecar-1/RULES.md`
- 구현: `backend/interpretation_sidecar.py`
- 시험: `scripts/test_p4f_sidecar1.py`

## 1. B 단계 분할

두 설계 자문과 논의한 뒤 B 단계를 아래 순서대로 여덟 개 PR로 나누었다.

| PR | 범위 |
| --- | --- |
| B1a (이번 PR) | 선택형 sidecar, schema 버전 1, 재검증을 거치는 snapshot 묶음 적재, 상태 판별, CAS, 불변성 |
| B1b | 검토 판단과 평가를 담은 schema 버전 2, 백업을 만든 뒤 명시 요청으로만 실행하는 버전 1→2 이관, 검증을 포함한 백업과 복원 |
| B2a | 데이터 준비 화면과 최종 태그 탐색 API(endpoint, closure, 원본 위치 정보, 미해석 항목) |
| B2b | 화면에서의 쟁점 판단·보류, 화면과 모든 반환 파일이 공통으로 쓰는 단일 검토 보고 모델 |
| B3a | 데이터 정의서(스크립트 없는 정적 HTML)와 기계가 읽는 JSON 보고서 |
| B3b | 표준 라이브러리로 작성하는 Excel 비교 시트(모든 값을 문자열 셀로 기록하며 수식은 쓰지 않음) |
| B4a | SI11 이관 내역 저장, S1→S2→S3 연쇄 revision, 이관 근거 산출, 의존 관계 변경 시 재검토 |
| B4b | revision 비교 화면, 격리된 브라우저 수용 시험 실행, 계획 항목 점검 |

별도로 작은 수정 하나를 분리해 둔다. D0 근거 판독기는 해시가 맞지 않는 근거 행을 알리지 않고 버리고 있었다. 버리지 않고 그대로 보고하도록 고친다.

## 2. 결정

D0 채택 근거는 workspace DB에 그대로 둔다. 설계서 9장은 채택 시 정의와 근거를 기존 workspace 트랜잭션 안에서 복사해 pin한다고 정한다. 근거를 sidecar로 옮기면 기존 제출 경로가 sidecar에 의존하게 된다. sidecar는 채택 근거가 아니라 검토 중인 문서를 담는 곳이다. 이에 맞춰 D0 모듈 설명은 바로잡았지만, 이미 불변 기록의 일부인 `STORAGE` 저장값은 바꾸지 않았다.

경로는 설계서 규칙인 `<stem>.interpretations.sqlite3`를 유지한다. sidecar는 처음 생성될 때 옆에 놓인 workspace DB의 절대 경로 지문을 기록한다. 쌍을 복사하거나 옮겼거나, 한 폴더에 `x.sqlite3`와 `x.db`가 함께 있어 다른 DB 옆에서 발견된 sidecar는 `foreign`으로 판정하고 쓰지 않는다.

workspace DB에는 고정 식별자가 없고, 새로 넣으면 기존 DB를 변경해야 한다. 그래서 연결 기준은 경로 지문으로 삼는다. 생성 시점과 매 적재 시점의 workspace revision 및 SHA-256은 출처 기록으로만 남기며, 유효성 판단 조건으로는 쓰지 않는다.

문서는 종류, ID, 버전, digest 네 값으로 식별한다. revision fixture `07-profile-change`에는 이전과 ID·버전은 같지만 digest가 다른 profile이 들어 있다. 둘은 서로 다른 문서로 다루며 어느 쪽도 다른 쪽을 덮어쓰지 않는다.

CAS는 sidecar 전체의 단일 revision으로 처리한다. 모든 쓰기 요청은 자신이 읽은 revision을 함께 보내며, 적재에 성공하면 응답을 idempotency key와 묶어 기록한다. 같은 요청을 다시 보내면 저장해 둔 응답을 그대로 돌려준다. 같은 키에 다른 요청을 실으면 `sidecar.key-reused`로 거부하고, 오래된 revision을 보내면 `sidecar.stale`로 거부한다. 거부된 요청은 아무것도 바꾸지 않는다.

설계서에는 기존 DB를 열 때 DDL을 실행하지 않는다고 적혀 있지만, workspace `Store`는 열 때마다 이미 `CREATE TABLE IF NOT EXISTS`를 실행한다. 따라서 확인 기준을 다음과 같이 정했다. B 단계 코드는 workspace DB에 아무것도 추가하지 않으며, 이 기능을 쓰지 않는 editor는 sidecar를 열지도 만들지도 않는다.

요청 크기 상한은 기존과 같은 2 MiB를 유지하며, 파일 하나당 상한은 512 KiB로 제한한다.

계획의 종료 조건은 해석 기반의 새 채택과 제출 진입을 막아 두고 있다. B 단계에서는 채택이나 제출 진입점을 추가하지 않는다. 기존 D0 단일 endpoint API는 그대로 유지하며 회귀 시험으로 보호한다.

B 단계 범위 밖에서 담당자가 결정할 사안은 세 가지다. Mimir 계약의 비밀값 표시 방식(B 단계는 지정된 필드만 투영하고 payload 바이트를 싣지 않는다는 점만 보장한다), Mimir가 제공할 고정 ID 힌트, 그리고 Bifrost가 이관 결과를 반영하는 방식이다.

## 3. B1a 동작

- API: 상태 조회 `GET /api/interpretations`, 시작 `PUT /api/interpretations-start`, 적재 `PUT /api/interpretations-import` 세 경로를 제공한다.
- 상태 판별 순서: `absent`, `damaged`(SQLite 파일이 아님, 무결성 검사 실패, Tyr sidecar 표식 없음, 메타데이터 없음), `newer`, `older`, `foreign`, `ready` 순으로 확인한다. 상태를 읽는 호출은 파일을 만들지도 바꾸지도 않는다.
- 시작: 같은 폴더에 임시 이름으로 완전한 파일을 만든 뒤 제자리에 연결한다. 시작이 실패하면 sidecar 경로에 파일이 생기지 않는다. 생성 도중 비정상 종료하면 임시 이름의 파일만 남는다. 이미 `ready` 상태인 sidecar에 시작을 다시 요청하면 아무것도 바꾸지 않으며, 그 밖의 상태에서는 409로 거부한다.
- 적재 검증 순서: 상태, 요청 형식, sidecar ID, idempotency key, revision을 차례로 확인한 뒤 해석 반입 검증(역할과 문서 종류 일치 여부, snapshot이 이 bundle과 profile을 pin했는지, digest 일치 여부)을 거친다. 이미 저장된 snapshot이면 새 revision을 올리지 않고 `imported: false`를 돌려준다.
- 불변성과 읽기 검증: 저장된 바이트, 묶음, 기록된 요청은 수정하거나 지울 수 없으며 트리거가 변경 시도를 중단시킨다. 읽을 때마다 저장된 바이트에서 무결성을 다시 계산한다. 더 이상 성립하지 않는 묶음은 버리거나 고치지 않고 `damaged`로 표시해 목록에 남긴다.

## 4. 검증

- oracle 대조: 별도의 AI 검토자가 구현을 보지 않고 규칙, 사례, fixture 문서만 보고 `oracle.json`(26개 사례, 83단계)을 작성했다. 첫 대조에서 24개 사례가 일치했다. 나머지 두 건은 사례 정의 쪽 차이였고 `ORACLE-NOTES.md`에 기록했다. 하나는 끝 줄바꿈만 잘라낸 절단 사례였고, 다른 하나는 규칙에서는 요구하지만 검토자에게 준 출력 형식에서 빠져 있던 응답 필드였다.
- 추가 시험: 이 기능을 쓰지 않는 editor는 폴더에 workspace 파일만 남긴다. 시작과 적재를 실행해도 workspace DB의 테이블, 행, 시나리오는 바뀌지 않는다. 두 창이 같은 revision으로 동시에 적재를 보내면 한쪽만 통과하고 다른 쪽은 `sidecar.stale`로 거부된다. 저장된 행에 시도하는 모든 `UPDATE`와 `DELETE`는 거부된다. sidecar 표식이 없는 SQLite 파일은 `damaged`로 판정하고, 문서를 바꾸지 않고 바이트만 고친 경우도 `damaged`로 판정한다.
- 결함 주입: 15개 결함을 심어 확인했다. 처음에는 13개만 잡혔고, application id 검사 누락과 바이트 해시 재계산 누락 두 건은 이를 다루는 시험이 없어 빠졌다. 시험 두 건을 추가한 뒤에는 15개 모두 잡혔다.
- 전체 CI: 55개 모듈, 시험 1540개, 실패 0.

## 5. 다음

B1b에서 검토 판단과 평가를 schema 버전 2로 추가한다. 이에 따라 백업을 동반한 첫 실제 이관(버전 1→2)과 복원도 B1b에서 시험한다. 계획의 sidecar 항목은 B1b를 마친 뒤 완료로 표시한다.
