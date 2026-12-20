"""P4-F D1b: the wire 2.29.0 interpretation-evidence manifest of one stored candidate, built read-only.

Rules: fixtures/solution-intake/interpretation-evidence-builder/RULES.md (the manifest itself:
fixtures/solution-intake/interpretation-evidence-2.29.0/RULES.md sections 3 to 5). `assemble` builds the carried files,
their evidence artifacts and the manifest from the bytes of the carried documents; `from_sidecar` reads those bytes
from the interpretation sidecar for one stored conversion plan, on a read-only connection, and changes nothing. Nothing
here adopts, exports or submits anything: the caller (stage D, D3a and D3b) adds the wire documents and the proposal.
The checks here keep Tyr from building a manifest Bifrost would refuse for its capability, or one whose plan no
longer holds; judging the content is Bifrost's.
"""
import hashlib, json, re
from contextlib import closing
import interpretation_intake as ii
import interpretation_sidecar as sc
import interpretation_conversion_plans_216 as cp

VERSION = "2.29.0"
MANIFEST_PATH = "interpretation/0.json"
MIMIR_VERSION = "1.1.0"
SUBJECTS = {"2.3.0": "mapping", "2.11.0": "source"}  # generation-contract version -> assembly shape (2.29.0 RULES.md section 0)
SCOPE_TEXT = "Tyr's virtual run of the listed cases on the clean wire set; not the product's value, timing or behaviour"
MEDIA = {"interp-snapshot": "application/vnd.yggdrasil.mimir.interpretation-snapshot+json",
         "interp-bundle": "application/vnd.yggdrasil.mimir.source-bundle+json",
         "interp-profile": "application/vnd.yggdrasil.mimir.interpretation-profile+json",
         "interp-semantic-context": "application/vnd.yggdrasil.tyr.semantic-context+json",
         "interp-decision": "application/vnd.yggdrasil.tyr.review-decision+json",
         "interp-generation-contract": "application/vnd.yggdrasil.tyr.generation-contract+json",
         "interp-virtual-run": "application/vnd.yggdrasil.tyr.virtual-run+json",
         "interp-conversion-plan": "application/vnd.yggdrasil.tyr.conversion-plan+json"}
MIMIR = ("interpretation-snapshot", "source-bundle", "interpretation-profile")
ADOPTION = ("workspaceRevision", "workspaceSha256", "idempotencyKey")
KEY = re.compile(r"^[a-z][a-z0-9._-]{0,99}$")
SHA = re.compile(r"^[0-9a-f]{64}$")


def text(value): return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
def sha(raw): return hashlib.sha256(raw).hexdigest()
def _refuse(code, detail=""): raise sc.Refused(422, code, detail)


def _adoption(a):
    if not (isinstance(a, dict) and set(a) == set(ADOPTION) and type(a["workspaceRevision"]) is int and a["workspaceRevision"] >= 1
            and isinstance(a["workspaceSha256"], str) and SHA.fullmatch(a["workspaceSha256"])
            and isinstance(a["idempotencyKey"], str) and KEY.fullmatch(a["idempotencyKey"])):
        _refuse("evidence.request", "adoption")


def _wire_pins(target):
    """Every wire pin (kind, id, version, sha256) of a plan target, in target order."""
    out = []
    for k, v in target.items():
        for p in (v if isinstance(v, list) else [v]):
            if isinstance(p, dict) and "sha256" in p and "kind" in p: out.append(p)
    return out


def unconfirmed(capture, context, run):
    """RULES.md (2.29.0) section 4."""
    out = [] if capture == "declared-complete" else [f"capture scope is {capture}; no final-value equivalence is claimed"]
    out.append("no input bytes are carried: the Mimir set is synthetic")
    for k, v in context["body"].items():
        if isinstance(v, dict) and isinstance(v.get("confirmation"), dict) and v["confirmation"]["status"] != "confirmed":
            out.append(f"semantic context {k} is {v['confirmation']['status']}")
        if k == "validity" and isinstance(v, dict):
            for n, x in v.items():
                if isinstance(x, dict) and isinstance(x.get("confirmation"), dict) and x["confirmation"]["status"] != "confirmed":
                    out.append(f"semantic context validity.{n} is {x['confirmation']['status']}")
    out += [f"the virtual run does not cover {x}" for x in run["body"]["notCovered"]]
    out.append("runtime operation is not confirmed")
    return out


