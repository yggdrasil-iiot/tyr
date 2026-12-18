# P4-F C2b-2: bounded-selector 생성 계약 (editor 2.12.0)

- 날짜: 2026-12-19
- 규칙과 사례: `fixtures/solution-intake/generation-contract-2.12.0/RULES.md`
- 스키마: `editor-contracts/2.12.0/generation-contract.schema.json`
- 구현: `backend/interpretation_contracts_212.py`, `backend/interpretation_contracts_211.py`
- 시험: `scripts/test_p4f_contracts212.py`
- 앞 단계: [C2b-1](P4-F-C2B1-STRUCTURE.md)

## 1. 목적

C2b-2는 계획한 단일 C2b를 나누는 PR 셋 가운데 둘째다. 2.11.0까지는 `bounded-selector`를 포함한 graph를 미지원 연산으로 거부했다. 레시피 번호로 여러 레지스터 가운데 하나를 고르는 제품 단계를 표현할 수 없었다. 2.12.0은 이를 허용하는 editor 전용 생성 계약 버전이다. 이미 병합한 2.3.0부터 2.11.0까지는 고치지 않는다.

## 2. 결정

이 결정은 Tyr 내부에 한정한다. 다른 저장소는 고치지 않으며 채택이나 제출은 없다.

- `previousIndex` 입력이 있는 selector 노드는 거부한다(`editor.selector-previous-index`). 엔진에서는 현재 인덱스와 비교하는 명시 입력이지만, 이전 선택을 유지하는 제품은 이를 제품 상태로 보관한다. 제품 상태는 여전히 불투명하며 차단한다.
- 인덱스와 후보는 P3-F selector 설계대로 소스에서 직접 읽는다. 노드 출력이나 graph 출력인 후보는 선언과 맞지 않아 거부한다.
- snapshot 1.1.0에는 후보 순서와 범위 밖 정책 필드가 없다. 그래서 계약은 selector마다 선택하는 제품 노드, 인덱스를 읽는 노드, 순서대로 나열한 후보 노드, 범위 밖 정책, `default-candidate`일 때의 기본 후보를 선언한다. 선택하는 제품 노드의 검토자 결정도 함께 적는다. 검사기는 graph와 선언을 대조한다. 순서나 정책을 적은 자유 서술 claim은 집계만 하고 값으로 읽지 않는다.
- selector의 타입, 단위, 기본 후보 범위 규칙은 기존 작업공간 검사(`scripts/p3a_contracts.py`)를 따른다. 선택 여부와 무관하게 모든 후보의 타입은 노드와 같아야 하고, 단위는 알려진 상태이면서 노드와 같아야 한다. `defaultCandidate`는 후보 목록 안에 있어야 한다. 후보 중 하나라도 `already-engineered`이면 selector 뒤 단계도 `already-engineered`가 된다. 그래서 이미 `already-engineered`인 후보가 하나라도 있으면 뒤따르는 스케일링 단계를 거부한다.
- 고정된 graph에 selector가 있으면 선택 정책은 `referenced`여야 하고 `outOfRange` 필드가 있어야 한다. selector가 없으면 `not-applicable`을 유지한다.

## 3. 동작

- 2.12.0은 2.11.0의 연산 집합에 `bounded-selector`를 더하고 나머지는 2.11.0을 따른다. 규칙은 2.11.0 모듈의 함수 하나에 둔다. 2.11.0은 selector 없이 이 함수를 호출하므로 이전과 같은 결과를 얻는다.
- 값 흐름(8단계)에 selector 규칙을 더한다. 인덱스는 단위 `1`인 정수 타입이어야 하며(`selector.index-type`), 후보 타입(`selector.candidate-type`), 후보 단위(`selector.candidate-unit`), 기본 후보 범위(`selector.default-range`)를 검사한다. 위반은 모두 ref에 엔진 코드를 넣어 `editor.graph-flow-invalid`로 거부한다. `previousIndex` 입력은 입력을 계산하기 전에 거부한다.
- 구조(9단계)에 `structure.selectors`를 더한다. 출력 의존성에 포함된 각 selector는 일치하는 선언 항목이 정확히 하나 있어야 한다. 인덱스 노드, 후보와 후보 순서, 범위 밖 정책, 기본 후보가 모두 같아야 하며, 그 graph 노드가 선택하는 제품 노드를 대표해야 한다. 맞지 않으면 `editor.selector-mismatch`로 거부한다. 어떤 selector와도 맞지 않는 선언 항목도 거부한다.
- selector마다 조건부 차단 사유 둘을 더한다. 후보 범위를 벗어난 인덱스에서 제품이 어떻게 동작하는지 알 수 없으므로 `selector-out-of-range-unverified`를 붙인다. 엔진이 선택된 후보만 읽어 선택되지 않은 후보의 누락이나 오류를 보지 못하므로 `selector-unselected-not-evaluated`를 붙인다.
- 결과에 일치한 선언 수인 `structure.selectors`를 더한다. `virtual-equivalence-not-run`은 그대로 남긴다.

