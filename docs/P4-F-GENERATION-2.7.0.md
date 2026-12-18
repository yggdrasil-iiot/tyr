# P4-F editor 2.7.0 생성 계약: claim 역할, 표현 판정, 단위 관계

- 날짜: 2026-12-18
- 스키마: `editor-contracts/2.7.0/generation-contract.schema.json`
- 검사기: `backend/interpretation_contracts_27.py` (`check_generation_contract_27`, `claim_roles`, `cast_reasons`), 공통 부분은 `backend/interpretation_contracts_24.py`의 `snapshot_side`, `assess`
- 규칙: `fixtures/solution-intake/generation-contract-2.7.0/RULES.md`
- 시험: `scripts/test_p4f_generation27.py`

## 1. 범위

합성 세트(SI02, SI04, SI09의 판정 부분) 계획 항목을 PR 세 건으로 나눈다. 첫째가 이번 PR(SI09, editor 2.7.0), 둘째가 SI02(같은 의미 문맥의 두 계약 비교), 셋째가 SI04(워드, 배열, 객체 구조)다. 계획 항목은 셋째 PR에서 체크한다.

설계 자문 두 명이 분할과 규칙을 세 차례 검토했다. 남은 선택은 담당자 몫이었고 7절에 적었다.

## 2. 왜 claim 역할인가

2.3.0~2.6.0은 필드 이름 `scale`만 보고 scale claim을 찾는다. `synthetic-kepware-like` 세트는 scale claim을 `scaling` 필드에 적는다(값 `linear 0..4000 -> 0..1500`). 그래서 이전 버전에서는 scale 중복 적용 검사가 이 claim을 보지 못한다. 그 레지스터를 원시 값으로 읽고 `linear` 단계를 붙여도 통과한다. 이전 RULES 파일 네 곳의 알려진 한계에도 이 점을 적었다.

2.7.0은 `claimAccounts`를 추가한다. 주체 노드가 closure 안에 들어가는 주장된 claim은 모두 역할을 하나씩 달아 한 번씩 적는다(`dataType`, `unit`, `scale`, `address`, `state`, `structure`, `other`).

`dataType`, `unit`, `scale`, `address`, `state` 필드는 검토 결정 없이 같은 이름의 역할을 쓴다. 그 밖의 필드는 `scale`, `structure`, `other` 가운데 하나를 쓴다. 이 중 `scale`과 `structure`는 그 claim을 대상으로 확인하는 `declared-by-reviewer` 검토 결정이 필요하다. `other`는 결정 없이도 허용되지만, 그 값이 조건부(`claim-role-unconfirmed`)가 된다.

2.4.0의 scale 검사는 이제 필드 이름이 아니라 scale 역할을 따른다. 새 거부 코드는 `editor.claim-accounts-mismatch`, `editor.claim-role-invalid`, `editor.transform-order-mismatch`다.

## 3. scale 값은 읽지 않는다

scale claim 값은 벤더 문자열이다(`0.1`, `linear 0..4000 -> 0..1500`). 해석 프로파일 1.1.0의 규칙 항목에는 `ruleId`, `version`, `summary`만 들어 있고, 두 합성 프로파일에는 규칙이 없다. 따라서 Tyr에는 이 문자열을 계수로 바꾸는 규칙이 없다.

그래서 graph 계수는 claim과 비교하지 않는다. 노드가 graph에 실린(`represented-by-graph`) scale claim은 모두 `scaleValues`에 `not-compared`로 적고 막힘 `scale-value-not-compared:<claim id>`를 남긴다. 0.1 대신 계수 0.01을 쓴 graph도 이 막힘을 달고 통과한다(사례 `x-coefficient`).

값 비교, 경계값, 워드 순서는 가상 동등성(C단계)에서 다룬다.

## 4. 표현 판정과 단위 관계

`representation`은 EndpointAssessment의 표현 축 네 값(`representable` < `conditional` < `lossy` < `unsupported`)으로 계산하며, 상태는 가장 나쁜 사유를 따른다. 사유는 세 군데에서 나온다.

- claim 역할: 미확인 역할(`claim-role-unconfirmed`).
- 읽기 뒤 구조 노드: graph에 실을 수 없는 구조 노드(`structure-not-represented`).
- mapping의 `cast` 단계: Decimal이나 Int64를 Double로 바꿀 때 half-even 반올림이면 손실(`precision`), exact 반올림이면 조건부(`inexact-fault`)다. 실수형을 Int32로 바꿀 때는 손실(`rounding`)이나 조건부(`inexact-fault`)이며, 오버플로 때문에 조건부(`overflow-unverified`)도 함께 붙는다. Tyr는 오버플로에서 오류를 내지만 제품 동작은 알 수 없기 때문이다.

상태가 `representable`이 아니면 막힘 `representation:<status>`를 붙인다. `interpretationLoss`는 검토자 선언 그대로 둔다. 사유가 있는데 `none`으로 선언한 경우만 거부(`editor.loss-overclaimed`)하고, 더 신중한 선언은 유지한다.

