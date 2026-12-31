# P4-L 라인 설정(설비 대장에서 작업본 만들기)

## 범위

새 라인을 올릴 때 모든 문서를 손으로 작성하지 않도록 한다. 설비마다 대장 행 하나와 설비 종류마다 유형 정의 하나를 받아 작업본 문서를 만든다.

`backend/line_onboarding.py`는 작성자가 편집기에서 직접 작성하는 문서만 만든다(equipment, connection, source-definition, semantic-definition, target-instance, mapping-set, equipment-hierarchy, server certificate, work-order command-binding). 새 계약 종류는 발행하지 않는다. 저장은 일반 편집과 같은 검사를 거치며, 승인은 Bifrost에 남는다. 장치와는 통신하지 않는다.

## 입력

- `setup.json`(편집기 계약 `line-setup` 1.0.0): 스트림 ID, 계층 ID, 대장 파일, 유형 파일 목록, OPC UA 서버 목록(접근 프로필, 네임스페이스 URI, 인증서 파일), 명령 그룹과 에지, 작업지시 발행자를 적는다.
- `*.type.json`(편집기 계약 `equipment-type` 1.0.0): 의미 정의, 신호 목록(노드 접미사, 값 형식, 단위, 변환), 시간 정책, 작업지시 Method를 적는다. 주체(principal)와 허용 값은 유형에 넣지 않는다. 현장 정책에 속한다.
- `register.csv`: UTF-8 인코딩을 사용한다. 헤더는 정확히 `equipmentInstanceId,label,equipmentLevel,parent,type,server,nodePrefix,overrides,hold`여야 한다.

| 열 | 설명 |
| --- | --- |
| `equipmentInstanceId` | 공장이 부여한 ID. 주소나 행 번호로 만들지 않는다. |
| `label` | 설비 표시 이름. |
| `equipmentLevel` | OPC 10030 ISA-95 계층 이름. |
| `parent` | 상위 설비 ID. |
| `type` | `id@version` 형식. 기계가 아닌 장소는 비워 둔다. |
| `server` | `setup.json`에 정의한 서버 ID. |
| `nodePrefix` | 노드 식별자의 공통 앞부분. |
| `overrides` | `signal=node;signal=node` 형식. 유형 규칙을 따르지 않는 신호의 전체 노드를 적는다. |
| `hold` | 아직 문서를 생성하지 않는 사유. |

유형에 정의된 신호가 없는 설비는 별도 유형을 만들거나 `hold`로 둔다. 값을 임의로 지어내지 않는다.

## 실행

```bash
python backend/line_onboarding.py plan --db line3.sqlite3 --setup fixtures/line-onboarding/setup.json
python backend/line_onboarding.py apply --db line3.sqlite3 --setup fixtures/line-onboarding/setup.json --plan-sha256 <plan이 출력한 값>
python backend/line_onboarding.py submit --db line3.sqlite3 --id line3-1 --by <제출자>
```

- `plan`은 작업본에 아무것도 쓰지 않고 저장과 같은 검사를 수행한다.
- `apply`는 `plan` 이후 입력이나 작업본이 바뀌었으면 실행을 거부한다.
- `submit`은 Bifrost의 `mapping validate`, `approve`, `publish`가 읽는 제출 폴더를 만든다.
- 생성된 db 파일은 편집기에서도 열 수 있다.
- `--bifrost-jar`와 `--mapping-registry`를 함께 주면 `submit`이 현재 릴리스를 기준으로 기록한다.

## 명령이 바꾸는 신호

설비 유형 정의(`*.type.json`)의 `workOrderMethod`에 `changedSignals`를 선택적으로 적는다. Method 호출이 성공하면 값이 바뀌는 신호 ID를 중복 없이 1~16개 지정한다. 유형에 없는 신호와 방문 확인에 쓰는 신호(`unitSignal`, `visitSignal`, `presentSignal`)는 거부한다. 방문 신호는 Method를 실행해도 되는지 판단하는 값이다.

`changedSignals`를 적으면 계약 2.32.0 명령 연결 문서가 만들어지고 `effects`에 해당 신호의 매핑이 들어간다. 에지는 명령 전후의 값을 명령 원장에 남긴다. Bifrost의 `gates tag-history`는 이 원장을 바탕으로 태그 변경을 명령과 대조한다.

`changedSignals`를 적지 않으면 계약 2.31.0 문서가 만들어진다. 태그 이력은 해당 설비를 `effects-undeclared`로 보고하며, 선언하지 않은 유형은 보고서의 `changesUndeclared`에 나타난다.

설비 유형 정의의 신호마다 `maxAgeMs`(1~86,400,000ms)를 선택적으로 지정한다. 값을 지정하면 해당 신호 매핑은 유형 전체 시간 정책(`temporalPolicy.maxAgeMs`) 대신 이 값을 쓴다. 선택된 체결 공정과 선택 횟수처럼 명령이 있을 때만 바뀌는 신호는 소스 시각이 마지막 변경 시각에 머문다. 유형 전체 기준인 5초를 그대로 쓰면 Mimir `preflight`가 이런 신호를 `preflight.stale`로 지적한다. 픽스처는 두 신호에 상한인 하루를 지정한다. 하루가 넘게 바뀌지 않은 신호는 여전히 지적한다.

