# P4-F 합성 시나리오 세트와 SI 추적

- 날짜: 2026-12-18
- 규칙: `fixtures/solution-intake/synthetic-1.1.0/RULES.md`
- 생성기: `scripts/generate_synthetic_profiles.py` (`--check`)
- 시험: `scripts/test_p4f_synthetic.py`

## 1. 세트의 성격

Tyr가 작성한 1.1.0 스냅샷 세트는 두 개다. `synthetic-pio-like`는 노드 29개, capture `partial`, depth limit 4이며 파일 2개 중 1개는 넘겨받지 않았다. `synthetic-kepware-like`는 노드 19개, capture `unknown`, depth limit 3이다.

두 세트는 가상 프로필이다. PIO·Kepware를 비롯한 어떤 제품의 내보내기 형식도 아니며, 해석기 출력도 아니고 artifact 바이트도 싣지 않는다. Mimir의 합성 세트는 바이트 사본 그대로 두고 `cases.json`에서 수정 없이 참조한다. 시험 통과는 주어진 스냅샷을 Tyr가 어떻게 판정하는지만 보이며, 해석기가 그 스냅샷을 만드는지(Mimir의 시험)나 제품 지원 여부를 뜻하지 않는다.

## 2. 사례와 기대 결과

사례는 모두 31건이다(`synthetic-pio-like` 13건, `synthetic-kepware-like` 9건, Mimir의 pio-like 5건, Mimir의 kepware-like 4건). 각 사례의 oracle은 전체 closure 결과, 전환 차단 사유(`write`, `stateful`, `state-unknown`), 그리고 closure 범위에서 candidate 계획 가능 여부(완결이고 차단 사유 없음)를 적는다. 평가 축은 이 세트에서 정하지 않는다. 새 closure 규칙은 추가하지 않았다.

## 3. 독립 oracle

별도 AI 검토자가 구현을 읽지 않고 규칙 파일, `docs/P4-F-CLOSURE.md`, 스냅샷만 보고 `oracle.json`을 작성했다. 규칙과 픽스처를 먼저 커밋한 뒤 oracle, 시험 순으로 넣었다. 첫 비교에서 31건 모두 일치했다.

검토자가 선택한 해석은 다음과 같으며 모두 구현과 일치했다.
- 미해석 항목은 자체 노드, 자체 edge, 영향받는 노드 중 어느 쪽에 걸려도 붙는다.
- contains 순환은 closure 노드를 포함할 때 보고하며 순환 사유와 같은 형식으로 적는다.
- write 대상은 전개된 closure 노드에서만 가져온다.
- depth limit에 닿은 노드에 평가 edge가 없으면 일반 leaf 검사를 적용한다.

## 4. 관찰

Mimir의 pio-like 세트에는 `Line1.Reset`과 그 스크립트 사이에 edge가 없다. 그래서 endpoint `n.line1-reset`은 설명 없는 leaf로만 미완결이 되며, 스크립트의 write와 상태는 스크립트 자체가 endpoint일 때만 드러난다.

Tyr 세트에서는 contains로 묶인 스크립트 중 값을 계산하는 쪽에 입력 edge도 함께 두었다(`n.p-count`, `n.p-reset`). 반면 다른 곳에만 write하는 쪽은 closure 밖에 남는다(`n.p-mode`, D0 형태). 일반 생성 계약에서 contains로 포함된 불투명·상태 보유·write 노드를 기본 거부할지는 의미·생성 계약 PR에서 정한다.

## 5. SI 추적

`si-trace.json`은 SI 13개(SI01, SI02, SI03, SI04, SI05, SI06, SI07, SI08, SI09, SI10, SI12, SI16, SI17)의 목록을 담는다. 각 항목에는 이 사례들이 다루는 stage A 몫, 연결된 사례와 시험, B·C·D 또는 Mimir에 남긴 몫을 적는다. SI02는 `fixtures/solution-intake/compare-2.7.0`의 사례로, SI04는 `fixtures/solution-intake/structure-2.7.0`의 사례로, SI09의 판정 부분은 editor 2.7.0 생성 계약으로 다룬다. SI02·SI04 행의 사례는 이 세트가 아니라 각 폴더에 있다. SI11은 `scripts/test_p4f_transfer.py`가 다루고, SI13~SI15와 SI18은 B와 D의 몫이다. 시험은 모든 사례가 추적되는지, 추적된 사례가 모두 있는지, 이름이 적힌 시험이 모두 있는지 확인한다.

## 6. 검증

`scripts/test_p4f_synthetic.py`에는 시험 10개가 있다.
- 생성 파일 최신 여부와 수신 검증
- 가상 세트 표시와 `artifacts` 폴더 없음 확인
- oracle 일치 확인
- 목록 순서 섞기
- SI 추적 검증
- 변조 거부 4건: 대상을 바꾼 edge는 `editor.closure-mismatch`, 변경한 locator는 `digest.mismatch`, 다른 스냅샷에 고정한 평가는 `pin.snapshot-mismatch`, 상태 보유나 write endpoint 위의 candidate 계획은 `editor.plan-blocked`로 거부
- 파일 접근을 막은 상태에서 전체 사례 판정

주입한 결함 5건도 모두 잡아냈다.
- 수신 검사가 파일을 읽음
- `stateful`을 차단 사유로 보지 않음
- contains를 평가로 따라감
- 모호한 edge의 후보 중 첫째를 고름
- 추적된 시험을 지움
