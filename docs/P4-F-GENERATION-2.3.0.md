# P4-F editor 2.3.0 생성 계약: 매핑 조립

- 날짜: 2026-12-18
- 스키마: `editor-contracts/2.3.0/generation-contract.schema.json`, `editor-contracts/2.3.0/common.schema.json`
- 검사기: `backend/interpretation_contracts_23.py` (`check_generation_contract_23`)
- 규칙: `fixtures/solution-intake/generation-contract-2.3.0/RULES.md`
- 시험: `scripts/test_p4f_generation23.py`

## 1. 범위

MVP-PLAN A단계 항목 `SemanticContextContract/GenerationContract`를 나누어 올리는 PR 셋 가운데 둘째다(첫째는 의미 문맥을 다룬 `docs/P4-F-CONTEXT-2.3.0.md`). 이번에는 조립 형태 하나(`mapping`)만 다룬다. mapping set 하나의 mapping 하나가 endpoint 자신의 태그를 읽는 `solution-tag` source 하나를 값으로 삼는 형태다. `value-graph` 조립은 입력과 단계가 여럿이어서 템플릿과 같은 노드별 처리 내역이 필요하므로 `mapping-template`, `template-application`, `record-mapping`과 함께 셋째 PR로 옮겼다. 셋째 몫은 다시 PR 셋(graph, 템플릿 적용, 레코드 매핑)으로 나누었고 첫 PR이 [2.4.0 graph 생성 계약](P4-F-GENERATION-2.4.0.md)이다. 이 항목은 레코드 매핑 PR을 병합한 뒤에 체크한다.

## 2. 생성 계약 한 건이 담는 것

생성 계약 한 건은 1.1.0 snapshot의 endpoint 하나가 2.3.0 의미 문맥 아래에서 기존 wire 문서들로 어떻게 이어지는지 적는다. 실행 언어를 새로 두지 않으며 아무것도 실행하지 않는다(mapping 실행 없음, preview 없음, 가상 사례 없음). 담는 항목은 다음과 같다.

- snapshot, 번들, 프로파일, 의미 문맥의 pin
- endpoint와 그 closure
- 2.2.0과 같은 수집 범위와 제외 항목
- 조립 정보: wire pin 넷(source 정의, 의미 정의, 대상 인스턴스, mapping set), mapping ID, 멤버 경로
- 값 사실(값 형식, 단위, 변환): 각각 wire에서 읽은 값, 같은 사실을 다룬 모든 closure claim, 근거(일치하는 claim들 또는 endpoint에 내린 검토자 결정)
- 나머지 모든 closure 노드의 처리 내역(`claim-considered`, `computed-by-product`, `not-represented`)
- `contains` 노드 목록
- 유입 write 목록
- 정책 5종(선택, 조건, 시간, 오류, 품질): 각각 `referenced`, `unsupported`, `unknown`, `not-applicable` 중 하나
- 업무 적합성
- 해석 손실
- 가상 동등성: 항상 `not-run`

## 3. 검사기가 계산하는 것

검토자가 목록에 넣을 항목을 임의로 고를 수 없다. 검사기가 직접 계산해 계약과 정확히 대조하는 항목은 넷이다.

- closure
- 보이지 않게 값을 바꿀 수 있는 `contains` 노드: closure 밖에 있으면서 `contains`로 닿고, 불투명하거나 상태가 있거나 상태 미상이거나, write·접근 미상 간선을 소유하거나, 미해결 항목이 남은 노드
- snapshot 안에서 소유 노드가 어디에 있든 closure 노드로 향하거나 대상이 미해결인 모든 write 간선(closure는 소속 노드가 소유한 간선만 따라가므로 이런 유입 write를 보지 못한다)
- 각 값 사실을 다룬 모든 단언 closure claim

claim이 근거가 되려면 그런 claim이 모두 일치하고 wire 값과 같아야 하며, 변환에는 어떤 claim도 근거가 될 수 없다. Tyr는 어긋나는 claim 가운데 하나를 고르지 않으며, 벤더 스케일 문구를 wire 변환으로 바꾸지도 않는다. source가 읽는 태그를 제품이 이미 스케일링한다면 source는 `already-engineered`여야 하고 mapping은 선형 단계를 덧붙이지 않아야 스케일이 두 번 적용되지 않는다. `contains` 노드를 `not-in-value`로 선언하려면 그 노드에 내린 검토자 결정이 있어야 하고, 그 노드의 write 가운데 closure 안으로 향하는 것이 없어야 한다. source는 endpoint 자신의 태그 경로를 읽어야 하며, 다른 라인에 있는 같은 이름의 태그는 거부한다.

## 4. 막힘과 손실

