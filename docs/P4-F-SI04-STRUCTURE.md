# P4-F SI04: 워드, 배열 요소, 흩어진 주소의 객체

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/structure-2.7.0/RULES.md`
- fixture 생성기: `scripts/generate_structure_27.py`
- 시험: `scripts/test_p4f_structure27.py`
- 판정 규칙: `fixtures/solution-intake/generation-contract-2.7.0/RULES.md`

## 1. 범위

합성 세트 계획 항목을 다루는 세 PR 가운데 마지막이다(SI09 editor 2.7.0, SI02 비교, 이번 PR인 SI04). 이 PR로 계획 항목을 체크한다.

계획의 SI04는 흩어진 주소에 놓인 객체, 하위-상위 워드 쌍, 배열 요소를 다룬다. A 단계에서는 구조, 순서, 범위와 각 입력의 근거를 유지하고, 독립 가상값 일치는 C 단계에서 다룬다.

규칙, 코드, 거부 코드는 추가하지 않았다. 모든 사례는 editor 2.7.0 규칙으로 판정하는 생성 계약이다.

## 2. snapshot 세트

Tyr가 작성한 1.1.0 세트 `synthetic-structure-like`를 쓴다.

- 레지스터 `Press1.Total.Low`와 `Press1.Total.High`에 주소와 워드 역할(`low`, `high`)을 적고, 워드 순서 `high-first`를 지정한 연산 `Press1.Total#combine`이 이 둘을 `Press1.Total`로 합친다.
- 배열 `Press1.Slots`에 하한 `1`과 길이 `4`를 두고, `Press1.Slots[2]`에 인덱스 `2`를 명시한다.
- 레시피 객체 멤버 `Press1.Recipe.A`와 `Press1.Recipe.B`를 주소 `41001`과 `45001`에 둔다.

의미 정의에는 `Structure` 멤버 `recipe`(말단 `a`, `b`)와 `StructureArray` 멤버 `slots`(형상 `[4]`, 하한 `[1]`, 말단 `value`)가 들어간다.

워드 역할, 워드 순서, 하한, 길이, 인덱스는 고정 claim 필드가 아니므로 각각 역할을 `structure`로 두고 그 claim을 가리키는 확인 결정을 붙인다.

## 3. 사례가 보여 주는 것

- 공개된 값 그대로 읽기(`total`, `slot-2`, `recipe-a`, `recipe-b`): 모든 구조 claim과 주소 claim이 claim 내역에 남는다. 제품이 읽기 전에 구조를 계산하므로 값은 표현 가능하다.
- graph에서 `decode-u32-words`와 `array-element`를 쓰면 거부한다(`editor.graph-op-unsupported`). 타입이 정해진 `solution-tag` source는 `Int32`, `Double`, `Boolean`, `String`만 허용하므로, 이 두 연산이 받는 원시 16비트 워드나 배열을 넘길 수 없다. 설계 자문 둘이 2.4.0 규칙의 이 사유가 맞는지 물었는데, wire 스키마에서 사실로 확인했고 이제 시험에서도 검증한다.
- 결합 모방(상위 워드에 65536을 곱해 하위 워드를 더하는 `linear` 뒤 `add`): 허용된 어느 연산도 결합 단계의 워드 순서를 옮겨 담지 못하므로 결합 단계는 `not-represented`로 남고 값은 `unsupported`가 된다. 이를 graph가 반영했다고 선언하면 거부하고(`editor.node-account-invalid`), 손실이 없다고 선언해도 거부한다.
- 워드 하나의 주소 claim을 빠뜨리면 거부하고(`editor.claim-accounts-mismatch`), 결정이 없는 워드 역할도 거부한다(`editor.claim-role-invalid`).
- 객체는 멤버마다 계약 하나씩 두며, 각 계약에 멤버 경로와 주소를 적는다. 의미 문맥과 맞지 않는 멤버 경로는 거부한다.

## 4. 검증

- 유효 5건과 거부 7건으로 구성한다. 별도의 AI 검토자가 검사기를 읽지 않고 규칙과 fixture만 보고 `oracle.json`을 작성했고, 첫 비교에서 12건 모두 일치했다. 이 검토자가 짚은 한 점은 아래 한계에 기록했다.
- 시험은 생성 파일, oracle 일치, wire 스키마의 타입 지정 source 타입을 검증한다. 또한 거부 사례가 비정상 종료가 아니라 계약 위반으로 끝나는지, 모든 유효 사례가 주소 claim을 유지하는지(워드와 배열 사례는 구조 claim 포함), 어느 계약도 계획 준비 상태가 아닌지 확인한다.
- 바뀐 코드가 없어 이 PR에서는 결함 주입을 하지 않았다. 이 사례들이 의존하는 구조 검사는 2.7.0 PR에서 결함 주입 시험을 거쳤다.
- `si-trace.json`에 SI04 행을 추가했고, `docs/P4-F-SYNTHETIC-SCENARIOS.md`의 추적 문장도 13개 SI를 나열하도록 고쳤다.

## 5. 한계

- 구조를 조립하지 않는다. Tyr는 워드를 복호하거나 요소를 선택하거나 객체를 구성하지 않는다. 모방 식이 제품 값을 그대로 내는지와 경계값(워드 오버플로, 인덱스 범위 초과)은 C 단계에서 다룬다.
- graph의 어느 입력이 상위 워드이고 어느 입력이 하위 워드인지 워드 역할 claim과 대조하지 않는다.
- 입력 노드의 구조 claim(원시 값으로 읽은 레지스터의 워드 역할)은 사유를 내지 않는다. 2.7.0 규칙은 결합이 일어나는 읽기 이후의 구조 노드만 보기 때문이다.
- 객체 전체나 배열 전체를 한 번에 다루는 계약은 없다.
- fixture는 합성 데이터이며 제품 지원을 뜻하지 않는다.
