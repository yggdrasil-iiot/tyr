# P4-F C2b-3: 오류 코드·손실·선택을 비교하는 가상 실행 (editor 2.13.0)

- 날짜: 2026-12-19
- 규칙과 사례: `fixtures/solution-intake/virtual-run-2.13.0/RULES.md`
- 스키마: `editor-contracts/2.13.0/virtual-run.schema.json`
- 구현: `backend/interpretation_virtual_runs_213.py`
- 시험: `scripts/test_p4f_virtual_runs213.py`
- 앞 단계: [C2a](P4-F-C2A-VIRTUAL-RUNS.md), [C2b-1](P4-F-C2B1-STRUCTURE.md), [C2b-2](P4-F-C2B2-SELECTOR.md)

## 1. 목적

C2b-3은 계획된 단일 C2b를 대체하는 세 PR 가운데 마지막이다. 2.10.0(C2a)은 A단계 생성 계약을 preview 엔진에서 실행하고 값이나 차단 사례의 오류 코드 하나(생략 가능)만 비교했다. 2.13.0은 2.11.0과 2.12.0 생성 계약(PLC 워드, 배열 원소, 분산 멤버, selector)을 실행한다. 엔진 보고에서 비교하는 범위도 넓혔다. 차단 사례의 정확한 오류 코드 집합, 값의 손실(예: `loss.rounding`, `loss.precision`), selector의 선택을 함께 비교한다. 2.10.0은 바꾸지 않는다. 가상 실행은 editor 문서이며 아무것도 채택하거나 제출하지 않는다. 생성 계약 자체 검증의 차단 사유도 풀지 않는다. 그 결정은 C4a에서 한다.

## 2. 결정

- 2.10.0을 넓히지 않고 새 버전을 둔다. 2.10.0 스키마는 생성 계약 버전 enum과 기대 결과 형식을 고정한다. 이를 넓히면 이전 문서의 뜻이 바뀐다.
- 차단 사유는 넓은 분류가 아니라 정확한 오류 코드 집합으로 비교한다. 정확한 집합 비교가 더 엄격하며, 엔진 코드는 이미 이름이 정해져 있다.
- 품질과 경고는 기록하지만 비교하지 않는다. 기본 후보를 썼는지는 선택 결과에 이미 기록된다.
- `notCovered`에 `product-overflow`, `product-out-of-range-index`, `unselected-candidates`를 추가한다. 엔진 동작만 비교하며, 이 경우의 제품 동작은 알지 못한다.
- 오버플로와 반올림을 시험하려면 `Int32`로의 cast(엔진에서 유일한 축소 cast)가 필요하다. 기존 2.11.0과 2.12.0 픽스처 생성 계약에는 이 cast가 없다. Tyr가 2.11.0 스냅샷 세트 위에 `Int32` 멤버를 넣은 2.11.0 생성 계약 세 개를 추가했다. `count-int`(결합 워드, 반올림 `half-even`), `temp-int`(배율 적용 온도, `half-even`), `temp-int-exact`(반올림 `exact`)다. 셋 다 2.11.0 검증을 통과한다. 이미 병합된 2.11.0 픽스처는 바꾸지 않는다.

## 3. 동작

- 사례 하나는 2.10.0과 같은 방식으로 엔진을 호출한다. PLC 표본은 바이트(`bytesHex`)로 두고, 시간 정책에 맞춰 품질과 타임스탬프로 감싼다.
- 실제 결과에 `losses`, `warnings`, `selections`를 더한다. `selections`는 `selector`, `requestedIndex`, `selectedIndex`, `defaultUsed`를 담고, `selector` 형식은 `<graph id>/<node id>`다.
- 값 결과는 2.10.0처럼 값·타입·단위가 맞고 손실과 선택까지 같을 때 일치로 본다. 차단 사례는 오류 코드 집합이 같을 때 일치로 본다.
- `summary`에 `lossyOutcomes`(손실이 하나 이상인 값 결과)를 더한다. 검사 순서와 코드는 2.10.0과 같다.

## 4. 사례

총 9개 가상 실행, 29개 사례다.

