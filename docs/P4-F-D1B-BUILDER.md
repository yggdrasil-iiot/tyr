# P4-F D1b: sidecar에서 2.29.0 해석 근거 manifest 조립

- 날짜: 2026-12-20
- 규칙과 사례: `fixtures/solution-intake/interpretation-evidence-builder/RULES.md`
- 구현: `backend/interpretation_evidence.py`, `scripts/generate_interpretation_evidence_229.py`
- 시험: `scripts/test_p4f_evidence_builder.py`
- 앞 단계: [D1a](P4-F-D1A-EVIDENCE.md)

## 1. 목적

D1b는 D 단계의 두 번째 PR이다. 해석 sidecar에 저장된 전환 계획 하나를 2.29.0 제안서의 해석 부분으로 바꾸는 빌더를 추가한다. 빌더는 동봉 해석 파일(`data/interp/<evidence id>.json`), 근거 산출물(`evidence/<evidence id>.json`), manifest(`interpretation/0.json`)와 각 제안서 항목을 만든다.

빌더는 채택, 내보내기, 제출을 하지 않는다. wire 문서, wire 근거, 제안서 봉투는 호출자가 넘긴다. 채택은 D3a가, 제출은 D3b가 맡는다. 그때까지 시험과 D1a 생성기 밖에서는 빌더를 부르지 않는다. HTTP 경로도 추가하지 않는다.

## 2. 결정

- 읽기 전용: 빌더는 sidecar를 읽기 전용 연결로 열어 단일 읽기 트랜잭션 안에서 모두 읽는다. sidecar 파일, 리비전, 작업 공간 데이터베이스는 그대로 남는다.
- 순수 함수 공유: 빌더(`from_sidecar`)와 D1a 생성기가 순수 함수 `assemble` 하나를 같이 쓴다. D1a 생성기는 이제 해석 파일과 manifest를 `assemble`로 만든다. `--check`는 D1a fixture를 바이트 단위로 그대로 재현한다. 따라서 D1a 정상 번들은 그 문서들을 빌더가 기록한 결과와 같다.
- Tyr 쪽 검사만 담당: 빌더는 Bifrost가 지원 범위 때문에 거절할 대상(지원 대상, 프로파일), 후보가 아니거나 더는 성립하지 않는 전환 계획, 계획이 고정한 값과 어긋나는 wire 문서만 거절한다. 내용 판단(폐쇄성, 검토 결정, 대응 관계)은 Bifrost에 남긴다.
- 거절 형식: 거절할 때는 sidecar의 거절 타입을 쓰며 상태 422와 코드 하나를 반환한다.
- 전환 계획 바이트 형식: 전환 계획은 RFC 8785 형식으로 저장한다. 동봉하는 계획 바이트도 D1a fixture의 들여쓴 형식이 아니라 RFC 8785 형식이다. 그래서 정상 sidecar 사례의 manifest는 D1a와 `/editor/conversionPlan/sha256` 한 곳만 다르다.

## 3. 읽는 순서

처음 실패하는 항목에서 바로 거절하며 뒤 항목은 검사하지 않는다.

1. sidecar 상태가 `ready`인지 본다. 아니면 `sidecar.<state>`(예: `sidecar.absent`)로 거절한다.
2. 계획 핀에 문자열 멤버가 정확히 다섯 개 있고 종류가 `conversion-plan`인지 본다. 아니면 `evidence.request`로 거절한다.
3. 채택 기록에 `workspaceRevision`(1 이상 정수), `workspaceSha256`(소문자 16진수 64자리), `idempotencyKey`만 정확히 들어 있는지 본다. 아니면 `evidence.request`로 거절한다.
4. 핀의 digest로 저장된 전환 계획이 있고 그 안의 핀 멤버가 요청 핀과 같은지 본다. 아니면 `evidence.plan-unknown`으로 거절한다. 저장된 계획 바이트가 손상됐으면 `evidence.plan-stale`로 거절한다.
5. 저장된 전환 계획이 현재 저장된 문서들 기준의 sidecar 계획 검사를 통과하고, 읽은 모든 문서가 온전한지 본다. 아니면 `evidence.plan-stale`로 거절한다.

통과하면 저장된 바이트 그대로 동봉 문서를 모은다. 스냅샷 묶음(스냅샷, 번들, 프로파일), 의미 문맥, 체인 순서의 검토 결정, 생성 계약, 가상 실행, 전환 계획이다.

## 4. 조립 순서

동봉 문서를 모아 아래 순서로 검사한다.

1. 채택 기록 형식을 다시 확인한다. 어긋나면 `evidence.request`로 거절한다.
2. 대상 생성 계약이 2.3.0 `mapping` 형식이거나 2.11.0 `source` 형식인지 본다. 아니면 `evidence.subject-unsupported`로 거절한다.
3. 전환 계획이 후보 상태인지 본다. 아니면 `evidence.not-candidate`로 거절한다.
4. 프로파일을 검사한다. 스냅샷 `contractVersion`이 1.1.0이고, `supports` 목록이 비어 있지 않으며 모든 항목의 `inputFormats`가 정확히 `["synthetic"]`이어야 한다. 아니면 `evidence.profile-unsupported`로 거절한다.
5. 기준을 검사한다. 정렬된 행의 SHA-256이 계획의 `body.basis.workspace`와 같아야 한다. 다르면 `evidence.plan-stale`로 거절한다.
6. 대상을 검사한다. 계획 대상의 모든 wire 핀이 요청 wire에 고정된 SHA-256으로 들어 있어야 한다. 아니면 `evidence.target`으로 거절한다.
7. 계획 입력을 검사한다. 계획이 읽은 저장 wire 문서 가운데 요청에도 함께 실린 문서는 모두 SHA-256이 같아야 한다. 다르면 `evidence.plan-inputs`로 거절한다. 계획이 읽지 않은 wire 문서나 제안서가 싣지 않은 계획 입력은 허용한다.

