# P4-F editor 2.5.0 생성 계약: 템플릿 적용 조립

- 날짜: 2026-12-18
- 스키마: `editor-contracts/2.5.0/generation-contract.schema.json`
- 검사기: `backend/interpretation_contracts_25.py` (`check_generation_contract_25`), 공통 부분은 `backend/interpretation_contracts_24.py`의 `snapshot_side`, `assess`
- 규칙: `fixtures/solution-intake/generation-contract-2.5.0/RULES.md`
- 시험: `scripts/test_p4f_generation25.py`

## 1. 범위

셋째 부분의 PR 셋 중 둘째다(2.4.0 graph, 이번 2.5.0 template 적용, 다음 레코드 mapping). 계획 항목은 레코드 mapping PR을 병합한 뒤에 완료로 표시한다. 값은 template 적용(wire `template-application` 2.19.0)이 mapping template(wire `mapping-template` 2.19.0)을 적용해 낸 출력이다.

## 2. pin하는 것과 읽는 것

계약은 template과 적용만 pin한다(다른 모든 wire pin과 마찬가지로 원시 바이트 SHA-256). 생성된 의미 정의, 대상, graph, mapping 집합은 적용의 `generated` 목록에서, source는 `sourceSnapshots`에서 읽는다. 생성 문서를 따로 pin하면 내장 문서와 다른 문서를 끼워 넣을 틈이 생기므로 별도 pin을 두지 않는다. 적용의 `templateRef`는 template의 정규 JSON(키 정렬) SHA-256으로 wire 바이트 pin과 다른 해시다. 검사기는 이를 pin된 template의 정규 해시와 대조한다.

## 3. 다시 만들어 대조

검사기는 작업공간의 template 구체화 함수(`scripts/mapping_templates.py`, 작업공간이 쓰는 같은 함수)를 돌려 적용의 생성 문서가 그 결과와 일치하는지 확인한다. 구체화를 거부하는 template(예: 다른 서명의 source에 묶인 slot)은 `editor.template-invalid`로, 불일치는 `editor.template-materialization-drift`로 거부한다. 이어서 내장 문서마다 저장 형식(들여쓰기 2, UTF-8, LF, 끝 개행)으로 각자의 `schemaVersion`에 맞는 wire 스키마를 검사한다. 2.3.0 의미 문맥은 이 저장 형식의 SHA-256으로 생성된 의미 정의를 pin한다.

## 4. 2.4.0 검사의 재사용

mapping 단계부터는 공통 함수로 2.4.0 검사를 그대로 돌린다. 차이는 둘이다. 첫째, 생성 graph와 source snapshot은 풀로 취급한다. 값에 불필요한 문서가 섞여 있어도 되나 필요한 graph와 source는 모두 있어야 한다. 둘째, mapping은 형변환 단계만으로 source 하나를 직접 읽을 수 있다. 노드 내역에서 graph 노드는 생성된 graph ID로 적는다. template과 적용의 개정 chain(이전 참조)은 여기서 검사하지 않으므로 pin된 적용이 최신 개정인지는 알 수 없다.

## 5. 다른 버전과의 관계

2.4.0, 2.3.0, 2.2.0 진입점은 2.5.0 계약을 `contract.version-unsupported`로 거부하고, 2.5.0 진입점도 2.4.0 계약을 같은 코드로 거부한다. 2.4.0 검사를 공통 함수로 옮겼으나 2.4.0 결과는 달라지지 않았다. 34건 모두 기존 oracle과 일치한다.

## 6. 검증

Tyr가 작성한 픽스처는 2.4.0 snapshot 집합과 검토 결정을 재사용한다. 입구·출구·온도 slot을 둔 template 하나(압력강하 graph와 온도 직접 mapping), 적용 넷(정상, 잘못된 template 참조, 변질된 생성 graph, 다른 서명의 source에 묶인 slot), 생성된 의미 정의를 pin하는 2.3.0 의미 문맥 둘로 구성한다. 정상 계약은 둘이다. 압력강하는 2.4.0과 같은 구역과 손실을 내며 graph 노드는 생성된 ID로 적는다. 온도는 제품이 이미 스케일링하는 `Line1.Temp`를 직접 mapping으로 읽으며, source가 이미 공학 단위(`already-engineered`)여서 손실은 없고 가상 차단 요인만 남는다. 여기에 거부 변형 11건과 2.4.0 계약을 재사용한 사례 1건을 더했다. 별도 AI 검토자가 검사기를 읽지 않고 규칙과 픽스처만 보고 `oracle.json`을 작성했다. 규칙과 픽스처를 먼저 만들고 oracle을 쓴 뒤 검사기와 시험을 구현했다. oracle은 첫 대조에서 14건 모두 일치했다. 시험 11건은 생성 파일 최신 여부, 정상 적용과 template 생성 결과의 일치, oracle 일치, 모든 거부가 비정상 종료가 아닌 계약 위반인지 여부, 계획 준비 완료 계약 없음, 목록 순서, 2.4.0·2.3.0 진입점의 2.5.0 거부, 2.2.0 검사의 2.5.0 거부, 2.4.0 사례 무변동, 파일 접근 차단 상태에서의 판정을 확인한다. 주입한 결함 6건(template 참조 미대조, 변질 미대조, 구체화 거부 무시, 의미 문맥과의 멤버 경로 미대조, 생성 풀을 정확 pin으로 읽기, source 직접 mapping 거부)도 모두 잡혔다.

## 7. 한계

- template 하나와 개정 하나만 다루며 개정 chain은 검사하지 않는다.
- 작업공간 검사를 통과한 template에서는 wire 스키마를 어기는 생성 문서가 나올 수 없으므로 이 단계의 픽스처는 없다.
- 값이 source 뷰나 solution-tag가 아닌 slot에 의존하면 거부하나, 이를 담은 픽스처는 없다.
- 선언은 검토자의 로컬 선언이며 증명이 아니라 근거다.
- 픽스처는 합성 데이터이며 제품 지원을 뜻하지 않는다.
- 생성, preview, 채택, 제출 가운데 2.5.0을 쓰는 경로는 아직 없다.
