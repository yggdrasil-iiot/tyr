# P4-F B4b: revision 비교 화면과 진입점

- 날짜: 2026-12-18
- 규칙과 사례: `fixtures/solution-intake/revision-screen-1/RULES.md`
- 구현: `backend/interpretation_sidecar.py`, `frontend/interpretations.js`
- 시험: `scripts/test_p4f_revision_screen1.py`, `scripts/revision-screen/accept.py`
- 앞 단계: [B4a revision 이관](P4-F-B4A-TRANSFERS.md)

## 1. 범위

B 단계 PR 여덟 개 가운데 마지막이다. B4a 이관 API 위에 비교 진입점 두 개와 revision 비교 화면을 올리고, 격리 네트워크에서 B 단계 수용 시험을 돌린 뒤 계획 항목을 점검한다.

## 2. 진입점

자료 준비 화면(해석 자료 탐색)은 이제 진입점 네 개로 열린다. **기존 설정에서 정의서 만들기**(가져오기 양식), **두 자료 대조**, **이전 설정과 비교**, **이어하기**(저장된 자료 목록)다.

**두 자료 대조**에서 저장된 자료 두 개를 고르면 `/api/interpretations-explore` 응답을 받아 양쪽 최종 태그를 나란히 보여 준다. 각 태그에는 node id, native id, closure 완전성, 미해석 쟁점가 나온다. 화면은 두 자료를 자동으로 묶거나 합치지 않으며, 이 사실을 화면에 밝힌다. 두 자료가 같은 뜻이라고 본 검토자는 어느 한쪽 자료에 `refers-elsewhere` 판단으로 남긴다. sidecar에는 editor 2.7.0 생성 계약이 없으므로 SI02의 생성 계약 비교는 여기서 쓰지 않는다.

## 3. revision 비교

읽기 전용 `PUT /api/interpretations-revision`을 추가했다. 요청 본문은 정확히 `{fromDigest, toDigest}`만 받는다. 이 API는 sidecar를 읽기 전용으로 열며 revision을 바꾸지 않는다. 거부 순서는 다음과 같다.

1. sidecar가 준비되지 않았으면 409 `sidecar.<state>`
2. 요청 키가 틀리거나 값이 문자열이 아니거나 같은 digest를 두 번 넣었으면 422 `sidecar.request`
3. 알 수 없는 snapshot이면 422 `sidecar.set-unknown`
4. 자료 문서가 손상됐으면 409 `sidecar.set-damaged`

응답에는 이전 자료에만 있는 node key(namespace와 native id) 목록과 이후 자료에만 있는 node key 목록이 담기며, 각 key마다 그 key가 붙은 node 목록을 함께 돌려준다. 양쪽에 모두 있는 key는 어느 목록에도 넣지 않는다. 두 자료 사이에 저장된 이관이 있으면 함께 반환하고, `blocked` 필드로 지금 이관을 요청할 수 있는지 알린다. 지금 요청할 수 있으면 `null`, 막혀 있으면 첫 번째 사유(손상된 검토 record는 `sidecar.set-damaged`, 이미 이관이 있으면 `sidecar.transfer-exists`, 대상 자료에 이미 검토가 있으면 `sidecar.transfer-target-reviewed`)를 돌려준다.

화면은 두 key 목록을 보여 준다. 막힌 사유가 없으면 이관 요청 양식이 열린다. 양식은 이후 자료가 같은 현장을 잇는다는 검토자 진술(검토자, 사유, 근거 참조), rename(이전 자료에만 있는 key에서 이후 자료에만 있는 key로의 연결과 사유), 폐기(이전 자료에만 있는 key와 사유)를 받아 B4a 이관 요청을 보낸다. rename은 검토자가 직접 선언했을 때만 반영하며, 화면은 후보 가운데 임의로 고르지 않는다.

이관을 마친 뒤나 이미 저장된 이관이 있으면 화면에 무결성, 이어받은 판단, 모든 verdict와 그 사유, 재검토 목록이 나온다. 재검토 항목을 누르면 이후 자료에서 대상이 있는 곳으로 열리며(node 대상이면 그 node 자체를 연다), `orphaned` 항목은 대상이 없다고 알린다.

## 4. 검증

