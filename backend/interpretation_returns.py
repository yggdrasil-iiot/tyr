"""P4-F B3a: returned documents built from the single review report model (fixtures/solution-intake/returns-1/RULES.md).

The JSON report and the static HTML definition document are projections of one model; the HTML names the JSON report's
SHA-256. Read only. Every text from the model is escaped; the HTML has no script and loads nothing.
"""
import hashlib, json
from html import escape
import interpretation_explore as ex
import interpretation_review as rv
import interpretation_sidecar as sc

FORMATS = {"json": "application/json", "html": "text/html; charset=utf-8"}
AXES = ("capture", "structure", "representation", "virtualEquivalence", "meaning", "approval")
SUMMARY = ("endpoints", "noIssues", "open", "held", "settled", "unresolved", "unresolvedOpen", "decisions")


def model(pins, revision, docs, decisions, assessments):
    r = rv.build(pins, revision, docs, decisions, assessments)
    snapshot, profile = docs["snapshot"], docs["profile"]
    items = {u["issueId"]: u for u in snapshot["body"]["unresolved"]}
    endpoints = []
    for e in r["endpoints"]:
        view = ex.endpoint_view(snapshot, profile, e["nodeId"], [], [])
        endpoints.append(dict(e, nodes=view["nodes"], edges=view["edges"]))
    return {"kind": "tyr-interpretation-return", "formatVersion": "1.0.0", "snapshot": r["snapshot"], "bundle": r["bundle"],
            "profile": r["profile"], "sidecarRevision": r["revision"], "coverage": r["coverage"], "summary": r["summary"],
            "endpoints": endpoints, "unresolved": [dict(u, locator=items[u["issueId"]].get("locator")) for u in r["unresolved"]],
            "decisions": r["decisions"]}


def to_json(m): return json.dumps(m, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def _compact(v): return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _locator(l): return "-" if l is None else f'{l["artifactId"]} {_compact(l["at"])}'


def _cell(v):
    if v is None or v == "" or v == []: return "-"
    return str(v)


def _rows(m):
    eps = m["endpoints"]
    yield "pins", "고정 버전", ("역할", "kind", "id", "version", "digest"), \
        [[role, m[role]["kind"], m[role]["id"], m[role]["version"], m[role]["digest"]] for role in ("snapshot", "bundle", "profile")]
    yield "summary", "요약", ("항목", "값"), [[k, m["summary"][k]] for k in SUMMARY]
    yield "endpoints", "최종 tag와 평가된 endpoint", ("endpoint", "원본 ID", "closure", "검토 상태", "쟁점 수", "현재 평가"), \
        [[e["nodeId"], e["nativeId"], e["completeness"], e["reviewState"], len(e["issues"]), e["assessment"]["digest"] if e["assessment"] else None] for e in eps]
    yield "generation", "최종 tag 생성 과정", ("endpoint", "노드", "원본 ID", "종류", "원문 위치"), \
        [[e["nodeId"], n["nodeId"], n["nativeId"], n["kind"], _locator(n["locator"])] for e in eps for n in e["nodes"]]
    yield "claims", "근거 claim", ("endpoint", "노드", "claim", "필드", "값", "근거", "상태", "원문 위치"), \
        [[e["nodeId"], n["nodeId"], c["claimId"], c["field"], _compact(c["value"]), c["evidenceBasis"], c["status"], "; ".join(_locator(l) for l in c["locators"])]
         for e in eps for n in e["nodes"] for c in n["claims"]]
    yield "references", "입력·참조", ("endpoint", "edge", "소유 노드.필드", "관계", "접근", "해결", "참조 원문", "대상"), \
        [[e["nodeId"], x["edgeId"], f'{x["owner"]}.{x["field"]}', x["relation"], x["access"], x["resolution"], x["targetText"], x["targetNodeId"]] for e in eps for x in e["edges"]]
    yield "issues", "쟁점", ("endpoint", "대상 유형", "대상 ID", "코드", "상태"), \
        [[e["nodeId"], i["target"]["type"], i["target"]["id"], ", ".join(i["codes"]), i["status"]] for e in eps for i in e["issues"]]
    yield "unresolved", "미해석 항목", ("issue", "코드", "사유", "상태", "영향 endpoint", "원문 위치"), \
        [[u["issueId"], u["code"], u["reason"], u["status"], ", ".join(u["endpoints"]), _locator(u["locator"])] for u in m["unresolved"]]
    yield "assessments", "평가 판정", ("endpoint", "평가 digest") + AXES, \
        [[e["nodeId"], e["assessment"]["digest"]] + [e["assessment"]["axes"][a] for a in AXES] for e in eps if e["assessment"]]
    yield "decisions", "판단 이력", ("순서", "시각", "검토자", "대상 유형", "대상 ID", "판단", "사유", "수정 제안", "근거"), \
        [[i + 1, d["decidedAt"], d["reviewer"], d["target"]["type"], d["target"]["id"], d["decision"], d["reason"],
          f'{d["proposedCorrection"]["field"]} = {_compact(d["proposedCorrection"]["value"])}' if "proposedCorrection" in d else None,
          "; ".join(d["evidenceRefs"])] for i, d in enumerate(m["decisions"])]


STYLE = "body{font-family:sans-serif;margin:2rem;color:#1d2b24}table{border-collapse:collapse;margin:.5rem 0 1.5rem}" \
        "th,td{border:1px solid #b9c4be;padding:.25rem .5rem;text-align:left;vertical-align:top;font-size:.85rem}" \
        "th{background:#e8eeea}code{font-size:.85rem}"


def to_html(m, json_sha):
    s = m["snapshot"]
    out = ['<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8"><title>설정 기반 데이터 정의서 · ', escape(s["id"]),
           '</title><style>', STYLE, '</style></head><body><h1>설정 기반 데이터 정의서</h1>',
           '<p>이 문서는 Tyr의 검토 기록이며 Bifrost 승인이 아니다. 미판단 쟁점과 미해석 항목은 확정값이 아니다.</p>',
           f'<p>snapshot {escape(s["id"])} @ {escape(s["version"])} · sidecar revision {m["sidecarRevision"]} · coverage {escape(m["coverage"]["capture"])}</p>',
           f'<p>JSON 보고서 sha256 {json_sha}</p>']
    for sid, title, head, rows in _rows(m):
        out.append(f'<section id="{sid}"><h2>{escape(title)}</h2><table><thead><tr>' + "".join(f"<th>{escape(h)}</th>" for h in head)
                   + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{escape(_cell(c))}</td>" for c in r) + "</tr>" for r in rows)
                   + "</tbody></table></section>")
    out.append("</body></html>\n")
    return "".join(out)


def returned(store, value):
    sc._ready(store.path)
    if not isinstance(value, dict) or set(value) != {"snapshotDigest", "format"} or not isinstance(value["snapshotDigest"], str) \
            or value["format"] not in FORMATS:
        raise sc.Refused(422, "sidecar.request", "keys")
    m = model(*rv.load(store, value["snapshotDigest"]))
    text = to_json(m)
    if value["format"] == "html": text = to_html(m, hashlib.sha256(text.encode("utf-8")).hexdigest())
    return {"fileName": f'interpretation-{m["snapshot"]["digest"][:12]}-r{m["sidecarRevision"]}.{value["format"]}',
            "mediaType": FORMATS[value["format"]], "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "content": text}
