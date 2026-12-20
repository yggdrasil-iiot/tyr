# P4-F D3a-2: 저장된 2.16.0 후보 하나의 명시 채택

- 날짜: 2026-12-20
- 규칙과 사례: `fixtures/solution-intake/adoption-216-api/RULES.md`
- 구현: `backend/interpretation_adoption_216.py`, `backend/interpretation_evidence.py`, `backend/interpretation_adoption.py`, `backend/interpretation_chain.py`, `backend/server.py`
- 시험: `scripts/test_p4f_adoption216_api.py`
- 앞 단계: [D3a-1](P4-F-D3A1-ADOPTION-RECORDS.md)

## 1. 목적

D3a-2는 D3a의 두 PR 가운데 두 번째다. 채택 기능 자체를 넣는다. 요청 하나가 해석 sidecar에 저장된 상태가 `candidate`인 전환 계획 하나를 채택한다. 작업 공간 저장 한 번으로 전환 계획의 wire 문서, 불변 채택 기록, 전환 계획 계산에 쓰인 근거 바이트를 함께 기록한다. D3a-1은 이 저장이 쓰는 내용을 작업 공간이 담을 수 있게 만들었다. 제출은 아직 하지 않는다. 채택 문서를 담은 선택은 D3b 전까지 계속 거절한다. 화면은 없으며 경로는 `PUT /api/interpretations-adopt`다(화면은 D4b다).

## 2. 요청

요청은 정확히 네 항목만 받는다.

- `idempotencyKey`: 패턴 `^[a-z][a-z0-9._-]{0,99}$`을 따르는 멱등성 키다.
- `expectedRevision`: 1 이상의 정수다.
- `workspaceSha256`: 호출자가 본 작업 공간의 Tyr digest다.
- `plan`: `kind`, `contractVersion`, `id`, `version`, `digest` 다섯 pin 항목을 담는다. `kind`는 `conversion-plan`이다.

`requestSha256`은 `{plan, workspaceSha256}`의 JCS 형식을 SHA-256으로 계산한 값이다. 멱등성 키와 기대 리비전은 포함하지 않으므로 장애 뒤 재시도해도 같은 요청을 가리킨다.

## 3. 채택하는 것

- closure: 전환 계획 대상의 모든 wire pin과, 그 문서들이 `sourceRef`, `graphRef`, `semanticDefinitionRef`, `targetInstanceRef`로 연쇄 참조하는 모든 문서를 모은 집합이다. 각 문서는 sidecar에 저장된 wire 문서에서 찾는다. 대상은 source 하나만 pin하지만 mapping set은 더 많은 source와 graph를 읽는다. closure가 이를 모두 끌어온다. 합성 시나리오 둘 다 closure가 D1a bundle의 wire 집합과 같다(`g23-temp` 7건, `g211-recipe-a` 15건).
- 작업 공간 행: closure 문서마다 작업 공간에 새 행을 만든다. source 행은 저장된 정의를 그대로 두고 한 줄 메모를 붙인다. 메모에는 전환 계획 `<id> <version>`에서 Tyr 채택 `<key>`로 채택했으며 수동 검토가 아니고, 정의가 채택 당시의 `evidenceRefs`를 유지한다고 적는다. `origin`은 `synthetic`, `capturedAt`은 채택 시각이다. 채택된 행에는 `importRef`가 없다.
- 채택 기록: D3a-1에서 정한 형식(`recordVersion` `2.0.0`, `storage` `workspace-commit`)으로 쓴다.
- 근거 바이트: D0가 만든 채택 근거 테이블에 같은 트랜잭션으로 저장한다. 역할 `snapshot`, `bundle`, `profile`, `context`, `decision-<n>`, `contract`, `run`, `plan` 아래 전달 문서를 넣고, `plan-wire` 아래 sidecar에 저장된 모든 wire 문서의 `[kind, id, version, sha256]` JCS 목록을 넣는다. 채택 기록의 `evidence`는 각 역할의 SHA-256을 적는다.

## 4. 검사 순서

첫 실패에서 요청을 거절하며 아무것도 쓰지 않는다.

