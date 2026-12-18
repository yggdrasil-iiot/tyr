# P4-F B4a: sidecar의 revision 이관

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/transfer-1/RULES.md`
- 구현: `backend/interpretation_sidecar.py`, `backend/interpretation_transfer.py`
- 시험: `scripts/test_p4f_transfer1.py`
- 앞 단계: [B3b xlsx 대조표](P4-F-B3B-XLSX.md), [SI11 검토 이관](P4-F-SI11-TRANSFER.md)

## 1. 범위

B 단계 PR 8개 가운데 일곱 번째다. A 단계에서는 SI11 이관 record를 계산하고 검사만 했고 저장하지는 않았다. B4a는 이관 record를 sidecar에 저장하고 이월된 판단 사본을 뒤쪽 snapshot의 chain에 올린다. 이렇게 chain이 이어지므로 S2에서 한 작업(이월된 사본과 새로 내린 판단)도 같은 규칙으로 S3에 이관된다.

revision 화면과 비교 진입점은 B4b에서 다룬다.

## 2. Schema version 3

이관 record를 담는 수정 불가 테이블 하나를 추가한다. 테이블에는 `review-transfer` 문서 바이트, 그 digest, 양쪽 snapshot digest, 저장 당시 revision이 들어간다.

`PUT /api/interpretations-migrate`는 이제 version 1이나 version 2 sidecar를 version 3으로 올린다. 올리기 전에 `v<old>-r<revision>-<12 hex>.sqlite3` 이름의 backup을 먼저 저장한다. 이전과 마찬가지로 현재 schema version의 backup만 restore할 수 있으며, restore할 때 저장된 모든 이관 record도 다시 검사한다.

## 3. 이관 API

`PUT /api/interpretations-transfer`는 `fromDigest`, `toDigest`, 검토자의 `declaration`(`sourceContinuity`, `mappings`, `retired`)을 받는다. 공통 idempotency key 쓰기 검사를 통과한 뒤 아래 순서로 거부한다.

- 요청 형식이 잘못되었거나 같은 snapshot을 둘 다 넣은 경우 (`sidecar.request`)
- 알 수 없는 snapshot인 경우 (`sidecar.set-unknown`)
- 손상된 세트인 경우 (`sidecar.set-damaged`)
- 같은 snapshot으로 들어오는 이관이 이미 있는 경우 (`sidecar.transfer-exists`)
- 대상 snapshot에 이미 판단이 있는 경우 (`sidecar.transfer-target-reviewed`)
- SI11 검사기가 record를 거부한 경우 (검사기 자체 코드, 예: `transfer.mapping-target-missing`)

S1 입력은 sidecar에 저장된 판단 chain과 평가 결과다. sidecar에는 전환 계획이 없으므로 record의 `workspace`는 `null`로 둔다.

record id는 `tyr/transfer/<S1 digest 12>-<S2 digest 12>`다. Tyr는 계산한 record를 저장하기 전에 SI11 검사기로 검사한다. record와 이월된 사본은 한 번의 쓰기로 함께 저장하고, revision을 1 올린다.

이월 id도 고쳤다. A 단계에서는 이관할 때마다 접미사를 덧붙였지만, 이제는 원본 id 끝의 `.carried.<12 hex>`를 떼어 내고 새 접미사를 붙인다. 여러 revision을 거쳐 이월되어도 접미사가 하나만 남아 200자 제한 안에 든다.

`PUT /api/interpretations-transfers`는 `snapshotDigest`를 받아 그 snapshot으로 들어온 이관과 나간 이관을 읽는다. 각 view는 저장된 두 세트에서 규칙대로 다시 계산한 결과와 저장된 record가 여전히 같은지 읽을 때마다 재검사해 `integrity`로 알리고, `carried`와 `reusable`을 뺀 모든 verdict를 S2 대상과 함께 `reReview`로 돌려준다. 바뀐 의존성은 이 경로로 검토자에게 닿는다. 근거나 closure가 바뀐 판단은 `re-review`, 평가 결과는 `stale`, mapping 없이 이름이 바뀐 노드는 `orphaned`나 `needs-mapping`으로 돌아온다. 검토 보고서 자체는 바뀌지 않았으며, 이월된 사본도 일반 판단과 똑같이 보고서에 나온다.

## 4. 검증

별도의 AI 검토자가 구현을 보지 않고 규칙, SI11 규칙과 oracle, sidecar·검토 규칙, editor 2.1.0 계약, fixture 문서만으로 `oracle.json`(6개 사례, 61개 응답)을 작성했다. 사례는 S2에서 내린 판단이 S3까지 이어지는 S1→S2→S3 chain, 주소 변경으로 노드 판단이 재검토로 돌아가고 평가 결과가 `stale`이 되는 사례, mapping 없는 이름 변경, 순서대로 확인하는 거부 사례, 손상된 record, version 2에서의 migration이다.

첫 비교에서는 6개 사례 가운데 5개가 일치했다. 손상된 record 사례에서 harness 단계가 바이트 하나를 바꿔 record가 JSON으로 읽히지 않게 되었는데, 규칙상 손상된 view에서도 저장된 record의 내용을 그대로 보여 주어야 한다. 이에 선언 사유의 글자 하나만 바꾸어 JSON 파싱은 되지만 digest가 맞지 않도록 harness 단계를 고쳤고, 구현도 이런 record를 읽도록 수정했다. 이후 6개 사례가 모두 일치했다. 별도의 AI 검토자는 직접 계산할 수 없던 digest 하나(judge 단계에서 Tyr가 조합하는 판단의 digest)를 표시해 두었는데, 검토자가 조합한 내용으로 계산한 값이 Tyr가 저장한 digest와 일치했다. 이 내역은 `fixtures/solution-intake/transfer-1/ORACLE-NOTES.md`에 기록했다.

기존 oracle도 함께 갱신했다. `sidecar-2`의 `newer` 사례는 더 높은 schema version으로 쓰던 값을 3에서 4로 바꿨고, `sidecar-1`의 `foreign` 응답은 이제 `schemaVersion` 3을 보고한다. 두 변경 모두 각 ORACLE-NOTES에 기록했으며 나머지는 바뀌지 않았다.

추가 시험도 돌렸다. 이월 id는 40차례 이관을 거쳐도 접미사가 하나만 유지되며 200자를 넘지 않는다. 저장된 이관 행은 수정하거나 삭제할 수 없다. 이관 뒤 S1에 판단을 더해도 record는 `ok`로 남고, record 바이트가 그대로여도 저장된 사본 행이 사라지면 `damaged`가 된다.

- 결함 주입: 15건을 모두 잡았다. 처음 돌렸을 때 놓친 2건(이관 뒤에 저장된 입력을 쓰는 결함, `integrity`를 다시 계산하지 않는 결함)은 위의 마지막 두 시험을 더해 잡았다.
- 이 PR에서는 화면 변경이 없어 브라우저 확인을 하지 않았다.
- 전체 CI: `scripts/ci_run.py` 61개 모듈, 시험 1575개, 실패 0. `check-ascii-names.sh`, `validate_contracts.py` 통과.

## 5. 남은 것

- B4b: 비교 진입점을 둔 revision 화면, 격리 환경 브라우저 인수 시험, 계획 항목 점검.
- B 단계 범위 밖: sidecar 내 전환 계획 저장, Bifrost의 이관 반영 방식, 다시 나타나는 키 처리, Mimir 안정 id 힌트.