- oracle: 별도의 AI 검토자가 구현을 읽지 않고 이 단계 규칙, B4a와 SI11 규칙·oracle, sidecar·탐색 규칙, fixture 문서만 보고 `oracle.json`(사례 5건, 응답 33건)을 작성했다. 첫 대조에서 5건 중 4건이 일치했다. 나머지 1건은 harness가 저장된 판단을 변조해 검토 record만 손상된 사례다. 규칙상 응답은 200과 `blocked: "sidecar.set-damaged"`인데, 검토자는 409로 적으면서 규칙이 모호했던 지점으로 짚어 두었다. 탐색 규칙도 손상된 검토 record를 같은 방식으로 다룬다. 기대 응답을 바로잡고 사유를 `fixtures/solution-intake/revision-screen-1/ORACLE-NOTES.md`에 남겼다.
- 추가 시험: 모든 읽기 요청 뒤 sidecar 파일이 바이트 단위로 그대로인지 확인하고, 화면이 새 경로를 호출하며 선언을 `declared-by-reviewer`로 만드는지 검증한다.
- 결함 주입: 결함 16건을 모두 잡았다. 처음 돌렸을 때 놓친 3건(추가 키 허용, namespace를 뺀 키 비교, key별 node 정렬 누락)은 지금 fixture로는 결과가 달라지지 않는 경로라서, 이를 직접 겨냥한 시험 3개를 더해 잡았다.
- 격리 수용 시험: `scripts/revision-screen/run.ps1`은 `--network none`(loopback만 허용)으로 띄운 Docker 컨테이너 안에서 실제 headless Chromium과 함께 `accept.py`를 실행한다. 빈 작업공간에서 계획 B 단계 종료 조건을 순서대로 밟는다. 합성 설정만 단독으로 가져와 최종 태그의 이슈를 보류하고 정의서를 반환한 뒤, 새 서버에서 다시 열어 같은 판단·근거·미해석 항목을 확인한다. 이어 이전 자료에서 판단을 남기고 주소가 바뀐 개정 자료를 가져와 비교·이관하며, 재검토 항목을 열어 이후 자료에 새 판단을 기록하고 검토자 mapping으로만 rename을 이어받은 뒤 두 자료 대조 view를 연다. 작업공간 데이터베이스가 바뀌지 않았는지와 브라우저가 loopback에만 접속했는지도 함께 확인한다.
- 수용 시험 결과: 20개 점검을 모두 통과했다. 기존 A14 이미지(`scripts/a14/Dockerfile`)는 command binding 2.26.0에서 서버가 쓰기 시작한 `cryptography`가 없어 서버를 불러오지 못했다. 그래서 CI와 같은 고정 의존성 `requirements-contracts.txt`만 더한 이미지(`scripts/revision-screen/Dockerfile`, `run.ps1 -Build`)를 만들어 실행했다. 실행 중에는 아무것도 내려받지 않는다. 증거는 `build/revision-screen/<실행 시각>`에 남으며 저장소에 넣지 않는다.
- 전체 CI: `scripts/ci_run.py` 62개 모듈, 시험 1581개, 실패 0. `check-ascii-names.sh`, `validate_contracts.py` 통과.

## 5. 계획 항목 점검

- MVP-PLAN `"설정 단독/두 자료 대조/개정 비교 진입점 ..."` (완료 표시): 세 진입점은 이번 PR에서, native 계층·closure·원본 위치 표시는 B2a에서, 영향받는 endpoint와 보류·근거 필요 판단이 붙은 미해석 항목은 B2b에서 마련했다. 남은 제약은 두 자료 대조 view가 자동으로 아무것도 묶지 않으며, 두 자료가 같은 뜻인지 가르는 일은 검토자 판단으로 남는다는 점이다.
- MVP-PLAN `"새 snapshot/profile/참조/정책 변경에 대한 판단 유지·재검토·명시적 rename 대응 ..."` (완료 표시): B4a가 이관을 저장하고 SI11 규칙대로 판단 유지와 재검토를 처리하며, 이번 PR이 화면에 명시적 rename 입력을 더했다. SI12(변조 문서 거부)와 SI14(sidecar 없음, 구 스키마, 재열기, CAS)는 B1 시험으로, SI13(단일 모델에서 화면·시트·JSON 보고서 생성)은 B3로, SI17의 격리 네트워크 정상 읽기는 이번 수용 시험으로 확인했다. 남은 제약으로 SI16의 런타임 확인과 서명 승인 부분은 D 단계 범위이고, SI17의 공격 파일 검증은 Mimir 쪽 시험 대상이다.
- MVP-PLAN `"원본 해석→의미 계약→생성 계약의 근거/판정·고정 버전을 ... 별도 조회한다"` (미완료 유지): sidecar에는 snapshot, 판단, 평가, 이관만 들어 있고 의미 계약과 생성 계약은 없다. 두 계약은 C 단계 변환 계획과 함께 들어온다.

## 6. 남은 것

- 작은 D0 수정(근거 읽기가 해시가 틀린 행을 알리지 않고 버리는 문제)을 먼저 처리하고 C·D 단계로 넘어간다.
- B 단계 밖에서 담당자 판단이 남은 사안은 snapshot 계약에서 비밀 값을 표시하는 방식, Mimir stable id 힌트, Bifrost가 이관을 반영하는 방식이다.