def assemble(carried, plan_wire, wire, adoption, at):
    """Builder RULES.md section 3. carried: the bytes of the carried documents ("snapshot", "bundle", "profile",
    "context", "decisions" (a list, in chain order), "contract", "run", "plan"); plan_wire: (kind, id, version) ->
    SHA-256 of every wire document the plan was computed with; wire: (kind, id, version) -> bytes of the wire documents
    the proposal will carry; adoption: the manifest's adoption record; at: capturedAt of the evidence artifacts.
    Returns ([(path, bytes)], proposal entries, manifest)."""
    _adoption(adoption)
    doc = {k: ii.parse(v.decode("utf-8")) for k, v in carried.items() if k != "decisions"}
    decisions = [ii.parse(v.decode("utf-8")) for v in carried["decisions"]]
    s, b, p, context, contract, run, plan = (doc[k] for k in ("snapshot", "bundle", "profile", "context", "contract", "run", "plan"))
    body = plan["body"]; shape = SUBJECTS.get(body["subject"]["contractVersion"])
    if shape is None or (body["target"] or {}).get("shape") != shape: _refuse("evidence.subject-unsupported", body["subject"]["contractVersion"])
    if body["status"] != "candidate": _refuse("evidence.not-candidate", ",".join(body["blockers"]))
    supports = p["body"].get("supports")
    if s.get("contractVersion") != MIMIR_VERSION or not isinstance(supports, list) or not supports \
            or any(not isinstance(x, dict) or x.get("inputFormats") != ["synthetic"] for x in supports):
        _refuse("evidence.profile-unsupported")
    rows = [[d["kind"], d["id"], d["version"], d["digest"]] for d in [contract, run, s, b, p, context] + decisions]
    rows += [[k[0], k[1], k[2], h] for k, h in plan_wire.items()]
    if cp._sha(sorted(rows)) != body["basis"]["workspace"]: _refuse("evidence.plan-stale", "basis")
    for x in _wire_pins(body["target"]):
        key = (x["kind"], x["id"], x["version"])
        if key not in wire or sha(wire[key]) != x["sha256"]: _refuse("evidence.target", "/".join(key))
    for key, h in sorted(plan_wire.items()):
        if key in wire and sha(wire[key]) != h: _refuse("evidence.plan-inputs", "/".join(key))

    raw = [("interp-snapshot", carried["snapshot"], s), ("interp-bundle", carried["bundle"], b), ("interp-profile", carried["profile"], p),
           ("interp-semantic-context", carried["context"], context)]
    raw += [(f"interp-decision-{i}", r, d) for i, (r, d) in enumerate(zip(carried["decisions"], decisions), 1)]
    raw += [("interp-generation-contract", carried["contract"], contract), ("interp-virtual-run", carried["run"], run),
            ("interp-conversion-plan", carried["plan"], plan)]
    scope = sorted({json.loads(x).get("equipmentInstanceId") for x in wire.values()} - {None})
    files, entries, pins = [], [], {}
    for aid, data, d in raw:
        path = f"data/interp/{aid}.json"
        art = {"kind": "evidence-artifact", "schemaVersion": "1.1.0", "id": aid, "version": "1.0.0", "origin": "synthetic",
               "file": {"path": path, "sha256": sha(data), "mediaType": MEDIA["interp-decision" if aid.startswith("interp-decision-") else aid]},
               "capturedAt": at, "product": None, "scope": scope}
        files += [(path, data), ("evidence/" + aid + ".json", text(art))]
        entries.append({"path": "evidence/" + aid + ".json", "kind": "evidence-artifact", "id": aid, "version": "1.0.0", "sha256": sha(text(art))})
        pins[aid] = {"evidence": {"id": aid, "version": "1.0.0"}, "sha256": sha(data),
                     "document": {"kind": d["kind"], "contractVersion": None if d["kind"] in MIMIR else d["contractVersion"],
                                  "id": d["id"], "version": d["version"], "digest": d["digest"]}}
    g = contract["body"]; rb = run["body"]
    manifest = {"kind": "interpretation-evidence", "schemaVersion": VERSION, "id": "interp-" + adoption["idempotencyKey"], "version": "1.0.0",
                "mimir": {"contractVersion": MIMIR_VERSION, "profileClass": "synthetic", "snapshot": pins["interp-snapshot"],
                          "bundle": pins["interp-bundle"], "profile": pins["interp-profile"]},
                "inputManifest": {"entries": s["body"]["inputManifest"], "bytesCarried": False},
                "endpoint": g["endpoint"], "closure": g["closure"], "captureScope": g["captureScope"], "exclusions": g["exclusions"],
                "scope": {"policy": "one-endpoint-closure"},
                "editor": {"semanticContext": pins["interp-semantic-context"],
                           "decisions": [pins[f"interp-decision-{i}"] for i in range(1, len(decisions) + 1)],
                           "generationContract": pins["interp-generation-contract"], "virtualRun": pins["interp-virtual-run"],
                           "conversionPlan": pins["interp-conversion-plan"]},
                "planInputs": [{"kind": r[0], "id": r[1], "version": r[2], "sha256": r[3]} for r in sorted(rows)],
                "planBasis": body["basis"],
                "status": {"businessFit": g["businessFit"]["status"], "virtualTest": rb["status"], "signedApproval": "not-requested", "runtimeConfirmation": "unknown"},
                "equivalence": {"engine": rb["engine"], "caseIds": [c["caseId"] for c in rb["cases"]], "notCovered": rb["notCovered"], "scope": SCOPE_TEXT},
                "unconfirmed": unconfirmed(g["captureScope"], context, run),
                "targets": body["target"],
                "adoption": {k: adoption[k] for k in ADOPTION}}
    files.append((MANIFEST_PATH, text(manifest)))
    entries.append({"path": MANIFEST_PATH, "kind": manifest["kind"], "id": manifest["id"], "version": manifest["version"], "sha256": sha(text(manifest))})
    return files, entries, manifest


