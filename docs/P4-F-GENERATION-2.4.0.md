# P4-F editor 2.4.0 생성 계약: graph 조립

- 날짜: 2026-12-18
- 스키마: `editor-contracts/2.4.0/generation-contract.schema.json` (공통 정의는 `editor-contracts/2.3.0/common.schema.json`)
- 검사기: `backend/interpretation_contracts_24.py` (`check_generation_contract_24`)
- 규칙: `fixtures/solution-intake/generation-contract-2.4.0/RULES.md`
- 시험: `scripts/test_p4f_generation24.py`

## 1. 범위

MVP-PLAN 단계 A 항목 `SemanticContextContract`/`GenerationContract`의 세 번째 몫은 별도 AI 검토자 둘의 두 번째 읽기 전용 설계 검토 뒤에 graph(본 문서), 템플릿 적용, 레코드 매핑 셋으로 나뉘었다. 이 항목은 레코드 매핑 PR을 병합한 뒤에 체크한다. 두 검토자 모두 병합된 2.3.0을 넓히지 말고 새 editor 버전을 둘 것을 권했다. 단일 mapping 형태는 2.3.0에 그대로 두고, 2.4.0은 mapping 하나의 값이 value graph의 한 노드인 graph 형태만 받는다.

## 2. 읽는 지점과 세 구역

graph를 쓰면 source가 endpoint가 아닌 다른 snapshot 노드를 읽을 수 있다. 예를 들어 endpoint 상류의 raw 레지스터를 읽는 경우다. 그 읽는 지점 뒤에서 제품이 계산하는 몫은 graph가 맡아야 한다.

검사기는 closure를 세 구역으로 나눈다.

- 입력 구역: 각 source가 읽는 노드다. endpoint의 네임스페이스와 source의 `tagPath`로 찾으며, closure 안에서 각각 정확히 한 노드와 일치해야 한다.
- 읽기 이후 구역: endpoint에서 입력 구역을 거치지 않고 닿는 노드다. endpoint를 포함한다.
- 읽기 이전 구역: 나머지 노드다.

한 입력에서 closure 간선으로 다른 입력에 닿는 쌍(한 입력이 이미 다른 입력을 읽는 경우)은 거부한다. endpoint를 포함한 모든 closure 노드에는 자기 구역에서 허용된 처리 내역을 하나씩 적는다.

- 입력 구역: `source-input`
- 읽기 이후 구역: `represented-by-graph`(지정한 graph 노드들과 그 노드의 검토자 결정) 또는 `not-represented`
- 읽기 이전 구역: `claim-considered`, `computed-by-product`, `not-represented`

읽기 이후 구역 노드를 `computed-by-product`로 선언하면 거부한다. source가 그 앞에서 값을 읽기 때문이다.

## 3. graph 의존과 pin

결과 graph에서 graph 참조를 따라 닿는 모든 graph는 빠짐없이 pin해야 하며, 그 외 graph는 pin할 수 없다. pin한 source 목록은 결과 노드가 의존하는 source와 정확히 일치해야 한다.

결과 경로 위의 graph 노드는 `identity`, `linear`, `add`, `subtract`, `multiply`, `divide`, `unit-convert`, `clamp`, `sqrt` 아홉 연산만 쓸 수 있다. 워드 디코딩은 타입이 정해진 솔루션 태그가 줄 수 없는 16비트 raw 입력이 필요하고, 셀렉터와 배열 원소는 이 버전이 담지 않는 정책이 필요하기 때문이다. mapping에는 `cast` 단계만 덧붙일 수 있으며 계산은 모두 graph 안에 둔다.

## 4. 값 사실과 scale

값 사실은 입력별 사실(source에서 읽는 타입과 단위)과 출력 사실(마지막 `cast` 뒤의 타입, mapping의 단위)로 나뉜다. claim에는 범위를 둔다. 입력 사실은 자기 입력 노드와 그 입력이 읽는 대상의 claim만 살피고, 출력 사실은 읽기 이후 구역의 claim만 살핀다. graph 연산은 claim으로 뒷받침하지 않으며, 검토자가 노드 처리 내역으로 선언한다.

