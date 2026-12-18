# P4-F B2a: 해석 자료 가져오기 화면과 최종 tag 탐색

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/explore-1/RULES.md`
- 구현: `backend/interpretation_explore.py`, `frontend/interpretations.js`
- 시험: `scripts/test_p4f_explore1.py`
- 앞 단계: [B1b sidecar](P4-F-B1B-SIDECAR.md)

## 1. 범위

B 단계 여덟 개 PR 가운데 세 번째다. 해석 작업의 첫 화면을 추가한다. 담당자는 이 화면에서 sidecar를 시작하고, 세 문서(snapshot, source bundle, profile)를 한꺼번에 가져온 뒤 저장된 snapshot 묶음을 최종 tag부터 탐색한다. 판단, 보류, 추가 근거 요청은 B2b에서 다룬다. 화면 계획 항목은 B2b를 마친 뒤에 완료 표시한다.

새 API는 `PUT /api/interpretations-explore`다. 1단계(자료 준비)에 "해석 자료 탐색" 탭을 새로 둔다.

## 2. 탐색 규칙

- 탐색은 읽기만 한다. 읽기 전용 연결 하나만 쓰고, 쓰기는 하지 않으며, revision도 바뀌지 않는다. 시험에서는 탐색 전후의 sidecar 파일 바이트를 비교한다.
- 개요 응답은 snapshot의 분석 범위, 모든 미해석 항목, 원본 계층 구조(각 노드와 그 노드를 포함하는 `contains` edge의 소유자), 최종 tag 목록을 돌려준다. 최종 tag는 종류가 `tag`이면서 다른 노드가 읽지 않는 노드다. 곧, `contains`가 아닌 edge 가운데 접근 방식이 `read`나 `event`인 edge가 가리키지 않는 노드다. 각 최종 tag마다 closure 완결성, 의존 노드 수, closure에 닿는 미해석 항목, 현재 저장된 평가를 함께 싣는다.
- 미해석 항목의 노드, edge, 영향받는 노드 가운데 하나라도 endpoint의 closure 안에 있으면 그 미해석 항목은 이 endpoint에 닿는 것으로 본다.
- endpoint 보기는 `docs/P4-F-CLOSURE.md`의 closure를 돌려준다. closure 안의 노드와 각 노드의 claim 및 원본 locator, edge와 참조 문구, closure에 닿는 미해석 항목, 대상이 이 closure 안에 있는 저장된 결정(노드, edge, closure 노드의 claim, 또는 닿는 미해석 항목), 그리고 현재 평가가 표시된 이 endpoint의 저장된 평가 목록을 함께 싣는다. 묶음의 검토 이력이 손상된 경우에는 결정과 평가 목록을 싣지 않고 응답에 손상 사실을 밝힌다.
- 최종 tag뿐 아니라 계층 구조의 모든 노드를 endpoint로 열 수 있다. Kepware 형식을 본뜬 합성 묶음에서 평가가 붙은 endpoint `n.k-d1-speed`는 다른 tag가 읽고 있으므로 최종 tag가 아니다.
- 응답은 담는 모든 필드에 이름을 붙인다. 검토자가 원본을 찾아갈 수 있도록 locator와 참조 문구는 돌려주되, 원본 바이트, 노드 페이로드, 네임스페이스, 원본 경로는 돌려주지 않는다. 시험에서는 어떤 응답에도 이 키들이 들어 있지 않음을 확인한다.
- 거부 응답은 다음과 같다.
  - sidecar 준비 안 됨: 409 `sidecar.<state>`
  - 요청 키 오류: 422 `sidecar.request`
  - 알 수 없는 snapshot: 422 `sidecar.set-unknown`
  - 손상된 묶음 바이트: 409 `sidecar.set-damaged`
  - 알 수 없는 endpoint: 422 `sidecar.endpoint-unknown`

## 3. 화면

- 같은 출처로만 요청을 보내고, 출력하는 모든 값을 이스케이프하며, 기존 `Content-Security-Policy`에 맞춰 인라인 스크립트를 쓰지 않는다. 가져올 때마다 새 idempotency key와 화면이 읽은 revision을 함께 보낸다.
- 로컬 서버를 띄워 브라우저에서 확인했다. sidecar 시작, 결정 두 건과 평가 한 건이 든 Kepware 형식 합성 묶음 가져오기, 개요 보기, `n.k-d1-speed`의 endpoint 보기(edge 두 개, 결정 두 건, 현재 평가)를 차례로 확인했고 콘솔 오류는 없었다.

## 4. 검증

- 별도의 AI 검토자가 구현 코드를 읽지 않고 규칙, 사례, fixture 문서만 보고 `oracle.json`(13개 사례, 응답 16개)을 작성했다. 처음 12개 사례는 첫 비교에서 모두 일치했다. 결함 주입에서 영향 노드로만 closure에 닿는 미해석 항목을 다루는 사례가 없음을 확인하고 Mimir pio 형식 fixture로 사례 하나를 더했다. 같은 검토자가 같은 제약으로 기대값을 썼고 이 사례도 첫 비교에서 일치했다. 경위는 `fixtures/solution-intake/explore-1/ORACLE-NOTES.md`에 적었다.
- 결함 주입: 처음 17개 결함 가운데 12개를 잡았다. 놓친 5개 중 하나는 관찰할 수 없는 결함(`contains` edge에는 접근 방식이 없다)이었고, 하나는 결함을 약하게 심은 경우였으며, 셋은 fixture가 다루지 않는 경우였다. 사례를 더하고 결함을 고친 뒤 14개를 모두 잡았다.
- fixture가 다루지 못한 경우가 둘 있다. 하나는 edge만으로 closure에 닿는 미해석 항목이다(모든 fixture에서 그 edge의 소유자가 영향받는 노드에도 들어 있다). 다른 하나는 두 `contains` edge에 동시에 포함된 노드다(어느 fixture에도 없다). 이 두 규칙은 구현했지만 시험하지 못했다.
- 전체 CI: 57개 모듈, 시험 1550개, 실패 0.

## 5. 남은 것

- 화면에서 판단, 보류, 근거 요청을 처리하는 기능과 단일 검토 보고서 모델(B2b), 반환 문서(B3), revision 이전(B4)이 남아 있다.
- restore와 migration은 아직 화면이 없어 API로만 쓴다.