## 용접 제어기의 단위

저항 용접 제어기는 용접 전류, 통전 시간, 가압력을 kA, ms, kN으로 낸다. 유형 정의의 신호 단위에는 UCUM 표기인 이 세 코드를 적을 수 있다. A에서 kA로 바꾸는 것 같은 단위 변환은 하지 않으며, 소스와 의미 정의의 단위가 같아야 한다.

이 단위를 쓰는 의미 정의, 소스 정의, 매핑은 계약 2.33.0 문서로 만들고 제안도 2.33.0이 된다. 다른 설비의 문서는 전과 같은 버전으로 남는다. 예제는 `fixtures/line-onboarding/weld-controller.type.json`이다.

## 상태 부호의 뜻

설비는 상태를 숫자 부호로 내고, 매핑의 `enum-map`이 그 부호를 문자열 값으로 바꾼다. 유형 정의의 상태 프로퍼티에는 그 값마다 OPC 40001-1 MachineryItemState의 네 상태(NotAvailable, OutOfService, NotExecuting, Executing) 가운데 하나를 뜻으로 적을 수 있다. 막힘과 자재 대기는 이 표준의 상태가 아니므로 두 경우 모두 NotExecuting으로 적고, 기다린 이유는 라인의 기록에서 찾는다.

`enum-map`이 만들 수 있는 값이 뜻 목록에 없으면 거부한다. 설비가 보낸 문자열을 그대로 쓰는 매핑에는 어떤 값이 올지 정해져 있지 않으므로 뜻을 적을 수 없다. `enum-map`에 없는 부호는 나쁜 품질이 된다.

뜻을 적은 의미 정의는 계약 2.34.0 문서가 되고 제안도 2.34.0이 된다. 뜻을 바꾸려면 의미 정의의 버전을 올린다. 같은 버전으로 뜻만 바꾸면 Bifrost가 발행을 거부한다. 예제는 `fixtures/line-onboarding/transfer-station.type.json`이다.

## 두 번째 실행

이전 실행이 쓴 결과와 비교한다. 내용이 같으면 버전을 유지한다. 내용이 바뀌면 다음 minor 버전을 올리고, 이를 참조하는 문서도 함께 올린다.

보고서는 설비를 신규(new), 변경(changed: 설비 동작이 바뀜), 참조(references: 참조하는 버전만 바뀜), 변경 없음(unchanged: 개수)으로 묶어 보여 준다.

같은 입력은 항상 바이트까지 같은 결과를 만든다. 바뀐 것이 없으면 저장하지 않는다. 내보내기 날짜만 바뀌면 변경으로 보지 않는다.

유형은 새 버전으로만 바꾸며, 설비는 대장 행이 지정할 때만 새 유형으로 옮긴다. 대장에서 빠지거나 새로 `hold`가 된 설비는 `--remove`를 줄 때만 제거한다. 다시 돌아와도 이전 버전 번호를 재사용하지 않는다. 작성자가 손으로 추가한 문서는 그대로 남는다.

## 거부하는 경우

- 잘못된 행이 있는 경우(모든 잘못된 행을 줄 번호와 함께 한꺼번에 보고한다)
- 두 신호가 같은 노드를 읽는 경우
- `parent`가 대장에 없는 경우
- 유형에 Method가 있는데 서버 인증서가 없거나 설정에 명령 에지가 없는 경우
- `changedSignals`가 유형에 없는 신호나 방문 확인에 쓰는 신호를 가리키는 경우
- 새 버전을 올리지 않고 유형을 바꾼 경우
- 이전 실행 이후 생성된 문서를 손으로 편집한 경우
- 라인 크기가 작업본 하나를 넘는 경우

## 규모

Windows에서 신호 5개와 Method 1개를 가진 합성 너트러너로 측정했다.

- 100대: 제출 파일 1,808개, 1.8 MB, `plan` 21초, `apply` 26초, `submit` 21초, Bifrost 승인 10초, 발행 24초.
- 170대: 파일 3,068개, Bifrost의 `validate`, `approve`, `publish`를 통과했다(승인 16초, 발행 41초, 승인 기록 2.0 MB).

한계는 작업본 크기 1.9 MB로, 이 종류 설비 기준 약 173대다. 지금 픽스처의 너트러너는 신호가 7개라 100대 작업본이 1.5 MB이고 한계는 125대다. 더 큰 라인은 스트림 두 개로 나눈다.

## 시험

`scripts/test_line_onboarding.py`로 시험한다. 픽스처는 `fixtures/line-onboarding`에 있으며 너트러너 3대(일반 1대, 주소 재정의 1대, `hold` 1대)로 구성한다. 마지막 시험은 제출물을 Bifrost 게이트에 넘겨 검증한다.