## 4. 엔진과의 차이

editor는 두 지점에서 엔진보다 엄격하며 둘 다 규칙에 적었다.

- 엔진은 선택된 후보의 타입만 검사한다. 셋째 후보의 타입이 잘못된 경우 엔진은 인덱스 2에서는 `selector.candidate-type`으로 거부하지만 인덱스 1에서는 200을 돌려준다. editor는 작업공간 검사와 같이 모든 인덱스에서 graph를 거부한다.
- 엔진은 `previousIndex`를 받아들여 사례 graph를 실행해 200을 돌려준다. editor는 이를 제품 상태로 보고 거부한다.

## 5. 검증

- 사례: Tyr가 작성한 snapshot 모음 `synthetic-selector-raw`를 썼다. 가상 MELSEC 형식 `D` 레지스터로 레시피 번호 레지스터 하나, 후보 힘 레지스터 셋, 이 가운데 하나를 고르는 제품 단계를 구성했다. 유효 계약 2건과 거부 계약 8건을 두었다.
- 독립 oracle: 검사기를 읽지 않은 별도 검토자가 규칙과 사례만 보고 `oracle.json`을 작성했다. 첫 대조에서 10건 모두 일치했다. 이후 정책 검사의 순서를 다룬 RULES.md의 한 문장을 더 분명히 다듬었으나 결과는 바뀌지 않았다. 해석 근거는 ORACLE-NOTES.md에 적었다.
- 엔진 대조: 유효 사례 둘을 preview 엔진으로 실행하면 인덱스 0, 1, 2에서 100, 200, 300이 나온다. 인덱스 5에서는 `reject`가 `selector.out-of-range`로 실패하고, `default-candidate`는 `selector.default-used` 경고와 함께 100을 돌려준다(인덱스 -1도 같다). 값 흐름 거부 사례 둘도 그 후보나 인덱스를 쓰면 엔진에서 같은 코드로 실패한다.
- 시험과 결함 주입: 시험 23건을 작성했다. 결함 주입 24건을 모두 잡았다. 처음에는 후보 단위가 미지 상태이면서 노드의 미지 단위와 같은 경우 1건을 놓쳐 그 경우를 시험에 더했다.
- 2.11.0 시험은 수정 없이 통과한다.
- 전체 CI: `scripts/ci_run.py` 67개 모듈, 시험 1679개, 실패 0. `check-ascii-names.sh`, `validate_contracts.py` 통과.

## 6. 한계

사례는 모두 가상 데이터이며 제품 지원을 뜻하지 않는다. 다른 graph가 계산한 후보는 다루지 않는다. 범위 밖 인덱스나 선택되지 않은 후보에서의 제품 동작은 알 수 없어 차단 사유로 남길 뿐 검사하지 않는다. 아직 실행은 없다. 손실과 선택의 단계별 비교는 C2b-3에서 다룬다.

## 7. 다음

C2b-3은 2.11.0과 2.12.0 계약을 실행해 실패 사유, 손실, 선택 결과를 비교하는 새 가상 실행 버전을 더한다. 계획 854행은 그때 체크한다. 명시 전환 규칙과 전환 계획을 다룬 852행은 C4a에서 맡는다.