검사를 통과하면 파일을 만든다. 근거 산출물에는 `origin`을 `synthetic`, `capturedAt`을 호출자가 넘긴 값, `scope`를 wire 문서들의 정렬된 장비 ID 목록으로 적는다. manifest ID는 `interp-<idempotencyKey>`이다.

## 5. 싣지 않는 것

아래 문서는 동봉하지 않는다.

- `previousContextRef`가 가리키는 이전 의미 문맥은 싣지 않는다. 현재 의미 문맥의 digest가 이를 고정하며 전환 계획의 작업 공간에도 들지 않는다.
- 엔드포인트 평가, 전송 기록, 다른 스냅샷의 문서는 싣지 않는다.

## 6. 사례

D1a의 두 시나리오 `g23-temp`와 `g211-recipe-a`를 바탕으로 사례 31건을 두었다. sidecar 사례는 새 작업 공간 데이터베이스에 표준 초기화를 돌린 뒤 조립 요청 하나를 보낸다. assemble 사례는 동봉 문서 하나를 바꾼 채 `assemble`을 직접 부른다.

결과는 조립 4건과 거절 27건이다.

- 조립(4건): 정상 시나리오 2건, 계획 입력 하나를 뺀 요청 1건, 미포함 항목이 있는 가상 실행 1건이다.
- 거절(27건): `evidence.request` 7건, `evidence.not-candidate` 4건, `evidence.plan-unknown` 3건, `evidence.plan-stale` 3건, `evidence.profile-unsupported` 4건, `evidence.subject-unsupported` 2건, `evidence.target` 2건, `evidence.plan-inputs` 1건, `sidecar.absent` 1건이다.

사례는 아래 묶음으로 나뉜다.

- sidecar 없음.
- 계획 핀: 종류, digest 누락, 미등록 digest, 버전, ID.
- 채택 기록: 키, 리비전, 여분 멤버, SHA-256, 잘못된 채택 기록과 미등록 계획이 겹친 사례(`evidence.request`로 거절해야 한다).
- 후보: 비후보 계획 2건, 2.11.0 graph 계약, 다른 2.3.0 계약.
- 바이트 변조: wire 바이트와 전환 계획 바이트.
- 대상: 누락, 변경.
- 계획 입력: 변경, 누락.
- 프로파일: 다른 형식, 빈 목록, 혼합 형식, 스냅샷 버전.
- 의미 문맥 digest.
- 전환 계획 형식과 상태.
- 미확인 범위가 있는 가상 실행.

## 7. 독립 oracle

별도 검토자가 시험 대상 코드를 보지 않고 규칙, 사례, fixture만 읽고 기대 결과를 작성했다. 첫 비교에서 초기 29건이 모두 일치했다. 결함 주입 뒤 사례 2건을 추가했고, 같은 검토자가 그 2건만 덧붙였는데 둘 다 일치했다.

## 8. 검증

- 독립 oracle: 31건 중 31건 일치한다.
- 시험: 4개 항목을 확인했다(oracle 사례, 읽기 전용 검사, 조립 번들의 Tyr 2.29.0 preflight 무오류 통과, D1a 생성기의 빌더 사용).
- 결함 주입: 결함 28건을 모두 잡았다. 첫 실행에서 놓친 2건(혼합 입력 형식 프로파일, 계획 조회 전 채택 기록 확인)은 사례 `profile-mixed`와 `adoption-first`를 더해 잡았다.
- 전체 CI: `scripts/ci_run.py` 모듈 77개, 시험 1799개, 실패 0건이다. `check-ascii-names.sh`와 `validate_contracts.py`도 통과했다.

## 9. 계획 875행과 876행

875행은 선택형 wire 버전, 출처·검토 결정·전환·정규 후보 근거를 담은 manifest, 제출 범위, 앱 간 코드 공유 없는 독립 구현을 요구한다. D1a가 wire 버전, manifest, 제출 범위를 정의했고, D1b가 sidecar에서 manifest를 조립한다. Bifrost는 자체 schema 사본을 묶어 자체 코드(D2a, D2b)로 구현했다. 따라서 875행을 완료로 표시한다.

876행은 Bifrost의 참조, 무결성, 지원 규칙, 미해결·손실, 기존 타입·의미 검사와 미지원 항목 거절을 요구한다. 원본 제품의 정상 동작이나 실시간 동작을 게이트 PASS로 내세우지 말라는 조건도 담는다. Bifrost D2a가 참조, 무결성, 미지원 버전 거절을 맡았고, D2b가 2.28.0과 같은 기본 타입 검사 뒤에 폐쇄성, 가상 실행 기록, 계획 축, 상태, 생성 계약과 wire 매핑 대조를 맡았다. PASS는 제품 지원으로 다루지 않는다. 따라서 876행도 완료로 표시한다.

## 10. 한계

- fixture는 합성 데이터이며 제품 지원을 뜻하지 않는다.
- 아직 채택, 제출, 승인 동작은 없다.
- HTTP에서는 빌더를 부를 수 없다.
- 지원 대상 형식은 둘뿐이다.
- 이전 의미 문맥은 동봉하지 않는다.

## 11. 다음

D3a는 2.16.0 후보 하나를 작업 공간에 채택한다. 작업 공간 리비전과 SHA-256을 담은 채택 요청을 받아 sidecar의 wire 문서를 작업 공간으로 옮기고, 작업 공간 커밋에서 sidecar 영수증을 다시 만든다. D3b는 이 빌더가 만든 manifest를 실어 제출한다.
