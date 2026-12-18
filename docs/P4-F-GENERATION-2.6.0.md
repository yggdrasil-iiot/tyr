# P4-F editor 2.6.0 생성 계약: 레코드 매핑 조립

- 날짜: 2026-12-18
- 스키마: `editor-contracts/2.6.0/generation-contract.schema.json`
- 검사기: `backend/interpretation_contracts_26.py` (`check_generation_contract_26`, `member_accounts`), 공통 부분은 `backend/interpretation_contracts_24.py`의 `snapshot_side`, `assess`
- 규칙: `fixtures/solution-intake/generation-contract-2.6.0/RULES.md`
- 시험: `scripts/test_p4f_generation26.py`

## 1. 범위

셋째 묶음의 PR 세 건 중 마지막이다(2.4.0의 graph, 2.5.0의 template 적용, 2.6.0의 record mapping). 이 PR로 계획 항목을 체크하고, 잔여 범위는 계획 줄에 함께 적는다. 다루는 값은 wire record mapping 2.22.0의 멤버 하나다. mapping template의 각 slot을 선언된 결과 집합의 필드(행마다 값 하나)나 공통 source(모든 행에 복사되는 값 하나)에 묶으며, 출력은 항상 객체 배열이다.

## 2. pin하는 것과 다시 만드는 것

계약은 record mapping, 그 template, 그리고 record가 지목하는 요소 의미 정의를 pin한다. record는 작업공간의 컴파일러(`scripts/record_mappings.py`)로 행 식별자 없이 컴파일하며, 이때 작업공간의 record 검사도 함께 실행한다. 컴파일된 문서와 source는 따로 pin하지 않는다. record의 template 참조는 pin된 template의 정규 해시와 비교하고, 근거 참조를 비운 의미 정의는 template의 모델과 같아야 한다. 2.3.0 의미 문맥은 컴파일된 의미 정의가 아니라 요소 의미 정의를 pin한다.

## 3. 멤버 분류

검사기는 컴파일된 각 mapping의 값에서 연산을 판단하지 않은 채 graph와 노드 참조를 따라 읽는 source를 찾고, 모든 멤버를 `common-solution-tag`, `common-other`, `row`, `mixed`, `no-source` 중 하나로 분류한다. 계약은 이 분류를 정확히 기재해야 한다. 따라서 통과한 계약만 봐도 record의 어느 멤버에 snapshot 근거가 없는지 드러난다.

## 4. 행 필드를 거부하는 이유

snapshot 1.1.0의 노드 종류(`connection`, `group`, `tag`, `map-entry`, `operation`, `policy`, `opaque`)와 claim 필드(`dataType`, `unit`, `scale`)에는 결과 집합, 열, 키, 행 선택을 나타낼 항목이 없다. 따라서 공통 `solution-tag` 입력만 읽는 멤버만 통과할 수 있다. 행 필드를 단독으로 읽거나 공통 입력과 섞어 읽는 멤버는 `editor.record-member-row-bound`로 거부하고, 상수·PLC 레지스터·외부 값을 읽는 멤버는 `editor.assembly-shape-unsupported`로 거부한다. 2.21 `recordField` source도 근거가 될 수 없다. `recordField`는 출력이 단일 객체인 record만 가리킬 수 있는데, 2.22 record의 출력은 항상 배열이기 때문이다. 설계 자문 둘이 네 차례 검토해 이 범위에 합의했고, 담당자가 잔여 범위를 명시한 채 계획 항목을 체크하기로 결정했다.

## 5. 정책과 막힘

선택 정책은 `not-applicable`일 수 없다(record는 행을 선택한다). 참조 정책은 record의 `selection`, `commonPolicy`(시간, 품질), `rowErrorPolicy`(오류)나 mapping의 `invalidValuePolicy`를 지목할 수 있다. 통과하는 모든 계약은 해석 손실 검사 전에 집계되는 고정 막힘 둘(`record-selection-origin-unverified`, `record-object-context-not-checked`)을 포함하므로, `interpretationLoss`가 `none`인 계약은 항상 거부된다. 결과에는 `record` 필드를 덧붙인다. 선언 상태는 `wire-consistent`(컴파일 시 작업공간의 record 검사를 통과했으며 행은 읽지 않았음), 객체 문맥은 `not-checked`로 두고, snapshot 근거가 있는 멤버 수를 함께 담는다.

