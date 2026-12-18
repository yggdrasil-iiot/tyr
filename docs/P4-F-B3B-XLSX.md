# P4-F B3b: xlsx 대조표

- 날짜: 2026-12-18
- 규칙: `fixtures/solution-intake/returns-2/RULES.md`
- 구현: `backend/interpretation_returns.py`, `frontend/interpretations.js`
- 시험: `scripts/test_p4f_returns2.py`
- 앞 단계: [B3a JSON 보고서와 정적 HTML 정의서](P4-F-B3A-RETURNS.md)

## 1. 범위

- B 단계 8개 PR 중 여섯 번째다. `PUT /api/interpretations-return` endpoint에 `"format": "xlsx"` 형식을 추가해 세 번째 반환 파일인 xlsx 대조표를 내보낸다. HTML 정의서와 같은 검토 보고서 모델의 같은 생성 결과를 workbook 형태로 배치했다. 이 PR로 반환 문서 계획 항목을 완료 표시한다.
- 바이너리 파일이므로 응답은 `content` 대신 `contentBase64`에 base64 문자열을 담고, `sha256`에는 파일 바이트의 SHA-256 값을 적는다. 화면의 보고서 보기에는 세 번째 내려받기 버튼을 추가했다.

## 2. Workbook

- 첫 번째 sheet는 `info`다. 문서 이름, Bifrost 승인이 아닌 검토 기록이며 미결정 쟁점과 미해석은 확정 값이 아니라는 안내, snapshot ID와 버전, snapshot digest, sidecar revision, 같은 상태 JSON 보고서의 SHA-256을 적는다.
- 그다음 HTML 표마다 같은 순서로 sheet를 하나씩 두고 각 표의 섹션 ID를 sheet 이름으로 쓴다. 1행은 HTML 표 헤더이고, 나머지 행은 표의 각 행을 셀 단위 그대로 같은 문자열로 채운다.
- 숫자를 포함한 모든 셀을 inline string으로 기록한다. 계산이 실행되지 않으며 `=`, `+`, `-`, `@`로 시작하는 문자열도 formula로 읽히지 않는다. formula, shared string 표, 매크로, 외부 링크, 정의된 이름은 넣지 않는다. XML에서 허용하지 않는 문자는 U+FFFD로 치환한다.
- Python 표준 라이브러리(`zipfile`)만 사용해 작성한다. package 안의 파트 순서와 타임스탬프를 고정해 같은 상태에서는 항상 같은 바이트가 나온다.

## 3. 검증

- 새 oracle은 작성하지 않았다. 별도의 AI 검토자가 구현을 읽지 않고 만든 B3a oracle의 HTML 표를 workbook 기대값으로 삼았다. `info` 뒤의 모든 sheet는 짝이 되는 HTML 표와 같아야 하고, 모든 헤더 행은 HTML 헤더와 일치해야 한다.
- 생성한 workbook은 Tyr의 기존 제한형 xlsx reader(`scripts/import_files.py`)로 다시 읽어 확인한다. 이 reader는 안전하지 않은 경로, 외부 관계, 헤더의 formula를 거부한다.
- 그 밖의 시험: 응답의 SHA-256이 실제 바이트와 일치하는지, `info`에 같은 상태 JSON 응답의 SHA-256이 적혔는지, package에 기대한 파트만 들어 있는지, 모든 셀이 formula 없는 inline string인지, 두 번 실행해도 같은 바이트가 나오는지, formula처럼 보이는 문자열이 텍스트로 유지되는지, XML 허용 범위 밖 문자가 치환되는지 확인한다.
- 결함 주입 시험: 12건의 결함을 모두 잡아냈다.
- 로컬 서버 브라우저 확인: xlsx 내려받기 버튼으로 9450바이트 크기의 `interpretation-<digest>-r1.xlsx` 파일을 받았고, 서버 응답과 크기·SHA-256이 일치했다. 콘솔 오류는 없었다.
- 미확인 항목: 스프레드시트 앱에서 파일을 여는 동작은 확인하지 않았다.
- 전체 CI: 60개 모듈, 시험 1570개, 실패 0.

## 4. 계획 항목과 남은 제약

- 이 PR로 반환 문서 계획 항목을 완료 표시한다. 세 파일은 모두 같은 평가 상태에서 생성되며 같은 pin을 적는다.
- 남은 제약: snapshot 계약에서 비밀 값을 표시하는 방식은 여전히 담당자 판단으로 남아 있다. 반환 파일은 지정된 필드만 복사하고 payload나 저장 바이트는 포함하지 않지만, claim 값은 snapshot에 적힌 그대로 반환한다.
- 계획 항목에 적은 B 단계 밖 후속 과제는 xlsx sheet에 적은 의견을 다시 가져오는 기능과 vendor 설정 exporter다.
- 다음 단계는 revision 이관(B4a)과 revision 화면(B4b)이다.