- 경계값: Int16 최솟값과 최댓값(-32768, 32767), 배열 원소의 UInt16 최댓값(65535), UInt32 최댓값의 결합 워드(Double 4294967295, 정확)를 확인한다.
- 오버플로: `Int32` 최댓값(2147483647)은 통과한다. 최댓값에 1을 더한 값과 UInt32 최댓값은 `value.overflow`로 차단된다.
- 반올림과 cast: `half-even` 반올림은 21.5와 22.5를 22로, -1.5를 -2로 내고 모두 `loss.rounding`을 남긴다. `exact` 반올림에서 21.5는 `value.inexact`로 차단되며 `loss.rounding`도 함께 기록된다. 0.3(0.1 단위)과 -3276.8은 `loss.precision`이 붙은 Double이 된다.
- 결측과 불량 입력: 빠진 워드는 `sample.missing`, 불량 품질 워드는 `quality.bad-input`을 낸다. 둘 다 graph가 실행되기 전에 시간 정책에서 거부된다.
- 범위 밖 정책 차이: `reject`에서는 마지막 후보를 넘긴 인덱스나 음수 인덱스가 `selector.out-of-range`와 `mapping.input-invalid`로 차단된다. `default-candidate`에서는 같은 인덱스가 `defaultUsed`와 함께 후보 0(100)을 낸다.

## 5. 독립 oracle

- 엔진 코드를 읽지 않은 별도 검토자가 규칙, wire 문서, 공개 문서만 보고 기대 결과를 손으로 작성했다.
- 첫 비교는 28개 사례로 진행했고 21개가 일치했다. 2.11.0 실행 7개의 모든 사례가 맞았다. selector 사례 7개는 규칙에 적지 않은 두 점 때문에 어긋났다. `selector` 문자열 형식과, 실패한 graph 노드가 `mapping.input-invalid`도 함께 낸다는 점이다. `RULES.md`에 두 내용을 명시했고, 검토자는 바뀐 문장만 보고 그 항목들을 고쳤다.
- 이후 사례 하나(`high-missing`)를 추가했다. 검토자는 코드를 `quality.missing-input`으로 추정하고 표시해 두었다. `docs/verification/P3-C-RESULTS.md`에 `sample.missing`으로 적혀 있어 그 문서에 맞춰 정했다. 검토자가 쓰지 않은 항목은 이 하나뿐이다. 이 경위는 `ORACLE-NOTES.md`에 모두 적었다.

## 6. 검증

- 범위 안의 9개 가상 실행이 모두 통과했다(29개 중 29개 일치).
- 시험은 23개다. 결함 주입은 16건 모두 잡았다. 처음에 놓친 2건(미검사 생성 계약 digest, 중복 사례 ID)에는 거부 변형과 시험을 추가했다.
- 추가한 생성 계약 3개는 2.11.0 검증을 통과한다. 표현은 조건부이거나 손실이 있다.
- 2.10.0 시험도 통과한다. 2.10.0 경계 검사는 이제 2.13.0 모듈도 허용한다.
- 전체 CI: `scripts/ci_run.py` 68개 모듈, 시험 1702개, 실패 0. `check-ascii-names.sh`, `validate_contracts.py` 통과.

## 7. 계획 854행

계획 854행(독립 oracle과 단계별 preview, 경계값·오버플로·결측·범위 밖 정책 차이, 상태·스크립트 같은 미지원 동작의 불투명 차단 유지)은 C2a와 C2b-3을 합쳐 확인한다.

- 독립 oracle: C2a와 C2b-3에서 마련했다.
- 단계별 preview: 엔진이 단계마다 보고하는 항목(오류 코드, 손실, 선택)으로 해석해 비교한다. 각 trace 행의 값은 비교하지 않는다.
- 경계값·오버플로·결측·범위 밖 정책 차이: 4절 사례에서 다룬다.
- 불투명 동작 유지: 상태는 계속 차단한다. 2.12.0에서는 `previousIndex` 입력을 거부하고, 2.11.0에서는 graph가 표현하지 않는 구조 노드를 미지원으로 둔다. 스크립트와 상태 노드는 A단계처럼 불투명하게 유지한다.

## 8. 한계

- 픽스처는 합성 데이터이며, 제품 지원을 뜻하지 않는다.
- 오버플로, 후보 범위를 벗어난 인덱스, 선택되지 않은 후보에서의 제품 동작은 알지 못한다.
- 단계별 trace 값은 비교하지 않는다.
- 부호 있는 워드 쌍과 Float32 워드 쌍은 다루지 않는다.

## 9. 다음

C단계는 C3a(혼합 템플릿)로 이어진다. C4a에서는 일치한 가상 실행이 `virtual-equivalence-not-run`을 어떻게 풀 수 있을지 정하고 전환 계획(계획 852행)을 작성한다.