## 6. 다른 버전과의 관계

공통 함수에 선택 인자(허용할 선택 정책 상태, 각 참조 정책 필드의 위치, 손실 검사 전에 집계할 막힘, 추가 결과 필드)를 더했다. 기본값은 2.4.0과 2.5.0의 기존 동작을 그대로 유지하며, 두 버전의 사례 모두 oracle과 여전히 일치한다. 2.5.0, 2.4.0, 2.3.0, 2.2.0 진입점은 2.6.0 계약을 `contract.version-unsupported`로 거부하고, 2.6.0 진입점도 2.5.0 계약을 같은 코드로 거부한다.

## 7. 검증

Tyr가 작성한 fixture는 2.4.0 snapshot 묶음과 검토 결정을 재사용한다. 구성은 멤버 여섯 개(공통 `solution-tag` 입력 둘로 계산하는 차압, 직접 읽는 온도, 행 필드, 공통 입력에서 행 필드를 뺀 값, 상수, PLC 레지스터)가 든 template 하나, record 본체와 변형 셋(잘못된 template 참조, 변경된 공통 source, 2.20.0 객체 record), 그리고 멤버별 의미 문맥이다. fixture의 멤버 분류는 검사기 코드로 계산하지 않고 template을 보고 직접 적었다. 유효 계약 둘(차압과 온도), 거부 변형 15건, 그리고 2.5.0 계약을 재사용한 사례 1건을 두었다. 별도의 AI 검토자가 검사기를 읽지 않고 규칙과 fixture만으로 `oracle.json`을 작성했다. 첫 비교에서 oracle과 검사기는 18건 중 16건에서 일치했다. 유효한 두 건에서는 RULES 3절에 "<entries of class ...>"라고 적혀 있어 결과 필드 `record.members`가 멤버 항목 목록으로 기록되었으나, 의도한 값은 개수 둘다. 규칙에 항목 수를 명시하도록 고치고 두 값을 oracle 자체 목록의 길이로 바꿨으며, 이 내용을 oracle 노트에 기록했고 oracle의 나머지는 변경하지 않았다. 시험은 생성 파일 검증, record 컴파일과 기재된 멤버 분류의 일치, oracle 일치, 모든 거부가 비정상 종료가 아닌 계약 위반인지 여부, 계획 준비 상태인 계약이 없는지, 목록 순서, 이전 버전 진입점의 2.6.0 거부, 2.4.0·2.5.0 사례의 무변경, 그리고 파일 접근이 차단된 상태의 판정을 확인한다. 주입한 결함 8건(멤버 목록 미비교, `row` 및 `mixed` 멤버 허용, record 버전 미검사, 선택 정책 `not-applicable` 허용, 고정 막힘 누락, 의미 정의 미비교, `common-other` 멤버 허용, graph 참조 미추적) 가운데 7건이 검출되었다. 나머지 1건인 `common-other` 멤버 허용은 동등한 변경으로, 공용 2.4.0 입력 source 검사가 같은 상수 및 PLC 멤버를 같은 코드 `editor.assembly-shape-unsupported`로 거부한다.

## 8. 한계

template 하나와 record 리비전 하나만 다루며, record의 이전 mapping chain은 검사하지 않는다. 행 필드 멤버나 `mixed` 멤버에는 통과하는 계약이 없다. 추후 record 단위 계약이 추가되면 통과 계약이 있는 멤버는 2.6.0 계약을 참조할 수 있다. 작업공간의 record 화면에서 만든 template은 보통 mapping 변환에 선형 단계가 들어가며, 이런 멤버는 거부된다. 선언은 검토자의 로컬 선언이며 증명이 아니라 근거다. fixture는 합성 데이터이며 제품 지원을 뜻하지 않는다. 생성, 미리보기, 채택, 제출 어디에서도 아직 2.6.0을 쓰지 않는다.