def _raw(c, kind, pin):
    """The stored bytes of the editor document of `kind` the pin names, or None."""
    row = c.execute("SELECT digest, document_sha256 FROM editor_documents WHERE kind=? AND id=? AND version=?", (kind, pin["id"], pin["version"])).fetchone()
    return None if row is None or row[0] != pin["digest"] else sc._blob(c, row[1])


def _read(db, plan_pin):
    """The stored plan `plan_pin` of the sidecar of `db` and what it was computed with, on one read-only connection:
    (plan, carried bytes, plan wire rows {(kind, id, version): sha256}, stored wire bytes {(kind, id, version): bytes})."""
    with closing(sc._open(sc.path(db), "ro")) as c:
        c.execute("BEGIN")
        try:
            try: plan = sc._stored_editor(c, cp.KIND, plan_pin)
            except sc.BAD: _refuse("evidence.plan-stale", "damaged")
            if plan is None or sc._editor_pin(plan) != plan_pin: _refuse("evidence.plan-unknown", plan_pin["id"])
            try:
                sc._plan_check(c, plan)
                body = plan["body"]; subject, run = sc._plan_parts(c, body["subject"], body["run"])
                row, _, _ = sc._writable_set(c, subject["body"]["snapshotRef"]["digest"])
                g = subject["body"]
                carried = {"snapshot": sc._blob(c, row[2]), "bundle": sc._blob(c, row[3]), "profile": sc._blob(c, row[4]),
                           "context": _raw(c, "semantic-context", g["semanticContextRef"]),
                           "decisions": [sc._blob(c, h) for _, h, _ in sc._chain(c, row[1])],
                           "contract": _raw(c, "generation-contract", body["subject"]), "run": _raw(c, run["kind"], body["run"]) if run else b"null",
                           "plan": _raw(c, cp.KIND, plan_pin)}
                plan_wire = {(k, i, v): h for k, i, v, h in sc._wire_rows(c)}
                stored = sc._stored_wire(c)
            except (ii.Violation, sc.Refused, ValueError, KeyError, TypeError) as e:
                _refuse("evidence.plan-stale", getattr(e, "code", type(e).__name__))
        finally:
            c.execute("ROLLBACK")
    return plan, carried, plan_wire, stored


def read(db, plan_pin):
    """D3a-2: `_read` after the sidecar state and the pin are checked as `from_sidecar` checks them."""
    sc._ready(db)
    if not sc._is_pin(plan_pin) or plan_pin["kind"] != cp.KIND: _refuse("evidence.request", "plan")
    return _read(db, plan_pin)


def from_sidecar(db, plan_pin, adoption, wire, at):
    """Builder RULES.md section 2: the carried files of the stored conversion plan `plan_pin` of the sidecar of the
    workspace database `db`, read on one read-only connection, then `assemble`. Writes nothing."""
    sc._ready(db)
    if not sc._is_pin(plan_pin) or plan_pin["kind"] != cp.KIND: _refuse("evidence.request", "plan")
    _adoption(adoption)
    _, carried, plan_wire, _ = _read(db, plan_pin)
    return assemble(carried, plan_wire, wire, adoption, at)
