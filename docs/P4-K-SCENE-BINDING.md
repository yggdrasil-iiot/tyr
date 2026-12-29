# P4-K 장면 대응표(scene binding)

## 범위

장면 검사기가 유효한 설비 id만 알면 두 프림의 id를 맞바꾼 장면을 알아채지 못한다. 승인된 대응표가 있으면 이 오류가 드러난다.

Tyr는 장면 대응표를 작성·검증하고 파일로 제출한다. 승인은 Bifrost가 맡는다. 장면 파일은 Tyr도 Bifrost도 읽지 않는다. 프림이 장면에 실제로 있는지는 idavoll의 검사기가 확인한다.

## 계약 2.30.0

매핑 계약 2.30.0은 문서 종류 `scene-binding`을 추가한다. USD 장면 하나의 어느 프림이 어느 설비를 가리키는지 기록한 승인 표다. 문서 `id`는 장면 id다.

필드는 `kind`, `schemaVersion`, `id`, `version`, `equipmentRef`(설비 계층의 id와 version), `scopeRoot`(표가 다루는 하위 트리의 루트 설비), `prims`(`primPath`와 `equipmentInstanceId` 행 목록), `evidenceRefs`다. 모두 필수이며 다른 속성은 허용하지 않는다. `primPath`는 변형이나 속성이 없는 절대 ASCII 프림 경로이며 최대 1024자다.

표에는 장면 다이제스트를 두지 않는다. 카메라를 옮겨도 새 승인이 필요 없다. 대상 인스턴스 참조도 두지 않는다. 릴리스가 이미 설비와 정의를 연결하기 때문이다.

2.29.0 이하 제안은 `scene-binding`을 담을 수 없고 스키마 검증에서 실패한다. 2.21.0부터 2.27.0까지의 문서는 2.30.0 제안에 그대로 실린다. 해석 근거 매니페스트는 2.30.0 제안에서 `interpretation.envelope`로 거부한다. 수신 측 검사기가 이를 판정하지 않기 때문이다.

## 작성과 내보내기

작업공간의 선택 섹션 `sceneBindings`에 문서를 담는다. 최대 64개까지 넣는다. 전용 작성 화면은 없고 작업공간 JSON으로 직접 입력한다.

내보낼 때 장면 대응표는 선택한 매핑과 관계없이 항상 함께 나간다. 빼고 내보내면 아무도 결정하지 않았는데 승인이 사라지기 때문이다. 대응표가 하나라도 있으면 제안 버전은 2.30.0이다.

해석 근거를 채택한 작업공간에서 대응표를 함께 내보내면 `scene-binding.interpretation`으로 거부한다.

## 거부 코드

| 코드 | 구분 | 조건 |
| --- | --- | --- |
| `scene-binding.duplicate-scene` | 공통 | 같은 장면 id의 표가 둘 이상이다. |
| `scene-binding.unresolved` | 공통 | 설비 계층, `scopeRoot`, 또는 설비가 해석되지 않는다. |
| `scene-binding.duplicate-prim` | 공통 | 같은 `primPath`가 중복된다. |
| `scene-binding.duplicate-equipment` | 공통 | 같은 `equipmentInstanceId`가 중복된다. |
| `scene-binding.outside-scope` | 공통 | 행의 설비가 `scopeRoot` 이하에 없다. |
| `scene-binding.incomplete` | 공통 | `scopeRoot` 이하에서 대상 인스턴스가 있는 설비의 행이 빠졌다. |
| `scene-binding.evidence-scope` | 공통 | 인용한 근거가 행을 덮지 않는다. |
| `scene-binding.envelope` | 공통 | 2.30.0 문서를 다른 제안 버전에 넣었다. 스키마 검증이 먼저 거부하므로 이중 확인이다. |
| `interpretation.envelope` | 공통 | 2.30.0 제안에 해석 근거 매니페스트를 넣었다. |
| `scene-binding.prim-path` | Tyr 전용 | `primPath` 형식 규칙을 위반했다. |
| `scene-binding.limit` | Tyr 전용 | `sceneBindings` 문서가 64개를 넘었다. |
| `scene-binding.interpretation` | Tyr 전용 | 해석 근거를 채택한 작업공간에서 대응표를 함께 내보낸다. |

