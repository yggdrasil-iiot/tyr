# P4-F C4b-1: sidecar schema 4 (editor 문서 저장)

- 날짜: 2026-12-19
- 규칙과 사례: `fixtures/solution-intake/sidecar-4/RULES.md`
- 구현: `backend/interpretation_sidecar.py`, `backend/server.py`
- 시험: `scripts/test_p4f_sidecar4.py`
- 앞 단계: [C4a](P4-F-C4A-CONVERSION-PLAN.md), [B4a](P4-F-B4A-TRANSFERS.md)

## 1. 목적

C4b는 두 PR로 나눈다. 이번 PR인 C4b-1은 해석 sidecar를 schema 4로 올린다. A~C 단계의 editor 문서를 각 문서가 가리키는 스냅샷 집합 옆에 저장한다. 대상은 의미 문맥(2.3.0), 생성 계약(2.3.0~2.7.0, 2.11.0, 2.12.0), 가상 실행(2.10.0, 2.13.0)이다. 각 문서의 검사가 읽는 wire 문서도 같이 저장한다. C4b-2가 이 위에 전환 계획을 저장한다.

## 2. 결정

- 불변 테이블 둘을 추가한다. wire 문서 테이블은 종류, 식별자, 버전을 키로 두고 SHA-256을 함께 저장한다. editor 문서 테이블은 종류, 계약 버전, 식별자, 버전, digest, 문서가 가리키는 스냅샷 digest(의미 문맥은 null), 문서를 저장한 sidecar 리비전을 기록한다. 복원할 때가 아니면 행을 수정하거나 지우지 않는다.
- 각 문서는 저장하기 전에 이미 병합된 검사기로 기존 저장 내용과 대조해 검사한다. sidecar는 문서에 독자 규칙을 덧붙이지 않는다.
- 작업 공간 데이터베이스에는 쓰지 않으며, 작업 공간도 sidecar를 부르지 않는다(MG07).
- 저장된 모든 wire 문서는 wire 문서를 받는 모든 검사의 입력이다. 따라서 wire 문서 하나가 손상되면 저장된 모든 의미 문맥, 생성 계약, 가상 실행의 검사 결과가 `sidecar.input-damaged`가 된다.
- 마이그레이션은 `v<old>-r<revision>-<12 hex>.sqlite3` 이름으로 백업을 먼저 남긴 뒤 schema 1, 2, 3 sidecar를 schema 4로 올린다. 모든 schema 버전을 아우르는 백업 이름 규칙은 `^(v[1-9][0-9]*-)?r[0-9]+-[0-9a-f]{12}\.sqlite3$` 하나다. 복원은 집합, 이관, editor 문서, wire 문서가 모두 온전한 schema 4 백업만 받는다. 이름이 규칙에 맞아도 이전 버전 백업이면 `sidecar.backup-invalid`로 거절한다.
- 이번 분할은 자체 결정이다. C4b-1이 저장과 마이그레이션을 맡고, 전환 계획과 읽기 시 재검사, 중단된 쓰기와 재시도는 C4b-2가 맡는다.

## 3. 동작

`PUT /api/interpretations-editor`는 `sidecarId`, `expectedRevision`, `idempotencyKey`, `document`(base64), `wire`(base64 wire 문서 목록, 최대 32건)를 받는다.

요청은 아래 순서로 검사한다.

1. 상태
2. 요청 형식(`sidecar.request`)
3. `sidecarId`
4. 멱등 키
5. 리비전(`sidecar.stale`)
6. wire 문서(`sidecar.wire-invalid`, `json.invalid`, 같은 키에 다른 바이트가 있으면 `sidecar.wire-conflict`)
7. 문서 종류와 계약 버전(`sidecar.role-mismatch`)
8. 같은 종류, 식별자, 버전의 기존 저장 문서(digest가 같으면 `stored: false`로 아무것도 바꾸지 않고, 다르면 `sidecar.document-conflict`)
9. 참조 대상(`sidecar.context-unknown`, `sidecar.set-unknown`, `sidecar.set-damaged`, `sidecar.contract-unknown`)
10. 문서 자체 검사(그 검사의 거절 코드를 그대로 돌려준다)

문서를 저장하면 리비전이 1 오른다. 상태 응답은 editor 문서 목록에 무결성과 읽기마다 다시 계산한 검사 결과를 담고, wire 문서 목록에 무결성을 담는다. 나중 변화로 저장된 문서의 검사 결과는 바뀔 수 있지만, 저장된 바이트는 바뀌지 않는다.

## 4. 사례

