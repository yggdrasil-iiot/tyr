# P4-F B1b: sidecar schema 2, 검토 이력과 backup·restore

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/sidecar-2/RULES.md`
- fixture 생성기: `scripts/generate_sidecar_2.py`
- 구현: `backend/interpretation_sidecar.py`
- 시험: `scripts/test_p4f_sidecar2.py`
- 앞 단계: [B1a sidecar](P4-F-B1A-SIDECAR.md)

## 1. 범위

B 단계 PR 8건 중 두 번째다. schema 2에서는 저장된 snapshot의 검토 결정과 endpoint 평가, backup·restore, schema 1 sidecar를 명시 요청으로만 올리는 migration을 추가한다. 이번 PR로 sidecar 계획 항목을 완료로 표시한다.

새 API는 다음과 같다.

- `PUT /api/interpretations-decision`
- `PUT /api/interpretations-assessment`
- `PUT /api/interpretations-backup`
- `PUT /api/interpretations-restore`
- `PUT /api/interpretations-migrate`

## 2. 검토 이력

결정은 이미 저장된 결정 뒤에 붙였을 때 기존 intake 결정 검증을 통과해야만 snapshot의 결정 연쇄에 추가한다. 이 snapshot과 안에 있는 대상을 가리켜야 하며 직전 결정과 이어져야 한다. 결정을 건너뛴 연쇄는 거부한다(`editor.chain-broken`).

평가는 snapshot, profile, 앞서 저장된 결정과 대조해 검증한다. 선언한 closure가 계산 결과와 다르면 거부하고(`editor.closure-mismatch`), 참조한 결정 중 저장되지 않은 것이 있으면 거부한다(`pin.decision-unknown`). 같은 평가를 다시 보내면 revision을 올리지 않고 `stored: false`를 반환한다. 같은 endpoint에 나중 평가가 들어와도 이전 평가를 대체하지 않고 둘 다 목록에 남기며, 나중 평가에 현재 표시를 단다.

모든 쓰기는 가져오기와 같은 sidecar revision 하나와 같은 idempotency key 집합을 함께 쓴다. 바이트나 검토 이력이 깨진 세트는 새 결정과 평가를 거부한다(`sidecar.set-damaged`).

검토 무결성은 읽을 때마다 다시 계산해 세트마다 `review`로 보고하며, 어떤 항목도 버리지 않는다.

## 3. backup·restore

backup은 임시 이름으로 전체 사본을 쓴 뒤 `<stem>.interpretations.backups/`로 옮긴다. 쓰기 잠금을 잡은 상태에서 별도 읽기 전용 연결로 읽기 때문에 중간에 다른 쓰기가 끼어들지 않는다. revision은 바뀌지 않는다.

restore는 먼저 backup을 전용 파일로 복사해 그 사본을 검증한다. schema 2인지, 이 workspace 데이터베이스에 묶여 있는지, sidecar ID가 같은지, 모든 세트의 바이트와 검토 이력이 온전한지 확인한다. 하나라도 어긋나면 거부한다(`sidecar.backup-invalid`). 검증을 통과하면 현재 sidecar를 별도 backup으로 저장한 뒤 한 트랜잭션 안에서 내용을 교체한다. revision은 현재 값보다 1 커지므로, restore 전에 sidecar를 읽은 창은 오래된 revision으로 거부된다.

저장된 행은 불변이다. `UPDATE`와 `DELETE`를 거부하는 트리거는 restore가 자기 트랜잭션 안에 보호 행을 넣어 둔 동안만 예외로 허용하며, 다른 연결에서는 이 행을 볼 수 없다.

workspace 데이터베이스와 sidecar는 한 쌍으로 함께 restore하지 않는다. 그렇게 묶여 복구된다고 보장하지도 않는다.

## 4. migration

schema 1 sidecar는 `older` 상태로 열리며 읽기 전용이다. `PUT /api/interpretations-migrate`를 호출하면 먼저 `v1-` backup으로 저장한 뒤, 한 트랜잭션 안에서 schema 2 테이블과 트리거를 추가하고 revision을 1 올린다. `v1-` backup은 schema 2 sidecar로 restore할 수 없다.

상태 판정 순서도 바꿨다. 이제 `older`보다 `foreign`을 먼저 확인하므로, 복사하거나 옮겨 온 schema 1 sidecar가 다른 workspace 것 대신 migration되지 않는다.

## 5. 검증

- fixture: 2.7.0 계약 fixture의 합성 Kepware 유사 snapshot에 붙는 결정 5건, 다른 snapshot의 결정 1건, 생성기가 만든 `n.k-d1-speed` endpoint 평가 3건(그중 1건은 closure에서 노드 하나를 뺀 사례)을 구성했다.
- 별도의 AI 검토자가 구현을 읽지 않고 규칙, 사례, fixture 문서만 보고 `oracle.json`(26개 사례, 115단계)을 작성했다. 첫 비교에서 26개 모두 일치했다.
- 현재 schema 버전이 2로 올라가면서 schema 1 oracle의 기댓값 두 곳을 고쳤다("newer" 사례는 버전 99를 쓰고, 복사한 sidecar는 schema 2를 보고한다). 이 내용은 `sidecar-1/ORACLE-NOTES.md`에 남겼다.
- 추가 시험: 모든 저장 테이블이 restore 밖에서 `UPDATE`와 `DELETE`를 거부하고 restore 뒤 보호 행이 남지 않는지, restore가 backup 원본을 건드리지 않고 교체 전 내용을 따로 저장하는지, 두 창이 같은 revision에서 동시에 결정을 보낼 때 한쪽만 통과하는지, migration이 schema 1 파일을 backup으로 남기는지, 다른 sidecar나 다른 workspace에 묶인 backup을 거부하는지를 확인했다.
- 시험 중 발견한 결함 1건: 쓰기 잠금을 잡은 연결에서 그대로 복사를 시도하면 끝없이 대기했다. 복사를 별도 읽기 전용 연결에서 읽도록 고쳤다.
- 결함 주입: 17개 결함을 심었고 첫 실행에서 17개 모두 잡혔다.
- 전체 CI: 56개 모듈, 시험 1548개, 실패 0.

## 6. 남은 것

- 화면, 검토 보고서, 반환 문서(B2, B3)와 개정 이관(B4).
- editor는 backup 파일을 지우지 않는다. 정리는 사용자 몫이다.