## 시험

검증 코드는 `scripts/scene_binding.py`, 시험은 `scripts/test_scene_binding.py`, 픽스처는 `fixtures/scene-binding/bundle`에 둔다.

시험은 같은 번들을 Bifrost에 넣어 두 쪽의 거부 코드가 같은지 확인한다. Bifrost와 코드를 공유하지 않고 스키마만 바이트 사본으로 둔다.

## 도장 차체 버퍼(PBS) 예제

`fixtures/scene-binding/pbs-bundle`은 조립 라인 `line2-cell`과 도장 차체 버퍼의 출구 `pbs-exit`, 두 장면을 한 제안에 담은 예제다. 설비 계층 `line2-plant` 1.1.0은 기존 라인 옆에 저장 구역 `pbs`를 두고 그 아래에 레인 4개와 리프트 1대를 둔다. 단계는 OPC 10030의 `STORAGEZONE_8`, `STORAGEUNIT_9`, `WORKUNIT_11`이다.

계층의 버전이 바뀌면 그 계층을 가리키는 문서도 새 버전이 된다. 이 예제에서는 귀속 규칙, 그 규칙을 가리키는 영향 규칙, 장면 대응표가 새 버전이 된다. 라인의 의미 정의·대상·소스·매핑은 바이트까지 같다.

버퍼 설비에는 대상 인스턴스가 없다. 대응표는 대상 인스턴스가 없는 설비도 담을 수 있으므로 여섯 설비를 모두 적는다. 시험은 `scripts/test_pbs_equipment.py`에 있다.

## 프레스·차체·도장 예제

`fixtures/scene-binding/shops-bundle`은 조립 전 공정의 설비를 추가한 제안이다. 설비 계층 `line2-plant` 1.2.0에 설비 12개를 더한다. `press-line` 아래 `press-cell`과 `press1`, `body-line` 아래 `weld-cell`과 `weld-robot1~4`, `paint-line` 아래 `paint-booth`와 `paint-oven`을 둔다. 각 단계는 OPC 10030의 `PRODUCTIONLINE_5`, `WORKCELL_6`, `WORKUNIT_11`을 따른다.

용접 셀과 로봇 4대에는 `Running` 신호가 있다. 귀속 규칙 `weld-attribution` 1.0.0은 용접 셀 한 곳을, 영향 규칙 `weld-impact` 1.0.0은 로봇 4대를 다룬다. Forseti는 이 규칙으로 어느 로봇이 어느 차체를 작업했는지 판정한다.

장면 대응표는 라인마다 하나씩 `press-shop`, `body-shop`, `paint-shop` 세 장이다. `scopeRoot`는 각각 `press-line`, `body-line`, `paint-line`이다. 세 장에 구역과 설비 9개를 담고, 라인은 `line2`처럼 프림을 두지 않는다. 프레스와 도장 설비에는 대상 인스턴스가 없지만 대응표에는 적는다.

프레스와 도장 설비에는 신호가 없다. 이 구역의 사건은 제조 실행 시스템의 계보로 답한다.

시험은 `scripts/test_shop_equipment.py`에 있다. Tyr와 Bifrost가 묶음을 모두 받아들이고, 바꾼 묶음 다섯 개를 같은 코드로 거부하는지 확인한다.

## 조립 라인 전체 예제

`fixtures/scene-binding/assembly-bundle`은 `shops-bundle`에 조립 스테이션을 더한 제안이다. 설비 계층 `line2-plant` 1.3.0은 `line2` 아래에 `trim-doors-off`, `glass-cell`, `marriage`, `wheel-station`, `fluid-fill`, `doors-on`을 둔다. 새 라인 `door-line` 아래에는 `door-station1`을 둔다.

새 스테이션에는 신호와 대상 인스턴스가 없다. 그곳에서 한 작업은 제조 실행 시스템이 기록한다. 대상 인스턴스가 없어도 대응표에는 적는다. 대응표 `line2-cell`은 기존 다섯 행 뒤에 `line2` 아래 스테이션 여섯 곳을 더한다. `door-station1`은 `scopeRoot`가 `door-line`인 새 대응표 `door-line`에 담는다.

