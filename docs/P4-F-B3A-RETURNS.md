# P4-F B3a: JSON 보고서와 정적 HTML 정의서

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/returns-1/RULES.md`
- 구현: `backend/interpretation_returns.py`, `frontend/interpretations.js`
- 시험: `scripts/test_p4f_returns1.py`
- 앞 단계: [B2b 검토 보고 모델](P4-F-B2B-REVIEW.md)

## 1. 범위

- B 단계 PR 8개 중 다섯 번째다. B2b의 단일 검토 보고 모델에서 만드는 첫 두 반환 파일을 추가한다. 기계가 읽는 JSON 보고서와 정적 HTML "설정 기반 데이터 정의서"다. xlsx 비교 시트는 B3b에서 뒤따르며, 반환 문서 계획 항목은 B3b 이후에 완료 표시한다.
- 새 API는 `PUT /api/interpretations-return`이며 `snapshotDigest`와 `format`(`json` 또는 `html`)을 받는다. 읽기 전용이다. 응답은 파일 이름, 미디어 타입, 파일 바이트의 SHA-256, 본문 텍스트를 담는다. 화면의 보고서 보기에는 두 파일의 내려받기 버튼을 추가한다.

## 2. JSON 보고서

- 종류는 `tyr-interpretation-return`, 형식 버전은 `1.0.0`이다. 보고 모델과 함께 각 endpoint의 closure 노드(claim과 원본 locator 포함) 및 edge를 탐색이 보여주는 그대로 담는다. 각 미해석 항목에도 locator를 함께 넣는다.
- 키를 정렬하고 공백 한 칸으로 들여쓴다. 같은 상태에서는 언제나 같은 바이트가 나온다.
- 정해진 필드만 복사하므로 payload, namespace, native path, 저장 바이트는 포함하지 않는다. claim 값은 snapshot에 적힌 그대로 반환한다. snapshot 계약에서 비밀 값을 어떻게 표시할지는 아직 담당자가 정할 몫으로 남아 있으며(B1a 문서), 이 형식에는 별도의 비밀 값 처리를 넣지 않는다.

## 3. HTML 정의서

- 외부 자원과 스크립트 없이 인라인 스타일 하나만 넣은 단일 HTML 페이지다. 모델에서 나온 텍스트는 모두 이스케이프한다.
- 이 문서가 Bifrost 승인이 아닌 검토 기록이며, 결정되지 않은 쟁점과 미해석 항목은 확정 값이 아니라는 문구를 넣는다.
- 같은 상태에서 만든 JSON 보고서의 SHA-256을 함께 적어, 읽는 사람이 두 파일이 같은 상태에서 나왔는지 확인할 수 있게 한다.
- 표는 열 개이며, 각 행에 endpoint와 원래 항목으로 이어지는 ID를 함께 싣는다.
  - 고정 정보(pin)
  - 요약
  - 최종 tag와 평가된 endpoint
  - 각 최종 tag가 만들어지는 과정(closure 노드와 원본 locator)
  - claim
  - 입력과 참조
  - 쟁점
  - 미해석 항목
  - 축별 평가 판정
  - 판단 이력

## 4. 검증

- 별도의 AI 검토자가 구현을 읽지 않고 규칙, 사례, 기존 검토·탐색·closure 규칙과 oracle, editor 계약, fixture 문서만 보고 `oracle.json`(사례 3건, 응답 7건; JSON 전체와 HTML 표의 모든 셀)을 작성했다. 사례에는 `<`, `&`, `"`가 들어간 검토자 텍스트가 포함된다.
- 첫 비교에서는 3건 중 2건이 일치했다. 나머지 1건에서는 이 사례가 보내는 문구 대신 B2b 사례의 비슷한 판단 사유가 oracle에 들어가 있었다. oracle 두 곳을 이 사례의 문구로 바로잡았고, 다른 차이는 없어 구현은 고치지 않았다. 이 내용은 `fixtures/solution-intake/returns-1/ORACLE-NOTES.md`에 기록했다.
- 추가 시험에서는 응답의 SHA-256이 실제 바이트와 일치하는지, HTML이 같은 상태의 JSON 응답 SHA-256을 담는지, JSON이 키 정렬과 공백 한 칸 들여쓰기를 지키는지 확인했다. HTML이 doctype으로 시작하고 스크립트·`src`·외부 링크가 없으며 스타일이 최대 하나뿐이고 검토자 텍스트를 이스케이프하는지도 확인했다.
- 결함 주입 시험에서는 13건의 결함을 모두 잡아냈다. 추가로 계획했던 결함 1건(정렬되지 않은 locator 키)은 fixture 안의 모든 locator 키가 이미 정렬된 상태라 관측할 수 없어 제외했다.
- fixture가 다루지 못한 경우는 locator가 있는 미해석 항목과 반환 파일 안의 `evaluation-cycle` 쟁점이다.
- 로컬 서버에서 브라우저로 확인했을 때 HTML 내려받기 버튼을 눌러 `interpretation-<digest>-r2.html` 파일을 받았고, 콘솔 오류는 없었다.
- 전체 CI: 59개 모듈, 시험 1561개, 실패 0.

## 5. 남은 것

- 같은 모델에서 만드는 xlsx 비교 시트(B3b)를 추가한 뒤 반환 문서 계획 항목을 완료 표시한다.
- revision 이관(B4a)과 revision 화면(B4b)을 이어서 작업한다.