이미 병합된 픽스처와 이번에 만든 변형 4건 위에서 연산 시퀀스 19건을 돌린다. 병합 픽스처는 2.11.0·2.3.0 계약 집합(결정, 의미 문맥, 생성 계약, wire 문서 포함), 2.13.0·2.10.0 가상 실행, 2.3.0 의미 문맥 연쇄다. 새 변형 4건은 같은 키에 본문이 다른 wire 문서, 종류가 빠진 wire 항목, 사유를 고친 생성 계약, 기댓값이 틀린 가상 실행이다.

19건이 다루는 범위는 아래와 같다.

- 의미 문맥, 생성 계약, 가상 실행 순차 저장
- 멱등 재시도와 멱등 키 재사용
- sidecar 없음, 요청 형식 오류, wire 개수 제한
- wire 거절, 문서 거절, 문서 자체 검사 거절
- 알 수 없거나 손상된 집합, 의미 문맥 연쇄, 이전 계약 버전
- 손상된 wire·editor·집합 바이트
- 백업과 복원, schema 3·1 마이그레이션, 더 높은 버전의 sidecar

기존 픽스처 3종(sidecar-1, sidecar-2, transfer-1)은 앞선 schema 3 변경 때와 같이 보고하는 schema 버전 값만 바꿨다.

## 5. 독립 oracle

구현을 읽지 않은 별도 검토자가 규칙과 픽스처 파일만 보고 기대 결과를 작성했다. 첫 대조에서는 16건 가운데 15건이 맞았다.

어긋난 1건은 wire 문서가 손상된 상황이었다. 검토자는 의미 문맥이 그 wire 문서를 찾지 않으므로 의미 문맥 검사 결과를 `ok`로 두었다. 구현은 규칙 2절 10단계가 모든 검사에 wire 문서 전체를 넘기는 대로, 저장된 모든 wire 문서를 모든 검사의 입력으로 본다. 이 내용을 규칙에 한 문장으로 명시했고, 같은 검토자가 그 항목 하나를 고쳤다.

결함 주입 뒤 같은 검토자가 다른 항목은 바꾸지 않고 새 사례 3건과 새 단계 2건의 항목을 추가했다. 19건 모두 맞는다.

## 6. 검증

- 독립 oracle 19건 가운데 19건이 맞는다.
- 시험은 8건이다.
- 결함 주입은 33건 중 처음 24건을 잡았다. 놓친 9건 가운데 8건은 사례(wire 개수 제한, 목록이 아닌 wire 값, 다른 wire 목록으로 재사용한 멱등 키, wire 바이트가 손상된 백업 복원, 의미 문맥과 생성 계약의 자체 검사 거절, 생성 계약 저장 뒤 손상된 집합 읽기)나 시험(문서마다 기록하는 스냅샷 digest 검사)을 보태 모두 32건을 잡는다. 나머지 1건(읽기 시 editor 문서 digest 미검사)은 등가 변이다. 불변 trigger가 SHA-256은 맞고 digest는 다른 바이트의 저장을 막는다.
- 기존 sidecar-1, sidecar-2, transfer, transfer-1 시험이 통과한다.
- 전체 CI: `scripts/ci_run.py` 모듈 73개, 시험 1771건, 실패 0건. `check-ascii-names.sh`와 `validate_contracts.py` 통과.

## 7. 계획 855행

855행은 핀을 단 dry-run 전환 계획, stale 거절, 결과 처리와 영수증, 중단된 쓰기 재시도를 요구한다. C4b-1은 그 아래 저장 기반을 놓았다. 전환 계획이 읽는 문서를 이제 저장하고 읽을 때마다 다시 검사한다. 전환 계획 자체와 stale 거절, 재시도는 C4b-2가 맡고 영수증은 D 단계로 넘긴다. 855행은 미완료로 남긴다.

## 8. 한계

- 픽스처는 합성 데이터이며 제품 지원을 뜻하지 않는다.
- 마이그레이션한 sidecar에는 editor 문서가 없다. 이전에 만든 문서는 자동으로 가져오지 않는다.
- 전환 계획은 아직 저장하지 않는다.
- 이번 변경은 문서를 채택하거나 제출하지 않는다.

## 9. 다음

- C4b-2는 전환 계획을 sidecar에 저장하고(서버가 저장된 문서로 2.16.0 전환 계획을 계산한다), 읽을 때 다시 검사하며(stale), 중단된 쓰기와 재시도를 시험한다. 그다음 계획 855행을 완료 표시한다.
- C5는 화면, 반환 출력, 인수를 더한다.