계층을 가리키는 귀속 규칙, 영향 규칙, 장면 대응표는 새 버전이 된다. 두 규칙과 나머지 대응표는 버전만 바뀐다. 시험은 `scripts/test_assembly_equipment.py`에 있다.

## 검사 라인과 스테이션 용도 예제

`fixtures/scene-binding/eol-bundle`은 `assembly-bundle`에 완성차 검사 라인을 더한 제안이다. 설비 계층 `line2-plant` 1.4.0에 새 라인 `eol-line`을 두고 그 아래에 `eol-align`, `eol-roll`, `eol-final`, `eol-rework`를 배치한다. 새 스테이션에는 신호와 대상 인스턴스가 없다. 네 곳의 프림은 `scopeRoot`가 `eol-line`인 새 대응표 `eol-line`에 담는다.

이 묶음에는 스테이션 용도 파일 `data/station-use-0.json`이 들어 있으며, 제조 실행 시스템 Sindri가 승인된 릴리스에서 이 파일을 읽는다. `scannedStations`는 차의 도착과 출발을 기록하는 곳이고, `toolStations`는 작업지시로 공구를 지정할 수 있는 곳이며, `capacities`는 여러 대가 머무는 곳의 대수다.

스테이션 용도 파일은 작업공간의 `stationUses`에 한 건만 둘 수 있다. 다른 문서가 인용하지 않으므로 제출할 때 항상 묶음에 넣는다. 내용 검사는 `scripts/station_use.py`가 맡고, Bifrost는 파일의 해시와 서명을 맡는다. 매핑 계약은 바뀌지 않는다.

계층에 없는 스테이션은 `station-use.station`으로, 형식이 틀린 파일은 `station-use.profile`로 거부한다. 시험은 `scripts/test_eol_equipment.py`에 있다.

## 도장 라인 예제

`fixtures/scene-binding/paint-bundle`은 `eol-bundle`에 도장 라인의 나머지 스테이션을 더한 제안이다. 설비 계층 `line2-plant` 1.5.0의 `paint-line` 아래에 `pt-ed-cell`(전처리·전착), `ed-oven`(전착 건조로), `sealer-cell`(실러), `primer-booth`(중도), `clear-booth`(클리어), `paint-inspect`(도장 검사)를 더한다. 이미 있던 `paint-booth`와 `paint-oven`을 합쳐 여덟 곳이다.

스테이션 용도는 1.1.0으로 올린다. `pt-ed-cell`, `ed-oven`, `paint-oven`, `paint-inspect`에서도 차를 스캔한다. 한 번에 `pt-ed-cell`에는 두 대, 건조로 둘에는 세 대씩 들어간다. 도료를 뿌리는 부스는 스캔하지 않고 스키드의 도장 기록으로 차를 찾는다.

새 대응표 `paint-line`은 여덟 스테이션의 프림을 하나씩 적고, 예전 장면의 대응표 `paint-shop`은 그대로 둔다. 시험은 `scripts/test_paint_equipment.py`에 있다.

## 프레스·차체 라인 예제

`fixtures/scene-binding/body-bundle`은 `paint-bundle`에 프레스와 차체 라인의 나머지 스테이션을 더한 제안이다. 설비 계층 `line2-plant` 1.6.0에서는 `press-line` 아래에 `blanking-cell`(블랭킹)을 더한다. `body-line` 아래에는 `underbody-cell`(언더바디), `side-lh-cell`(왼쪽 사이드), `side-rh-cell`(오른쪽 사이드), `closure-cell`(문·후드), `body-inspect`(차체 검사)를 더한다.

스테이션 용도는 1.2.0으로 올린다. `weld-cell`, `closure-cell`, `body-inspect`에서도 차를 스캔하며, `weld-cell`의 로봇은 작업지시의 공구가 될 수 있다. 차는 `underbody-cell`에서 만들어지므로 그 앞 스테이션은 스캔하지 않는다.

새 대응표 `press-line`과 `body-line`에는 스테이션, 프레스, 로봇의 프림을 하나씩 적는다. 예전 장면의 대응표 `press-shop`과 `body-shop`은 그대로 둔다. 시험은 `scripts/test_body_equipment.py`에 있다.
