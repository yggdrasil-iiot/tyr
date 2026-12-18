# P4-F SI02: 두 생성 계약의 비교

- 날짜: 2026-12-18
- 함수: `backend/interpretation_compare_27.py` (`compare_27`)
- 규칙: `fixtures/solution-intake/compare-2.7.0/RULES.md`
- fixture 생성기: `scripts/generate_compare_27.py`
- 시험: `scripts/test_p4f_compare27.py`

## 1. 범위

합성 세트 계획 항목을 이루는 세 PR 중 둘째다. SI09가 editor 2.7.0을 넣었고, 이번 PR이 SI02이며, 다음 SI04에서 항목을 체크한다.

SI02는 서로 다른 두 가상 형식이 같은 정의를 서술하는 경우를 다룬다. 네이티브 식별자와 원문은 그대로 두고 동등 입력 후보로 수렴시키며, 의미 병합은 명시 결정으로 남긴다. 어느 쌍이 수렴하는지는 시험 작성자가 독립으로 선언한다.

새 계약 버전과 새 거부 코드는 넣지 않는다.

## 2. 비교 대상

비교 대상은 Tyr가 작성한 1.1.0 snapshot 세트 둘이다.
- `synthetic-oven-tag-like`: 공학 단위 태그 `Oven1.Temp`를 발행한다.
- `synthetic-oven-register-like`: 원시 레지스터 `Ch1.Oven1.TempReg`와 여기에 scale `0.1`을 적용해 계산한 공학 단위 태그 `Ch1.Oven1.Temperature`를 발행한다.

양쪽은 각자의 snapshot, 네이티브 키, editor 2.7.0 계약을 유지한다. 비교 전에 양쪽 계약 모두 `check_generation_contract_27`로 검사한다.

## 3. 판정

비교 키는 의미 정의 pin, 멤버 경로, 의미 문맥(id, version, digest), 대상 인스턴스 pin과 그 설비로 구성한다. 이 중 하나라도 다르면 관계는 `not-comparable`이 되고, 다른 항목을 `differs`에 적는다.

키가 같을 때 양쪽 정적 적합이 타입과 단위 모두 `match`면 `candidate`, 아니면 `different-output`으로 판정한다. 멤버가 같으므로 양쪽 정적 적합이 `match`라는 사실만으로 두 출력의 타입과 단위는 이미 멤버와 일치한다. 두 출력이 서로 같더라도 멤버와 다르면(둘 다 `Int32`) `different-output`이다.

- `confirmation`: 업무 적합이 확정된 쪽의 수를 `none`, `one`, `both`로 센다.
- `sides`: 각 쪽의 계약, snapshot digest, endpoint 네이티브 키, 출력, 표현, 업무 적합을 계약 digest 순으로 정렬해 담는다. 인자 순서를 바꿔도 결과는 같다.
- `inputTransform`: 입력 단계, cast 단계를 포함한 graph 연산, 표현 중 어느 항목이 다른지 참고 정보로만 남긴다(`compared: "not-compared"`). 판정 축이 아니다. 계수를 비교하지 않으면 늘 불명으로 남기 때문이며, 이 결정은 2.7.0 문서에 적었다.

결과에는 병합 여부 플래그를 두지 않는다. 병합은 검토자의 명시 결정으로 남는다.

## 4. 검증

비교 쌍 9개를 검증한다.
- 두 형식의 수렴 (`candidate`, 양쪽 확정)
- 한쪽 업무 적합 불명 (`candidate`, 한쪽 확정)
- Double 출력과 Int32 출력 (`different-output`)
- 같은 태그 `Oven1.Temp`를 다른 설비 인스턴스용으로 읽은 경우 (`not-comparable`, 대상과 설비 차이)
- 다른 멤버 (`not-comparable`)
- 같은 계약 두 번 (`candidate`)
- 같은 레지스터에 Double cast와 Int32 cast를 둔 경우 (연산만 다름)
- 두 Int32 출력 (`different-output`)
- 2.4.0 계약 (`contract.version-unsupported`)

별도의 AI 검토자가 함수를 읽지 않고 규칙과 fixture만 보고 `oracle.json`을 작성했다. 첫 대조에서는 당시 있던 7개 쌍이 모두 일치했다. 이후 결함 주입에서 드러난 빈틈을 메우려 2개 쌍을 추가했고, 같은 검토자가 그 기대 결과를 보태어 최종 oracle에서 9개 쌍 모두 일치했다.

결함 주입에서는 처음에 결함 8개를 넣어 6개를 잡았다. '출력 미비교'는 동등 변형이었다. 멤버가 같으면 두 `match` 정적 적합이 이미 양쪽 출력을 고정하므로, 함수와 규칙에서 출력 비교를 뺐다. '정적 적합 미요구'는 시험 사례가 없어 놓쳤고, 두 Int32 출력 쌍을 추가해 보완했다. 최종 실행에서는 남은 7개 결함을 모두 잡았다(키에서 설비 누락, 키에서 멤버 경로 누락, 정적 적합 미요구, `confirmation` 미집계, `sides` 미정렬, 버전 미검사, cast 단계 미기재).

시험은 생성 파일 일치, oracle 일치, 양쪽 순서를 바꾼 동등성, 거부가 비정상 종료가 아닌 계약 위반이라는 점, 병합 없음, 입력 불변, 두 형식의 서로 다른 네이티브 키와 snapshot, 파일 접근을 막은 상태의 비교를 확인한다.

`fixtures/solution-intake/synthetic-1.1.0/si-trace.json`에 이 시험을 가리키는 SI02 행을 추가했다. 시험 사례 자체는 두 세트가 아니라 compare-2.7.0에 둔다.

## 5. 한계

- 검토 결정은 대상 인스턴스가 아니라 한 snapshot의 노드를 가리킨다. `same-tag-other-equipment`에서 다른 오븐의 계약은 첫째 오븐 계약을 뒷받침한 `Oven1.Temp` 검토 결정을 그대로 재사용한다. 두 계약 모두 검사를 통과하며, 대상과 설비 차이만이 이 쌍을 `not-comparable`로 만든다.
- 출력이 같고 scale 계수가 다른 두 계약도 `candidate`로 남는다. 계수 비교는 하지 않는다(C 단계).
- 한 번에 계약 둘만 비교하며, 여러 계약을 묶지 않는다.
- fixture는 합성 데이터이며 제품 지원을 뜻하지 않는다.