제품이 이미 scale을 적용한 노드를 읽는 source는 `already-engineered`여야 한다. 이 입력을 받는 `linear` 노드는, 자체 scale claim이 있는 읽기 이후 구역 노드가 그 `linear` 노드를 지목하지 않는 한 허용하지 않는다. 반대로 scale claim이 있는 읽기 이후 구역 노드를 `represented-by-graph`로 선언했다면 `linear` 노드를 지목해야 한다.

## 5. 2.3.0, 2.2.0과의 관계

2.3.0과 2.2.0 진입점은 2.4.0 계약을 `contract.version-unsupported`로 거부하고, 2.4.0 진입점도 2.3.0 계약을 같은 코드로 거부한다. 2.3.0 검사기의 보조 함수를 재사용하며, 기존 2.3.0 사례 42건은 여전히 oracle과 일치한다. 2.4.0 스키마는 editor 스키마 레지스트리에만 적재한다.

## 6. 검증

Tyr가 작성한 픽스처는 1.1.0 snapshot 집합 `synthetic-calc-like`(scale된 입구와 raw 출구로 계산하고 저역통과 필터 정책이 붙은 압력 강하, raw 레지스터에서 scale하는 온도), 값 graph 10개를 담은 합성 wire 문서, 2.3.0 의미 문맥 2건, 검토 결정 10건으로 구성한다.

유효 계약은 2건이다. 압력 강하 계약은 입력 2개와 graph 간 참조를 쓰며 필터를 표현하지 않아 손실이 남는다. 온도 계약은 raw 레지스터를 읽고 graph의 `linear` 노드가 0.1 scale을 맡아 손실은 없고 `virtual-equivalence-not-run` 막힘만 남는다. 거부 변형은 31건이며, 2.3.0 계약을 재사용한 거부 사례 1건을 더했다.

별도 AI 검토자가 검사기를 읽지 않고 규칙과 픽스처만으로 `oracle.json`을 작성했다. 규칙과 픽스처를 먼저 커밋하고, 이어 oracle을, 마지막에 검사기와 시험을 커밋했다. 첫 대조에서 34건 모두 일치했다.

시험은 11개다. 생성 파일 최신 여부, 집합의 1.1.0 snapshot 유효성, oracle 일치, 모든 거부가 비정상 종료가 아닌 계약 위반인지 여부, 계획 준비 완료 계약이 없는지 여부, 목록 순서, 2.3.0과 2.2.0 진입점의 2.4.0 거부, 2.4.0 진입점이 oracle 사례로 2.3.0 계약을 거부하는지 여부, 2.3.0 사례 불변, 파일 접근 차단 상태의 판정을 확인한다.

주입한 결함 14건도 모두 잡았다(읽기 이후 구역 미계산, 읽기 이후 구역의 `computed-by-product` 허용, 미사용 graph pin 허용, source pin 미비교, 미지원 연산 허용, 중첩 입력 허용, scale된 입력 뒤 `linear` 허용, scale된 입력을 `raw` 단계로 읽는 source 허용, 누락된 scale 허용, 전체 closure에서 출력 claim 수집, 출력 타입에서 `cast` 무시, 다른 노드의 검토 결정 허용, `cast` 외 mapping 단계 허용, closure 밖 입력 허용).

## 7. 한계

- 템플릿 적용과 레코드 매핑은 다음 단계에 다룬다.
- graph 연산은 위 아홉 연산만 지원한다.
- 픽스처 집합에는 scale된 입력에서 이어지는 경로의 읽기 이후 구역에 또 다른 scale 노드가 없어, 그러한 scale을 위해 지목한 `linear` 노드는 픽스처로 시험하지 못했다.
- graph 내부 노드 사이의 타입과 단위는 여기서 다시 검사하지 않고 출력 타입과 단위만 읽는다.
- 선언은 검토자의 로컬 선언으로, 증명이 아니라 근거다.
- 픽스처는 합성 데이터이며 제품 지원을 뜻하지 않는다.
- 생성, preview, 채택, 제출은 아직 2.4.0을 쓰지 않는다.
