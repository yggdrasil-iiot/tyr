"""P4-F C5a: the interpretation chain report (fixtures/solution-intake/chain-1/RULES.md).

Read only. For one stored snapshot set: each generation contract about it, the semantic context it names (only what
the context records as confirmed, unknown or disputed; nothing is inferred from names, types, units or virtual values),
its virtual runs and the conversion plans about it, with integrity and check as on a status read. One model, three
files: JSON, a static HTML page and an xlsx workbook with the HTML tables.
"""
import base64, hashlib, json
from contextlib import closing
from html import escape
import interpretation_conversion_plans_216 as cp
import interpretation_returns as rt
import interpretation_sidecar as sc
import interpretation_virtual_runs_210 as v210

PIN5 = ("kind", "contractVersion", "id", "version", "digest")
FIELDS = (("businessDefinition", ("businessDefinition",), "text"), ("identityBasis", ("identityBasis",), "text"),
          ("workScope", ("workScope",), "value"), ("observation", ("observation",), "value"), ("period", ("period",), "value"),
          ("quantityCategory", ("quantityCategory",), "value"), ("validity.absent", ("validity", "absent"), "value"),
          ("validity.undefinedCode", ("validity", "undefinedCode"), "value"), ("codeDictionary", ("codeDictionary",), "entries"))
STATEMENT = ("이 문서는 Tyr의 검토 기록이며 Bifrost 승인이 아니다. 가상 실행 통과는 사례 범위의 가상 시험이며 제품 동등성이 아니다. "
             "의미 적합성은 의미 문맥의 확인 기록으로만 판단하고 이름·타입·단위·가상 수치의 일치로 정하지 않는다. "
             "새 경로의 채택은 저장된 후보를 요청당 하나씩 명시해야 가능하며 제출은 채택 한 건의 문서를 2.29.0 제안으로 전달하고 Bifrost가 자체 코드로 검사한다.")
SCOPE = {"approval": "not-requested", "adoption": "explicit-one-candidate", "submission": "one-adoption-2.29.0", "virtualRuns": "in-scope-cases-only"}


def _pin5(row): return dict(zip(PIN5, row[1:6]))


def _fields(context):
    out = []
    for name, path, take in FIELDS:
        fact = context["body"]
        for k in path: fact = fact[k]
        value = len(fact["entries"]) if take == "entries" else fact.get(take)
        conf = fact["confirmation"]
        out.append({"field": name, "value": value, "status": conf.get("status"), "evidenceBasis": conf.get("evidenceBasis"), "reviewer": conf.get("reviewer")})
    return out


def model(c, digest):
    row = c.execute(f"SELECT {sc.SET_COLUMNS} FROM sets WHERE snapshot_digest=? ORDER BY seq LIMIT 1", (digest,)).fetchone()
    if row is None: raise sc.Refused(422, "sidecar.set-unknown")
    view = sc._set_view(c, row)
    stored = []
    for r, v in zip(c.execute(f"SELECT {sc.EDITOR_COLUMNS} FROM editor_documents ORDER BY seq").fetchall(), sc._editor_views(c)):
        try: d = sc._editor_doc(c, r)
        except sc.BAD: d = None
        stored.append((r, v, d))
    contracts = []
    for r, v, d in stored:
        if r[1] != "generation-contract" or r[6] != digest: continue
        pin = _pin5(r); ctx = None
        if d is not None:
            ref = d["body"]["semanticContextRef"]
            hit = next(((cr, cv, cd) for cr, cv, cd in stored if cr[1] == "semantic-context" and [cr[3], cr[4], cr[5]] == [ref["id"], ref["version"], ref["digest"]]), None)
            if hit is not None:
                cr, cv, cd = hit; chain = []
                if cd is not None:
                    try: chain = [sc._editor_pin(x) for x in sc._context_chain(c, cd)]
                    except sc.Refused: chain = []
                ctx = {"document": _pin5(cr), "integrity": cv["integrity"], "check": cv["check"], "chain": chain, "fields": _fields(cd) if cd is not None else []}
        b = d["body"] if d is not None else None
        contracts.append({
            "contract": pin, "integrity": v["integrity"], "check": v["check"],
            "endpoint": b["endpoint"]["nativeNodeId"] if b else None, "captureScope": b["captureScope"] if b else None,
            "closureNodes": b["closure"]["nodeIds"] if b else None, "businessFit": b["businessFit"]["status"] if b else None, "context": ctx,
            "runs": [{"run": _pin5(rr), "integrity": rv["integrity"], "check": rv["check"], "status": rd["body"]["status"],
                      "cases": rd["body"]["summary"]["cases"], "matched": rd["body"]["summary"]["matched"], "mismatched": rd["body"]["summary"]["mismatched"]}
                     for rr, rv, rd in stored if rr[1] == v210.KIND and rd is not None and rd["body"]["contract"] == pin],
            "plans": [{"plan": _pin5(pr), "integrity": pv["integrity"], "check": pv["check"], "status": pd["body"]["status"], "blockers": pd["body"]["blockers"],
                       "axes": {a: pd["body"]["axes"][a]["status"] for a in cp.AXES}, "run": pd["body"]["run"]}
                      for pr, pv, pd in stored if pr[1] == cp.KIND and pd is not None and pd["body"]["subject"] == pin]})
    damaged = [{"kind": r[1], "id": r[3], "version": r[4], "digest": r[5]} for r, v, d in stored
               if r[1] in (v210.KIND, cp.KIND) and d is None and r[6] == digest]
    pins = json.loads(row[5])
    return {"kind": "tyr-interpretation-chain", "formatVersion": "1.2.0", "snapshot": pins["snapshot"], "bundle": pins["bundle"], "profile": pins["profile"],
            "set": {"integrity": view["integrity"], "review": view["review"]}, "sidecarRevision": sc._meta(c)["revision"], "scope": SCOPE,
            "contracts": contracts, "damaged": damaged}