유효한 계약도 막힘 상태일 수 있다. 검사기는 closure 완전성, 정적 적합성(wire의 형식·단위와 의미 멤버의 대조), 업무 적합성, 의미 문맥 상태, 그리고 막힘 목록을 돌려준다. 막힘 항목은 다음과 같다.

- closure 사유
- closure 안의 write와 상태
- 값에 포함되거나 포함 여부가 미상인 `contains` 노드
- 유입 write
- `not-represented` 노드
- 미지원 또는 미상 정책
- 정적 불일치
- 미확정 업무 적합성
- 선언된 해석 손실
- `virtual-equivalence-not-run`(항상 포함)

업무 적합성 이전 단계의 막힘이 하나라도 있으면 해석 손실 `none`은 거부한다. 업무 적합성 `confirmed`에는 endpoint에 내린 검토자 결정과 확정된 의미 문맥이 필요하다. 여기서는 가상 동등성을 실행하지 않으므로 어떤 2.3.0 계약도 아직 변환 계획에 올릴 준비가 되지 않았다.

## 5. 2.2.0과의 관계

2.2.0(D0) 스키마, 검사, 픽스처는 바꾸지 않았다. 2.2.0 진입점은 2.3.0 계약을 `contract.version-unsupported`로 거부하고, 2.3.0 진입점도 D0 계약을 같은 코드로 거부한다. 1.0.0 snapshot은 간선 접근 유형과 노드 상태를 표시하지 않으므로, 2.3.0 생성 계약의 snapshot은 1.1.0이어야 한다.

## 6. 검증

검증 픽스처는 Tyr가 자체 `synthetic-pio-like` snapshot 위에 작성했다(`syn-pio-line1`용 합성 wire 문서, 2.3.0 의미 문맥 4건, 검토 결정 9건). 기본 계약은 4건이다.

- `temp`: 손실 없음. 가상 동등성 막힘만 남는다.
- `speed`: 템플릿과 오버라이드의 단위 claim이 어긋나 검토자 결정을 근거로 삼는다. 불감대가 표현되지 않았고 mapping에 시간 정책이 없어 손실이 있다.
- `mode`: `contains`로 포함된 on-change 스크립트가 다른 곳에 쓰며, `not-in-value`로 선언했다.
- `reset`: 자체 스크립트와 `mode` 스크립트가 모두 쓰며, 손실 여부는 미상이다.

유효 사례 1건을 더 두어 `mode` 스크립트가 값에 포함되는 경우를 검증하며, 거부 변형은 37건이다. 별도의 AI 검토자가 검사기 코드를 읽지 않고 규칙과 픽스처만 보고 `oracle.json`을 작성했다. 규칙과 픽스처를 먼저 커밋하고, 그다음 `oracle.json`, 마지막으로 검사기와 시험을 커밋했다. 첫 대조에서 42건이 모두 일치했다.

시험 10건은 생성 파일 최신 여부, oracle 일치, 모든 거부가 비정상 종료가 아닌 계약 위반인지 여부, 변환 계획 준비 완료 계약 없음, 목록 순서와 무관한 결과, closure 안으로 쓰는 `contains` 노드의 `not-in-value` 선언 거부, 2.2.0·2.3.0 진입점의 상호 거부, 파일 접근 차단 상태에서의 판정을 검증한다. 주입한 결함 11건도 모두 잡았다(유입 write 미계산, write를 하는 `contains` 노드 미표시, 불일치 claim 허용, 이중 스케일 금지 규칙 누락, 손실 `none`과 막힘 목록 미대조, 미상 문맥 위에서 적합성 `confirmed` 허용, `not-in-value` 전제 조건 누락, 태그 경로 미대조, 고려된 claim 누락, 다른 노드에 내린 결정 허용, 가상 동등성 막힘 누락).

## 7. 한계

이번 PR은 조립 형태 하나만 다루며, 그래프·템플릿·템플릿 적용·레코드 매핑은 셋째 몫에서 추가한다. source는 endpoint 자신의 태그만 읽을 수 있고, 상위 원시 레지스터를 읽어 Tyr 안에서 스케일링하는 형태는 2.4.0 graph 형태가 맡는다. 합성 픽스처에는 자신을 포함한 노드의 closure 안으로 쓰는 `contains` 노드가 없어, 이 규칙은 메모리에서 snapshot을 바꿔 시험한다. 정적 적합성은 변환을 거친 형식을 추론하지 않으며 `not-checked`를 보고한다. 계약의 선언은 검토자가 로컬에 남긴 선언으로, 증명이 아니라 근거다. 픽스처는 합성 데이터이며 제품 지원을 뜻하지 않는다. 생성, preview, 채택, 제출 어디에서도 아직 2.3.0을 쓰지 않는다.