`unitRelation`은 closure 안의 unit 역할 claim 값과 출력 단위를 비교한다. 결과는 `unclaimed`, `same`, `converted`(claim 단위에서 출력 단위로 가는 `unit-convert` graph 노드 하나를 거침), `declared-synonym`(검토 결정에 따름, 예: `1/min`과 `rpm`) 네 가지다.

변환 순서: 읽기 뒤의 제품 단계 하나가 다른 단계로 들어가고 둘 다 graph에 실려 있으면, 앞 단계의 graph 노드는 뒤 단계의 graph 노드와 같거나 그 상류에 있어야 한다. 어기면 `editor.transform-order-mismatch`로 거부한다.

읽기 뒤의 워드 결합 단계(역할 `structure`)는 허용된 어떤 graph 연산에도 실을 수 없다. `represented-by-graph`로 적으면 거부(`editor.node-account-invalid`)하고, `not-represented`로 적으면 값이 `unsupported`가 된다.

## 5. 다른 버전과의 관계

공통 함수 `assess`에 선택 인자 둘을 추가했다. 하나는 사용할 scale claim 목록이고, 다른 하나는 손실 검사 앞뒤에 막힘을 붙이고 결과 필드를 덧붙이는 훅이다. 기본값을 쓰면 2.4.0, 2.5.0, 2.6.0은 전과 같이 동작하며, 각 버전 사례는 여전히 각자의 oracle과 일치한다.

이전 진입점은 2.7.0 계약을 `contract.version-unsupported`로 거부하고, 2.7.0도 2.4.0 계약을 같은 코드로 거부한다.

2.7.0은 2.4.0의 graph 모양이나 단일 직접 source mapping(`assembly.shape` `source`)을 받는다. template과 record는 받지 않는다.

fixture 필드 이름은 하나도 바꾸지 않았고, 이전 버전에 kepware fixture를 추가하지도 않았다.

## 6. 검증

fixture는 `synthetic-pio-like`와 `synthetic-kepware-like` 세트를 제자리에서 그대로 읽고, Tyr가 새로 쓴 `synthetic-chain-like` 세트(원시 읽기, K 단위의 scale 단계, Cel 단위의 공개 태그, 워드 순서 claim이 붙은 워드 결합 단계)를 더했다. 유효 계약 10건, 거부 변형 10건, 2.4.0 계약을 재사용한 사례 1건으로 모두 21건이다.

별도의 AI 검토자가 검사기를 읽지 않고 규칙과 fixture만 보고 `oracle.json`을 작성했고, 첫 비교에서 21건 모두 검사기와 일치했다.

시험은 생성 파일, oracle 일치, 목록 순서, kepware의 claim 필드가 실제로 `scaling`인지, 신중한 선언 유지, 이전 진입점의 2.7.0 거부, 2.4.0~2.6.0 사례 무변경, 파일 접근을 막은 상태에서의 판정을 확인한다. 모든 거부이 비정상 종료가 아닌 계약 위반인지와 계획 준비 상태인 계약이 없는지도 확인한다.

주입 결함 10건을 모두 잡았다. scale 역할 무시, claim 목록 미비교, 고정 필드 역할 미강제, 결정 대상 미검사, 구조 노드의 표현 허용, 변환 순서 미검사, 표현 막힘 누락, 반올림 손실 미판정, 단위 변환 미탐지, 미비교 막힘 누락이다.

`fixtures/solution-intake/synthetic-1.1.0/si-trace.json`의 SI09 행은 이제 이 버전의 시험을 가리킨다.

## 7. 결정 기록

- scale 문자열은 파싱하지 않는다(3절).
- 계산된 상태로 `interpretationLoss`를 대체하지 않는다. 두 어휘를 분리해 두고 `none` 선언만 검사한다.
- 다음 PR인 SI02에서 두 계약의 입력 변환은 판정 축으로 쓰지 않고 정보로만 보고한다(`compared: "not-compared"`와 차이 내용). 계수 비교 없이는 언제나 알 수 없음으로 남기 때문이다.

## 8. 한계

- scale 값, 계수, 오프셋은 비교하지 않는다.
- 검토자가 비표준 scale 필드를 결정 없이 `other`로 두면 그 필드의 scale 검사가 꺼진다. 이때 값은 조건부가 되며 손실 없음으로 선언할 수 없다(사례 `kep-scaling-as-other`).
- 입력 순서와 입력 역할(좌/우, 하위/상위)은 검사하지 않는다. 변환 순서는 어느 graph 노드가 어느 노드에 의존하는지만 본다.
- 단위 관계는 `unit-convert` 단계 하나만 따라가며, 변환 chain은 따라가지 않는다.
- 모든 선언은 검토자의 로컬 선언으로, 증명이 아니라 근거다. fixture는 합성 데이터이며 제품 지원을 뜻하지 않는다. 아직 2.7.0으로는 생성, preview, 채택, 제출을 하지 않는다.