def to_json(m): return json.dumps(m, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def _join(xs): return ", ".join(xs) if xs else None


def _rows(m):
    cs = m["contracts"]
    yield "pins", "고정 버전", ("역할", "kind", "id", "version", "digest"), \
        [[role, m[role]["kind"], m[role]["id"], m[role]["version"], m[role]["digest"]] for role in ("snapshot", "bundle", "profile")]
    yield "contracts", "생성 계약", ("계약", "버전", "무결성", "검사", "endpoint", "capture", "closure 노드", "업무 적합성", "의미 문맥", "의미 문맥 검사"), \
        [[x["contract"]["id"], x["contract"]["contractVersion"], x["integrity"], x["check"], x["endpoint"], x["captureScope"], _join(x["closureNodes"]),
          x["businessFit"], x["context"]["document"]["id"] if x["context"] else None, x["context"]["check"] if x["context"] else None] for x in cs]
    yield "meaning", "의미 문맥 확인 기록", ("계약", "의미 문맥", "항목", "값", "확인 상태", "근거", "검토자"), \
        [[x["contract"]["id"], x["context"]["document"]["id"], f["field"], f["value"], f["status"], f["evidenceBasis"], f["reviewer"]]
         for x in cs if x["context"] for f in x["context"]["fields"]]
    yield "runs", "가상 실행", ("계약", "실행", "버전", "무결성", "검사", "상태", "사례", "일치", "불일치"), \
        [[x["contract"]["id"], r["run"]["id"], r["run"]["contractVersion"], r["integrity"], r["check"], r["status"], r["cases"], r["matched"], r["mismatched"]]
         for x in cs for r in x["runs"]]
    yield "plans", "전환 계획", ("계약", "계획", "무결성", "검사", "상태", "실행", "차단 사유") + cp.AXES, \
        [[x["contract"]["id"], p["plan"]["id"], p["integrity"], p["check"], p["status"], p["run"]["id"] if p["run"] else None, _join(p["blockers"])]
         + [p["axes"][a] for a in cp.AXES] for x in cs for p in x["plans"]]
    yield "damaged", "손상된 문서", ("kind", "id", "version", "digest"), [[d["kind"], d["id"], d["version"], d["digest"]] for d in m["damaged"]]


def to_html(m, json_sha):
    s = m["snapshot"]
    out = ['<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8"><title>해석 사슬 대조표 · ', escape(s["id"]),
           '</title><style>', rt.STYLE, '</style></head><body><h1>해석 사슬 대조표</h1>', f'<p>{escape(STATEMENT)}</p>',
           f'<p>snapshot {escape(s["id"])} @ {escape(s["version"])} · set 무결성 {escape(m["set"]["integrity"])} · 검토 {escape(m["set"]["review"])} · sidecar revision {m["sidecarRevision"]}</p>',
           f'<p>JSON 보고서 sha256 {json_sha}</p>']
    for sid, title, head, rows in _rows(m):
        out.append(f'<section id="{sid}"><h2>{escape(title)}</h2><table><thead><tr>' + "".join(f"<th>{escape(h)}</th>" for h in head)
                   + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{escape(rt._cell(v))}</td>" for v in r) + "</tr>" for r in rows)
                   + "</tbody></table></section>")
    out.append("</body></html>\n")
    return "".join(out)


def to_xlsx(m, json_sha):
    s = m["snapshot"]
    sheets = [("info", [["항목", "값"], ["문서", "해석 사슬 대조표"], ["상태", STATEMENT], ["snapshot", f'{s["id"]} @ {s["version"]}'],
                        ["snapshot digest", s["digest"]], ["sidecar revision", m["sidecarRevision"]], ["JSON 보고서 sha256", json_sha]])]
    return rt.workbook(sheets + [(sid, [list(head)] + rows) for sid, _, head, rows in _rows(m)])


def report(store, value):
    sc._ready(store.path)
    if not isinstance(value, dict) or set(value) != {"snapshotDigest", "format"} or not isinstance(value["snapshotDigest"], str) \
            or value["format"] not in rt.FORMATS:
        raise sc.Refused(422, "sidecar.request", "keys")
    with closing(sc._open(sc.path(store.path), "ro")) as c: m = model(c, value["snapshotDigest"])
    text = to_json(m); json_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    name = f'interpretation-chain-{value["snapshotDigest"][:12]}-r{m["sidecarRevision"]}.{value["format"]}'
    if value["format"] == "xlsx":
        raw = to_xlsx(m, json_sha)
        return {"fileName": name, "mediaType": rt.FORMATS["xlsx"], "sha256": hashlib.sha256(raw).hexdigest(), "contentBase64": base64.b64encode(raw).decode("ascii")}
    if value["format"] == "html": text = to_html(m, json_sha)
    return {"fileName": name, "mediaType": rt.FORMATS[value["format"]], "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "content": text}
