# P4-F editor 2.3.0 의미 문맥 계약

- 날짜: 2026-12-18
- 스키마: `editor-contracts/2.3.0/semantic-context.schema.json`, `editor-contracts/2.3.0/common.schema.json`
- 검사기: `backend/interpretation_contracts_23.py`
- 규칙: `fixtures/solution-intake/semantic-context-2.3.0/RULES.md`
- 시험: `scripts/test_p4f_context23.py`

## 1. 범위와 나눈 이유

MVP-PLAN 단계 A의 `SemanticContextContract`/`GenerationContract` 항목은 PR 세 건으로 나누어 진행한다.

1. 이번 작업: 의미 문맥.
2. 매핑 조립 생성 계약(`source-definition`, `semantic-definition`, `target-instance`, `mapping-set`): [P4-F 2.3.0 생성 계약](P4-F-GENERATION-2.3.0.md).
3. 그래프, 템플릿, 레코드 조립 생성 계약(`value-graph`, `mapping-template`, `template-application`, `record-mapping`).

이 항목은 세 번째 PR을 병합한 뒤에 체크한다. 별도 AI 검토자 두 명의 읽기 전용 설계 검토에서 snapshot에 묶이지 않는 문맥, 인라인 확인 기록, wire 파일의 바이트 단위 검사, 2.2.0을 그대로 두는 별도 진입점, 선언 대신 검사기가 계산하는 검사 결과라는 방향에 합의했다.

## 2. 의미 문맥 한 건이 담는 것

의미 문맥 한 건은 wire `semantic-definition`의 leaf 멤버 하나를 가리킨다. 대상은 pin(`kind`, `id`, `version`, 원본 바이트 SHA-256)과 멤버 경로(멤버 단계, 각 `StructureArray` 뒤의 인덱스 단계)로 지정한다.

담는 항목은 다음과 같다.

- 업무 정의: 멤버가 현장에서 뜻하는 바.
- 식별 기준: 대상 단위 종류(예: 라인 하나). 특정 설비 결합은 나중 생성 계약에서 한다.
- 작업 범위: `work-order`, `shift`, `batch`, `lifetime`, `unscoped`, 설명 문구를 동반하는 `other`, `unknown`.
- 관측 방식: `instantaneous`, `cumulative`, `interval`, `not-applicable`, `unknown`.
- 기간: 누적값 시작점 또는 관측 구간.
- 수량 분류: `total`, `good`, `rejected`, `not-a-quantity`, `unknown`.
- 유효성: 결측치 의미(`error`, `no-value`, `unknown`)와 미정의 코드 의미(`error`, `unknown-state`, `not-applicable`, `unknown`).
- 코드 사전: 코드, 의미, 우선순위(선택).

문맥은 snapshot에 묶이지 않아 여러 제품과 snapshot에서 함께 쓸 수 있다. 이전 문맥 참조를 두어 개정을 chain으로 잇는다.

## 3. 확인 기록

각 항목은 확인 기록을 담는다. 검토자가 없는 `unknown`, 또는 `declared-by-reviewer`와 검토자, 사유, 시각, 근거 참조를 적은 `confirmed`·`disputed` 가운데 하나다. 이 기록은 검토자의 로컬 선언이다. 근거일 뿐 증명이나 승인이 아니다. 근거 참조는 검사기가 읽지 않는 자유 문자열이다.

값이 `unknown`이면 `confirmed`로 둘 수 없고, 값이 `unknown`이 아니면 미확인 상태로 남길 수 없다. 기존 `review-decision` 2.0.0은 snapshot을 요구하고 snapshot 항목만 가리키므로 쓰지 않았다.

검사기는 업무 상태와 미확인 항목 목록을 보고한다. 업무 상태는 멤버에 필요한 모든 항목이 `confirmed`일 때만 `confirmed`, 하나라도 `disputed`이면 `disputed`, 나머지는 `unknown`이다. 2.2.0의 자유 목록 `unconfirmed`는 저장하지 않고 이 결과에서 도출한다.

## 4. 검사 규칙

검사는 아래 순서로 진행한다.