1. 형식: 요청 형식이 어긋나면 422 `adoption.request`로 거절한다.
2. 멱등성 키: 같은 키와 같은 `requestSha256`을 담은 채택 기록이 있으면 새 리비전을 만들지 않고 그 채택 결과를 돌려준다. 같은 키로 다른 요청이 오면 409 `adoption.key-conflict`로 거절한다.
3. 작업 공간: 리비전이나 digest가 다르면 409 `adoption.workspace-changed`로 거절한다. 작업 공간 버전이 `2.0.0`이 아니면 422 `adoption.workspace-version`으로 거절한다.
4. sidecar 상태: sidecar가 준비되지 않았으면 409 `sidecar.<state>`로 거절한다.
5. 저장된 전환 계획 읽기: 읽기 전용 연결 하나에서 D1b 빌더와 같은 방식으로 읽는다. 실패하면 422 `evidence.plan-unknown`이나 `evidence.plan-stale`로 거절한다.
6. 후보 상태: 상태가 `candidate`가 아니면 422 `adoption.not-candidate`로 거절한다.
7. closure: 참조 문서가 저장돼 있지 않거나 문서 하나가 두 버전으로 나오면 422 `adoption.closure`로 거절한다.
8. 바이트 일치: 저장된 바이트가 Tyr가 그 문서에 쓰는 바이트와 다르면 422 `adoption.wire-bytes`로 거절한다. 패키지가 전환 계획이 pin한 바이트를 그대로 싣도록 보장한다.
9. 배치 충돌: 문서가 이미 채택 기록에 들어 있으면 409 `adoption.already-adopted`, 작업 공간에 이미 있으면 409 `adoption.document-present`로 거절한다.
10. 인용 산출물: Tyr가 직접 쓰는 id(`manual-`, `import-`, `interp-`)면 422 `adoption.artifact-reserved`, 다른 채택 기록이 가리키는 id면 409 `adoption.artifact-shared`로 거절한다.
11. 새 작업 공간 검사: 설비 행이나 논리 연결 누락처럼 새 작업 공간 검사에 걸리면 422 `adoption.workspace-invalid`로 거절한다. Tyr는 설비도 논리 연결도 새로 만들지 않는다.
12. manifest 사전 검사: D1b 빌더가 채택 뒤 리비전과 digest를 써서 같은 바이트로 2.29.0 manifest를 조립한다. 여기서 `evidence.*` 거절이 나오면 채택도 거절한다. D3b가 채택된 내용만으로 제출을 조립할 수 있게 미리 확인한다.
13. 저장: 작업 공간 저장 한 번으로 작업 공간, 채택 기록, 근거 바이트를 함께 쓴다.

## 5. 결과와 영수증

응답과 모든 재전송 결과는 D0처럼 저장된 채택 기록에서 다시 만든다. D0 결과도 이제 `storage`를 채택 기록에서 읽는다. 영수증 파일 `<database>.adoptions/<key>.json`은 파일이 없거나 내용이 다를 때만 쓴다. 저장 뒤 장애가 나도 같은 요청을 다시 보내면 복구된다. 근거 바이트가 기록된 SHA-256과 맞지 않으면 409 `adoption.evidence-damaged`로 결과를 거절한다.

## 6. 사슬 보고서 표기

기존 해석 사슬 보고서는 채택과 제출 모두 D 단계 전까지 비활성이라고 적었다. 이제 형식을 1.1.0으로 올렸다. `scope.adoption`은 `explicit-one-candidate`로 바뀌고, `scope.submission`을 새로 추가해 `disabled-until-d3b`로 둔다. 안내문의 마지막 문장도 요청마다 저장된 후보 하나를 지정해야 채택되며 제출은 D3b 전까지 비활성이라고 고쳤다. chain-1 규칙, oracle(보고서 14건, 안내문 9건의 단순 문구 변경), 브라우저 인수 스크립트도 함께 갱신했다.

## 7. 사례

합성 시나리오 둘에 사례 37건을 두었다. 기본 채택, 재전송, 다른 요청으로 재전송, 두 번째 멱등성 키, 오래된 리비전, 오래된 digest, sidecar 없음, 차단된 전환 계획, 설비 누락, 논리 연결 누락(g211), 이미 있는 source, 저장 뒤 장애, 영수증 삭제, 채택 뒤 내보내기, 요청 형식과 `plan` pin 변형 10건을 다룬다.

합성 sidecar로는 닿지 않는 거절(참조 누락, 두 버전 충돌, Tyr가 쓰지 않은 바이트, 예약·공유 산출물, manifest 사전 검사, 손상된 근거)은 읽기와 채택 사이에 저장된 wire 문서를 바꾸는 단위 시험으로 다룬다.

## 8. 독립 oracle

별도 검토자가 시험 대상 코드를 보지 않고 규칙, 사례, 픽스처만 보고 기대 결과를 작성했다.

37건 모두 첫 비교에서 일치했다.

## 9. 검증

- 사례 결과는 독립 oracle과 일치한다.
- 단위 시험은 채택 기록, 저장된 근거 바이트, 거절 때 아무것도 쓰지 않는 동작, HTTP 경로를 확인한다.
- 결함 주입: 네 파일에 결함 35개를 넣었고 35개 모두 시험이 잡았다. 처음 실행에서 놓친 3개는 시험 단언을 추가해 잡았다.
- 전체 CI: 79개 모듈, 시험 1814개, 실패 0건.

## 10. 한계

- 제출은 하지 않는다(D3b).
- 화면은 없다(D4b).
- 설비 행이나 논리 연결 행은 새로 만들지 않는다.
- 작업 공간에 이미 들어 있는 문서는 채택할 수 없다. 작업 공간에 이미 있는 mapping set의 두 번째 endpoint는 지원하지 않는다.
- 픽스처는 합성 데이터이며 제품 지원을 뜻하지 않는다.

## 11. 다음

D3b에서 내보내기 거절을 없애고 채택 기록과 근거 바이트로 2.29.0 제출을 조립한다. 계획 877행은 이 PR로 체크한다.
