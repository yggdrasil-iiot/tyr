# P4-F B2b: 화면 판단과 단일 검토 보고 모델

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/review-1/RULES.md`
- 구현: `backend/interpretation_review.py`, `backend/interpretation_sidecar.py`, `frontend/interpretations.js`
- 시험: `scripts/test_p4f_review1.py`
- 앞 단계: [B2a 탐색](P4-F-B2A-EXPLORE.md)

## 1. 범위

B 단계 PR 8개 가운데 네 번째다. 검토자가 화면에서 쟁점을 판단할 수 있게 하고, 화면과 B3에서 돌려줄 모든 파일이 투영할 단일 검토 보고 모델을 추가한다.

새 API는 `PUT /api/interpretations-judge`와 `PUT /api/interpretations-report`다.

B2a 문서의 계획 표시를 바로잡는다. MVP-PLAN의 화면 항목에는 두 출처 비교와 revision 비교 진입점도 들어 있다. 두 진입점은 B4b의 revision 화면과 함께 들어가므로 이 항목은 B2b가 아니라 B4b 뒤에 완료 표시한다.

## 2. 화면에서 판단

검토자는 대상(endpoint의 쟁점, 또는 closure의 노드·edge·claim·맞닿은 미해석 항목)과 editor 계약의 판단값 여섯 가지(확인, 보류, 의도된 예외, 수정 필요, 다른 항목 참조, 근거 필요) 가운데 하나를 고르고, 검토자 이름·사유·근거(한 줄에 하나씩)를 적는다. '수정 필요'를 고르면 수정 제안의 필드와 값도 함께 입력한다.

검토 판단 문서는 Tyr가 조립한다. 식별자는 `tyr/review/<snapshot digest 앞 12자>/<n>`, 근거 기준은 `declared-by-reviewer`, `decidedAt`은 서버 시각, `previousDecisionDigest`는 마지막으로 저장된 판단의 digest로 채운다. 조립한 문서는 통째로 보낸 판단과 똑같이 schema, 대상, 체인을 검증하고 저장한다. 화면은 판단 문서 전체를 보내지 않는다.

idempotency key는 시각을 뺀 요청 필드 전체를 묶어 계산한다. 시계가 흐른 뒤 같은 요청을 다시 보내도 첫 응답을 그대로 돌려준다.

판단은 뒤에 덧붙일 뿐 수정하거나 지우지 않는다. 같은 대상에 판단을 다시 남기면 나중에 추가된 판단이 그 대상의 상태가 된다. 판단은 closure, 완결성, 미해석 항목을 바꾸지 않으며 해석 옆에 검토자의 견해를 기록한다.

## 3. 쟁점과 검토 상태

endpoint의 쟁점은 그 endpoint의 closure 사유와 맞닿은 미해석 항목에서 나온다. 대상 매핑은 다음과 같다.

- `unresolved-issue`: 미해석 항목(`issue`) 대상
- edge 사유(`access-unknown`, `edge-missing`과 나머지 edge 코드): edge 대상
- `unexplained-leaf`, `depth-limit`: 노드 대상
- `evaluation-cycle`: 순환의 첫 노드 대상

한 edge에 사유가 둘 붙어도 쟁점은 하나로 묶는다.

각 쟁점의 상태는 대상 유형과 식별자가 정확히 일치하는 마지막 판단의 값이며, 판단이 없으면 미판단이다.

endpoint의 검토 상태는 네 가지다.

- 쟁점 없음: 쟁점이 없다.
- 미판단 쟁점 있음: 미판단 쟁점이 하나라도 남아 있다.
- 보류·근거 대기: 보류, 근거 필요, 수정 필요인 쟁점이 하나라도 있다.
- 판단 완료: 모든 쟁점이 확인, 의도된 예외, 다른 항목 참조 가운데 하나다.

## 4. 검토 보고 모델

`report`는 읽기 전용이다. 보고 모델에 담는 내용은 다음과 같다.

- snapshot, bundle, profile pin과 sidecar revision, coverage
- 요약: 검토 상태별 endpoint 수, 미해석 항목 수와 미판단 수, 판단 수
- 최종 tag 전체와 평가된 모든 endpoint(closure 완결성과 사유, 쟁점 목록, 현재 평가의 축별 상태 포함)
- 모든 미해석 항목(상태와 영향을 받는 endpoint 목록 포함)
- 체인 순서대로 정렬된 전체 판단 이력

무결성이 깨진 이력에서는 보고를 만들지 않는다. 검토 이력이 손상된 세트는 409 `sidecar.review-damaged`로 거부한다.

화면의 보고 뷰는 이 모델을 그대로 보여 준다.

## 5. 검증

- oracle 대조: 별도의 AI 검토자가 구현을 읽지 않고 규칙, 사례, closure 규칙과 기존 closure oracle, editor 계약, fixture 문서만 보고 `oracle.json`(9개 사례, 40개 응답)을 작성했다. 시험 도구는 서버 시계를 고정하고 판단 digest를 체인 위치로 치환해 비교한다.
- 첫 비교 결과: 9개 사례 가운데 2개만 일치했다. 나머지 7개는 한 곳에서 달랐다. 구현이 이미 `unresolved-issue` 사유가 있는 쟁점에 규칙에 어긋나는 `unresolved` 코드를 덧붙이고 있었다. 구현을 고쳤고 oracle은 바꾸지 않았다. 이 경과는 `fixtures/solution-intake/review-1/ORACLE-NOTES.md`에 기록했다.
- 추가 시험: 보고 호출 뒤에도 sidecar 파일 바이트가 바뀌지 않는지, 시계가 흐른 뒤 재시도해도 첫 응답을 돌려주는지, 조립된 판단이 통째로 보낸 판단과 똑같이 저장되는지 확인했다.
- 결함 주입: 결함 17건을 넣었다. 첫 실행에서는 15건을 잡았고, 사례만으로 닿지 않는 2건(유형을 빼고 식별자만으로 판단을 맞추는 결함, 가장 이른 평가를 현재 평가로 보여 주는 결함)을 놓쳤다. 모델 시험 2건을 덧붙여 17건 모두 잡아냈다.
- fixture 미포함 사례: closure 사유가 아니면서 endpoint에 맞닿은 미해석 항목(현재 모든 fixture에서는 맞닿은 미해석 항목이 closure 사유이기도 하다).
- 로컬 서버 브라우저 점검: 폼에서 `u.k-alias`에 보류 판단을 남기자 쟁점 목록이 갱신됐고 보고 뷰에 집계와 이력이 표시됐다. 콘솔 오류는 없었다.
- 전체 CI: 58개 모듈, 시험 1556개, 실패 0.

## 6. 남은 것

- 이 모델에서 만드는 반환 문서: 정적 HTML 정의서와 JSON 보고서(B3a), xlsx 비교표(B3b).
- revision 이전(B4a)과 비교 진입점을 넣은 revision 화면(B4b).