1. 문서 자체: `kind`, 버전(`2.3.0`만 허용), 숫자 규칙, 스키마, digest.
2. wire 파일: 누락, SHA-256 불일치, 식별 정보 불일치, `schemaVersion`에 맞는 wire 스키마 없음, wire 스키마 위반.
3. 멤버 경로: 정확히 하나의 leaf에 도달해야 한다.
4. 항목 규칙: 값의 미상 여부와 확인 상태의 일치, `other` 작업 범위의 설명 문구 필수, 상태가 아닌 숫자 멤버에만 `total`·`good`·`rejected` 허용, 숫자 측정 멤버에 `not-applicable` 관측 금지, 상태 멤버의 코드 사전 필수, 코드 사전의 멤버 타입 일치·유일성·멤버 범위 내 위치·우선순위 전체 부여(모두 다름) 또는 전체 생략.
5. chain 검사.

멤버가 같은 `semanticId` URI를 유지하는 동안 알려진 값을 다른 알려진 값으로 바꾸는 의미 변경은 거부한다. 새 의미에는 새 URI가 필요하며 정의 버전 변경만으로는 부족하다. 값이 알려지거나 확인 기록만 바뀌는 일은 의미 변경이 아니다. 코드는 `RULES.md`에 정리했다.

## 5. 2.2.0과의 관계

2.2.0(D0) 스키마, 검사, 픽스처, 채택, 제출은 바꾸지 않았다. 2.3.0 스키마는 레지스트리에만 적재한다. 2.2.0 진입점 `check()`는 계속 자기 버전만 받으므로 2.3.0 문서를 넣으면 `contract.version-unsupported`로 거부한다. D0 채택에 2.3.0 문맥을 넘기면 D0 생성 계약이 자기 문맥을 pin하므로 `pin.semantic-context-mismatch`로 거부한다. `scripts/test_p4f_mi02.py`의 등록 시험은 적재된 스키마 버전 목록에 `2.3.0`이 들어 있는지를 확인하도록 바꿨다.

## 6. 검증

Tyr가 작성한 합성 픽스처(`syn-line-model`: 온도, 양품 수량, 상태 코드, 구조체, 구조체 배열과 합성 검토자)로 유효 문맥 9건과 거부 변형 38건을 마련했다. 별도 AI 검토자가 검사기를 읽지 않고 규칙, 스키마, 픽스처만 보고 `oracle.json`을 작성했다. 규칙과 픽스처를 먼저 커밋하고, 이어서 oracle을, 마지막으로 검사기와 시험을 커밋했다. 첫 대조에서 47건 모두 일치했다.

시험 11건은 생성 파일 최신 상태, oracle 일치, 모든 거부가 비정상 종료가 아닌 계약 위반으로 나오는지, 확인 메타데이터의 의미 배제, 키와 목록 순서, 2.2.0 검사의 2.3.0 거부, D0 채택의 기존 통과 유지와 2.3.0 문맥 거부, 파일 접근 차단 상태에서의 판정을 확인한다.

주입한 결함 9건(같은 URI 아래 의미 변경 허용, 미상 값 확정 허용, wire 스키마 검사 생략, 코드 범위 검사 생략, 2.2.0 버전 허용, `disputed`를 `unknown`으로 오판, chain 순서 검사 생략, 확인 기록을 의미에 포함, 인덱스 범위 검사 생략)도 시험이 모두 잡아냈다.

## 7. 한계

문맥은 leaf 멤버 단위로만 둔다. 두 멤버가 같은 작업 지시에 속한다는 식의 객체 전체 문맥은 생성 계약에서 다룬다. 단계 B 저장소 이전에는 문맥 카탈로그가 없어 같은 URI에 서로 다른 확정 문맥 두 건이 들어와도 아직 거부하지 못한다. 문맥은 wire 멤버의 타입, 단위, 역할을 다시 적지 않는다. 픽스처가 합성이므로 시험 통과는 계약이 선언을 기록하고 검사할 수 있음을 보일 뿐 실제 업무 문맥이 확정됐다는 뜻은 아니다. 생성, preview, 채택, 제출 어디에서도 아직 2.3.0을 쓰지 않는다.
