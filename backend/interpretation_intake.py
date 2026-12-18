"""P4-F A2: receive Mimir interpretation snapshots (contract 1.0.0 or 1.1.0) and check Tyr's editor documents (2.0.0; 2.2.0 for P4-F D0).

Tyr never parses a vendor file. It checks what Mimir published — schema, digest, internal references and pins
against the bundle/profile/request it names — and its own review, assessment and plan documents against that
snapshot. Nothing here writes: D0 adoption is backend/interpretation_adoption.py, storage (sidecar) is P4-F B. Documents checked together must share one snapshot
contract version; a mixed set is refused, not reconciled.

Digest (both contracts): SHA-256 over the UTF-8 bytes of the RFC 8785 (JCS) form of the document without its
top-level "digest" and "envelope". Numbers are integers within +/-(2**53-1); a decimal travels as a string.
This is Tyr's own implementation of that rule; it shares no code with Mimir's.
"""
import hashlib, json
from functools import lru_cache
from pathlib import Path
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
import interpretation_closure

R = Path(__file__).resolve().parents[1]
MIMIR = R/"vendor-contracts"/"mimir"/"interpretation"
EDITOR = R/"editor-contracts"/"2.0.0"
EDITOR_VERSIONS = ("2.0.0", "2.1.0", "2.2.0", "2.3.0", "2.4.0", "2.5.0", "2.6.0", "2.7.0", "2.8.0", "2.9.0", "2.10.0", "2.11.0", "2.12.0", "2.13.0", "2.14.0", "2.15.0", "2.16.0")  # schema registry only; check() takes no 2.3.0 to 2.16.0 document (see interpretation_contracts_23 to _27, interpretation_conditions_28, interpretation_records_29, interpretation_virtual_runs_210, interpretation_contracts_211, _212, interpretation_virtual_runs_213, interpretation_templates_214, interpretation_template_changes_215, interpretation_conversion_plans_216)
SNAPSHOT_KINDS = {"source-bundle", "interpretation-profile", "interpretation-snapshot", "interpret-request", "interpret-result"}
EDITOR_KINDS = {"review-decision", "endpoint-assessment", "conversion-plan"}
TRANSFER_KINDS = {"review-transfer"}  # editor 2.1.0 (SI11); the 2.0.0 kinds stay on 2.0.0
CONTEXT_KINDS = {"semantic-context", "generation-contract"}  # editor 2.2.0 (P4-F D0), with conversion-plan 2.2.0
CONDITION_KINDS = {"condition-rule", "record-context", "virtual-run", "object-template", "template-change", "object-application"}  # editor 2.8.0 to 2.10.0 and 2.13.0 to 2.15.0 (P4-F C1a, C1b, C2a, C2b-3, C3a, C3b); schema only here, check() does not take them
DIGESTED = {"source-bundle", "interpretation-profile", "interpretation-snapshot"} | EDITOR_KINDS | TRANSFER_KINDS | CONTEXT_KINDS
SNAPSHOT_VERSIONS = ("1.0.0", "1.1.0")
UNMARKED_VERSIONS = ("1.0.0",)  # no edge access, no node state: a write or state cannot be ruled out
VERSIONS = {**{k: SNAPSHOT_VERSIONS for k in SNAPSHOT_KINDS}, **{k: ("2.0.0",) for k in EDITOR_KINDS}, **{k: ("2.1.0",) for k in TRANSFER_KINDS},
            **{k: ("2.2.0",) for k in CONTEXT_KINDS}, "conversion-plan": ("2.0.0", "2.2.0")}
MIMIR_EVIDENCE = {"observed-in-artifact", "derived-by-rule"}
TYR_EVIDENCE = {"declared-by-reviewer", "verified-by-virtual-case"}
MAX_SAFE = 2**53 - 1


class Violation(Exception):
    def __init__(self, code, at=""):
        super().__init__(code + (" at " + at if at else "")); self.code = code


def _pairs(items):
    d = {}
    for k, v in items:
        if k in d: raise Violation("json.duplicate-key", k)
        d[k] = v
    return d


class _Decimal(str):
    """A non-integer number token, kept so the number rule can reject it with a location."""


def parse(text):
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_float=_Decimal,
                          parse_constant=lambda c: (_ for _ in ()).throw(Violation("jcs.non-integer-number", c)))
    except json.JSONDecodeError as e:
        raise Violation("json.invalid", str(e))


def load(path): return parse(Path(path).read_bytes().decode("utf-8"))


_ESC = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _string(s, at):
    out = []
    for ch in s:
        c = ord(ch)
        if ch in _ESC: out.append(_ESC[ch])
        elif c < 0x20: out.append("\\u%04x" % c)
        elif 0xD800 <= c <= 0xDFFF: raise Violation("jcs.lone-surrogate", at)
        else: out.append(ch)
    return '"' + "".join(out) + '"'


def jcs(v, at=""):
    if v is None: return "null"
    if v is True: return "true"
    if v is False: return "false"
    if isinstance(v, (_Decimal, float)): raise Violation("jcs.non-integer-number", at)
    if isinstance(v, int):
        if abs(v) > MAX_SAFE: raise Violation("jcs.unsafe-integer", at)
        return str(v)
    if isinstance(v, str): return _string(v, at)
    if isinstance(v, list): return "[" + ",".join(jcs(x, f"{at}/{i}") for i, x in enumerate(v)) + "]"
    if isinstance(v, dict):
        keys = sorted(v, key=lambda k: k.encode("utf-16-be", "surrogatepass"))
        return "{" + ",".join(_string(k, at) + ":" + jcs(v[k], f"{at}/{k}") for k in keys) + "}"
    raise Violation("jcs.unsupported-node", at)


def digest(doc):
    return hashlib.sha256(jcs({k: v for k, v in doc.items() if k not in ("digest", "envelope")}).encode("utf-8")).hexdigest()


def _no_remote(uri): raise ValueError("External schema retrieval prohibited: " + uri)


@lru_cache(maxsize=1)
def _registry():
    reg = Registry(retrieve=_no_remote)
    for p in [p for v in SNAPSHOT_VERSIONS for p in (MIMIR/v).glob("*.schema.json")] + [p for v in EDITOR_VERSIONS for p in (EDITOR.parent/v).glob("*.schema.json")]:
        s = json.loads(p.read_text(encoding="utf-8")); Draft202012Validator.check_schema(s)
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
    return reg


@lru_cache(maxsize=32)
def _validator(kind, version):
    prefix = f"urn:tyr:editor:{version}:" if kind in EDITOR_KINDS | TRANSFER_KINDS | CONTEXT_KINDS | CONDITION_KINDS else f"urn:mimir:interpretation:{version}:"
    return Draft202012Validator(_registry().contents(prefix + kind + ".schema.json"), registry=_registry())


def _schema(doc, kind):
    # A decimal token is a str subclass; the number rule has already rejected it before this point.
    errors = sorted(_validator(kind, doc["contractVersion"]).iter_errors(doc), key=lambda e: list(map(str, e.path)))
    if errors: raise Violation("contract.schema", errors[0].message)


def check(doc):
    """One document on its own: kind, contract version, number rules, evidence ownership, schema, digest, internal references."""
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    kind = doc.get("kind")
    if kind not in VERSIONS: raise Violation("contract.kind-unknown", str(kind))
    if doc.get("contractVersion") not in VERSIONS[kind]: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    jcs(doc)
    if kind == "interpretation-snapshot":
        for c in doc.get("body", {}).get("claims", []):
            if c.get("evidenceBasis") in TYR_EVIDENCE: raise Violation("snapshot.evidence-basis-not-owned", str(c.get("claimId")))
    if kind == "review-decision" and doc.get("body", {}).get("evidenceBasis") in MIMIR_EVIDENCE:
        raise Violation("editor.evidence-basis-not-owned", str(doc.get("id")))
    if kind == "review-transfer":
        body = doc.get("body", {})
        if body.get("sourceContinuity", {}).get("evidenceBasis") != "declared-by-reviewer": raise Violation("transfer.continuity-missing", str(doc.get("id")))
        for m in body.get("mappings", []):
            if m.get("evidenceBasis") != "declared-by-reviewer": raise Violation("transfer.mapping-evidence-not-owned", str(m.get("from")))
    _schema(doc, kind)
    if kind in DIGESTED and digest(doc) != doc["digest"]: raise Violation("digest.mismatch", f"{kind}:{doc['id']}")
    if kind == "source-bundle": _bundle(doc["body"])
    if kind == "interpretation-snapshot": _snapshot(doc["body"], doc["contractVersion"])


def _same_version(first, *others):
    for o in others:
        if o["contractVersion"] != first["contractVersion"]:
            raise Violation("contract.version-mixed", f"{first['contractVersion']} and {o['contractVersion']}")


def _ref(ref, doc, code):
    if [ref.get(k) for k in ("kind", "id", "version", "digest")] != [doc.get(k) for k in ("kind", "id", "version", "digest")]:
        raise Violation(code, str(ref.get("id")))


def _pins(pins, known):
    for p in pins:
        if p["artifactId"] not in known: raise Violation("pin.artifact-unknown", p["artifactId"])
        if known[p["artifactId"]] != p["sha256"]: raise Violation("pin.artifact-mismatch", p["artifactId"])


def _artifacts(bundle): return {a["artifactId"]: a["sha256"] for a in bundle["body"]["artifacts"]}


def check_pinned(snapshot, bundle, profile):
    """A snapshot against the bundle and profile it names. This is the SI19 receive check: no vendor file is read."""
    for d in (snapshot, bundle, profile): check(d)
    _same_version(snapshot, bundle, profile)
    b = snapshot["body"]; _ref(b["bundleRef"], bundle, "pin.bundle-mismatch"); _ref(b["profileRef"], profile, "pin.profile-mismatch")
    known = _artifacts(bundle); _pins(b["inputManifest"], known)
    if b["coverage"]["artifactsRead"] + b["coverage"]["artifactsSkipped"] > len(known):
        raise Violation("snapshot.coverage-mismatch", "more artifacts counted than the bundle holds")
    rules = {(r["ruleId"], r["version"]) for r in profile["body"]["rules"]}
    for c in b["claims"]:
        if "rule" in c and (c["rule"]["ruleId"], c["rule"]["version"]) not in rules: raise Violation("pin.rule-unknown", c["claimId"])


def check_request(request, bundle, profile):
    for d in (request, bundle, profile): check(d)
    _same_version(request, bundle, profile)
    _ref(request["bundleRef"], bundle, "pin.bundle-mismatch"); _ref(request["profileRef"], profile, "pin.profile-mismatch")
    _pins(request["artifactPins"], _artifacts(bundle))


def check_result(result, request, snapshot):
    check(result); check(request); _same_version(result, request)
    if result["requestId"] != request["requestId"]: raise Violation("result.request-mismatch", result["requestId"])
    if "snapshotRef" not in result: return
    check(snapshot); _same_version(result, snapshot); _ref(result["snapshotRef"], snapshot, "pin.snapshot-mismatch")
    b = snapshot["body"]
    if b["bundleRef"] != request["bundleRef"]: raise Violation("pin.bundle-mismatch", "snapshot and request name different bundles")
    if b["profileRef"] != request["profileRef"]: raise Violation("pin.profile-mismatch", "snapshot and request name different profiles")
    _pins(b["inputManifest"], {p["artifactId"]: p["sha256"] for p in request["artifactPins"]})


def _bundle(body):
    ids = set()
    for a in body["artifacts"]:
        if a["artifactId"] in ids: raise Violation("bundle.artifact-duplicate", a["artifactId"])
        ids.add(a["artifactId"])
    for a in body["artifacts"]:
        r = a.get("redaction")
        if r and (r["derivedFrom"] not in ids or r["derivedFrom"] == a["artifactId"]): raise Violation("bundle.redaction-source-missing", a["artifactId"])
    for c in body["productClaims"]:
        for i in c.get("artifactIds", []):
            if i not in ids: raise Violation("bundle.claim-artifact-missing", i)


def _unique(items, field):
    seen = set()
    for x in items:
        if x[field] in seen: raise Violation("snapshot.id-duplicate", f"{field}:{x[field]}")
        seen.add(x[field])
    return seen


def _snapshot(b, version):
    pinned = set()
    for p in b["inputManifest"]:
        if p["artifactId"] in pinned: raise Violation("snapshot.id-duplicate", "inputManifest:" + p["artifactId"])
        pinned.add(p["artifactId"])
    if b["coverage"]["artifactsRead"] != len(pinned): raise Violation("snapshot.coverage-mismatch", "artifactsRead differs from inputManifest")
    nodes = _unique(b["nativeNodes"], "nodeId"); edges = _unique(b["referenceEdges"], "edgeId")
    claims = _unique(b["claims"], "claimId"); _unique(b["unresolved"], "issueId")

    def node(i):
        if i not in nodes: raise Violation("snapshot.node-missing", i)

    def loc(l):
        if l["artifactId"] not in pinned: raise Violation("snapshot.locator-artifact-unpinned", l["artifactId"])
    for n in b["nativeNodes"]:
        loc(n["locator"])
        if "payload" in n: loc(n["payload"])
    for e in b["referenceEdges"]:
        node(e["owner"]["nodeId"])
        if "targetNodeId" in e: node(e["targetNodeId"])
        for c in e.get("candidates", []): node(c)
    for c in b["claims"]:
        node(c["subject"]["nodeId"])
        for l in c["locators"]: loc(l)
        for d in c.get("dependsOn", {}).get("claimIds", []):
            if d not in claims: raise Violation("snapshot.claim-missing", d)
        for d in c.get("dependsOn", {}).get("edgeIds", []):
            if d not in edges: raise Violation("snapshot.edge-missing", d)
    for u in b["unresolved"]:
        if "nodeId" in u: node(u["nodeId"])
        if "edgeId" in u and u["edgeId"] not in edges: raise Violation("snapshot.edge-missing", u["edgeId"])
        if "locator" in u: loc(u["locator"])
        for a in u["affectedNodeIds"]: node(a)
    for d in b["diagnostics"]:
        if "locator" in d: loc(d["locator"])
    if version != "1.0.0": _state(b)


def _state(b):
    """1.1.0: a known state rests on an asserted claim about that node's "state" with the same value; an unknown
    state comes with a behavior-unknown item on that node. The interpreter does not guess, and neither does Tyr."""
    claims = {c["claimId"]: c for c in b["claims"]}
    behavior_unknown = {u["nodeId"] for u in b["unresolved"] if u["code"] == "behavior-unknown" and "nodeId" in u}
    for n in b["nativeNodes"]:
        if "state" not in n: continue
        if n["state"] == "unknown":
            if n["nodeId"] not in behavior_unknown: raise Violation("snapshot.state-unknown-unexplained", n["nodeId"])
            continue
        c = claims.get(n["stateClaimId"])
        if c is None: raise Violation("snapshot.claim-missing", n["stateClaimId"])
        if (c["subject"]["nodeId"], c["subject"]["field"], c["value"], c["status"]) != (n["nodeId"], "state", n["state"], "asserted"):
            raise Violation("snapshot.state-claim-mismatch", n["nodeId"])


# ---- Tyr editor documents (2.0.0) -------------------------------------------------------------------------

def _pin(doc): return {k: doc[k] for k in ("kind", "id", "version", "digest")}


def _targets(snapshot):
    b = snapshot["body"]
    return {"node": {n["nodeId"] for n in b["nativeNodes"]}, "edge": {e["edgeId"] for e in b["referenceEdges"]},
            "claim": {c["claimId"] for c in b["claims"]}, "issue": {u["issueId"] for u in b["unresolved"]}}


def check_decisions(decisions, snapshot):
    """Review decisions about one snapshot, oldest first: each names an existing target and links to the one before it."""
    check(snapshot); targets = _targets(snapshot); previous = None; seen = set()
    for d in decisions:
        check(d); b = d["body"]
        _ref(b["snapshotRef"], snapshot, "pin.snapshot-mismatch")
        if b["target"]["id"] not in targets[b["target"]["type"]]: raise Violation("editor.target-missing", b["target"]["id"])
        if b["previousDecisionDigest"] != previous or d["digest"] in seen: raise Violation("editor.chain-broken", d["id"])
        previous = d["digest"]; seen.add(d["digest"])


CAPTURE_RANK = {"unknown": 0, "partial": 1, "declared-complete": 2}


def check_assessment(assessment, snapshot, profile, decisions=()):
    """The declared closure must be the computed one (§5); a complete claim over an incomplete closure is an over-claim."""
    check(assessment); check(snapshot); check(profile); _same_version(snapshot, profile); b = assessment["body"]
    _ref(b["snapshotRef"], snapshot, "pin.snapshot-mismatch")
    _ref(snapshot["body"]["profileRef"], profile, "pin.profile-mismatch")
    t = _targets(snapshot)
    if b["endpoint"]["nodeId"] not in t["node"]: raise Violation("editor.target-missing", b["endpoint"]["nodeId"])
    for n in b["closure"]["nodeIds"]:
        if n not in t["node"]: raise Violation("editor.target-missing", n)
    for e in b["closure"]["edgeIds"]:
        if e not in t["edge"]: raise Violation("editor.target-missing", e)
    if b["endpoint"]["nodeId"] not in b["closure"]["nodeIds"]: raise Violation("editor.closure-without-endpoint", b["endpoint"]["nodeId"])
    computed = interpretation_closure.closure(snapshot, b["endpoint"]["nodeId"], profile["body"]["limits"]["maxReferenceDepth"])
    if b["closure"]["completeness"] == "complete" and computed["completeness"] != "complete":
        raise Violation("editor.closure-overclaimed", ",".join(r["ref"] for r in computed["reasons"]))
    if (sorted(b["closure"]["nodeIds"]), sorted(b["closure"]["edgeIds"]), b["closure"]["completeness"]) != \
            (computed["nodeIds"], computed["edgeIds"], computed["completeness"]):
        raise Violation("editor.closure-mismatch", b["endpoint"]["nodeId"])
    axes = b["axes"]
    if axes["structure"]["status"] == "complete" and b["closure"]["completeness"] != "complete":
        raise Violation("editor.axis-inconsistent", "structure complete over an incomplete closure")
    if CAPTURE_RANK[axes["capture"]["status"]] > CAPTURE_RANK[snapshot["body"]["coverage"]["capture"]]:
        raise Violation("editor.axis-inconsistent", "capture claimed beyond the snapshot's coverage")
    known = {d["digest"]: d for d in decisions}
    for ref in b.get("decisionRefs", []):
        if ref["digest"] not in known: raise Violation("pin.decision-unknown", ref["id"])
        _ref(ref, known[ref["digest"]], "pin.decision-mismatch")


def _axes_ready(assessment, losses):
    a = assessment["body"]; axes = a["axes"]
    return (a["closure"]["completeness"] == "complete" and axes["structure"]["status"] == "complete"
            and axes["representation"]["status"] == "representable" and axes["meaning"]["status"] == "reviewer-confirmed"
            and axes["virtualEquivalence"]["status"] == "passed-within-scope" and not losses
            and not any(x["blockers"] for x in axes.values()))


def check_plan(plan, assessment, snapshot, profile, decisions=(), **d0):
    """A 2.0.0 plan against its assessment; a 2.2.0 plan goes to check_plan_d0 and needs its D0 companions."""
    if isinstance(plan, dict) and plan.get("contractVersion") == "2.2.0":
        return check_plan_d0(plan, assessment, snapshot, profile, decisions, **d0)
    if d0: raise TypeError("D0 companions apply to a 2.2.0 plan only")
    check(plan); check_assessment(assessment, snapshot, profile, decisions); b = plan["body"]
    _ref(b["assessmentRef"], assessment, "pin.assessment-mismatch")
    _ref(b["snapshotRef"], snapshot, "pin.snapshot-mismatch")
    if b["profileRef"] != snapshot["body"]["profileRef"]: raise Violation("pin.profile-mismatch", b["profileRef"]["id"])
    known = {d["digest"]: d for d in decisions}
    for ref in b.get("decisionRefs", []):
        if ref["digest"] not in known: raise Violation("pin.decision-unknown", ref["id"])
        _ref(ref, known[ref["digest"]], "pin.decision-mismatch")
    nodes = _targets(snapshot)["node"]
    for m in b["mappings"]:
        if m["nativeNodeId"] not in nodes: raise Violation("editor.target-missing", m["nativeNodeId"])
    if b["status"] == "candidate":
        a = assessment["body"]
        if not _axes_ready(assessment, b["losses"]): raise Violation("editor.plan-overclaimed", plan["id"])
        if snapshot["contractVersion"] in UNMARKED_VERSIONS:
            raise Violation("editor.plan-blocked", "access-unmarked:" + snapshot["contractVersion"])
        computed = interpretation_closure.closure(snapshot, a["endpoint"]["nodeId"], profile["body"]["limits"]["maxReferenceDepth"])
        blockers = interpretation_closure.conversion_blockers(computed)
        if blockers: raise Violation("editor.plan-blocked", ",".join(f"{k}:{r}" for k, r in blockers))


# ---- Tyr editor documents 2.2.0 (P4-F D0) -------------------------------------------------------------------
# One endpoint of a 1.1.0 snapshot becomes existing wire documents. The generated wire files and the oracle result
# arrive as raw bytes (wire documents are pinned by raw SHA-256, editor and Mimir documents by JCS digest). Nothing
# here runs a preview or writes anything. A plan ends at "candidate"; backend/interpretation_adoption.py adopts and submits it.

D0_SNAPSHOT_VERSIONS = ("1.1.0",)
TRANSFORM_RULES = {"int4-to-int32": {"nativeDataType": "Int4", "valueType": "Int32"}}  # no transform step
WIRE_TARGETS = ("sourceDefinition", "semanticDefinition", "targetInstance", "mappingSet")
ORACLE_FIELDS = {"oracle", "harnessVersion", "casesSha256", "workspaceSha256", "mappingSetId", "mappingId", "evaluationContext", "cases"}


def closure_digest(snapshot_digest, endpoint, node_ids, edge_ids):
    """SHA-256 of the JCS form of {snapshotDigest, endpoint, nodeIds, edgeIds}, id lists sorted by code point."""
    value = {"snapshotDigest": snapshot_digest, "endpoint": endpoint, "nodeIds": sorted(node_ids), "edgeIds": sorted(edge_ids)}
    return hashlib.sha256(jcs(value).encode("utf-8")).hexdigest()


def _contained(snapshot, endpoint):
    """Nodes the endpoint contains through resolved contains edges, transitively. Evaluation never follows these."""
    owned = {}
    for e in snapshot["body"]["referenceEdges"]:
        if e["relation"] == "contains" and e["resolution"] == "resolved": owned.setdefault(e["owner"]["nodeId"], []).append(e["targetNodeId"])
    seen, todo = set(), [endpoint]
    while todo:
        for t in owned.get(todo.pop(), []):
            if t != endpoint and t not in seen: seen.add(t); todo.append(t)
    return seen


def exclusions(snapshot, computed, endpoint):
    """The unresolved items the closure leaves out, by the closure's own touch rule (nodeId, edgeId, affectedNodeIds)."""
    nodes, edges, inner, out = set(computed["nodeIds"]), set(computed["edgeIds"]), _contained(snapshot, endpoint), []
    for u in snapshot["body"]["unresolved"]:
        if u.get("nodeId") in nodes or u.get("edgeId") in edges or nodes & set(u["affectedNodeIds"]): continue
        near = ({u["nodeId"]} if "nodeId" in u else set()) | set(u["affectedNodeIds"])
        out.append({"unresolvedId": u["issueId"], "relation": "contained-by-endpoint" if near & inner else "outside-closure"})
    return out


def oracle_digests(cases):
    """JCS digests of the oracle's inputs, expected and observed results, each as [{caseId, value}] in case order,
    so equal expected and observed results have equal digests."""
    return {part: hashlib.sha256(jcs([{"caseId": c["caseId"], "value": c[part]} for c in cases]).encode("utf-8")).hexdigest()
            for part in ("sample", "expected", "observed")}


def _decision(ref, known):
    if ref["digest"] not in known: raise Violation("pin.decision-unknown", ref["id"])
    _ref(ref, known[ref["digest"]], "pin.decision-mismatch")
    return known[ref["digest"]]


def _about(decision, snapshot, endpoint):
    t = decision["body"]["target"]
    if t["type"] == "node": return t["id"] == endpoint
    return t["type"] == "claim" and any(c["claimId"] == t["id"] and c["subject"]["nodeId"] == endpoint for c in snapshot["body"]["claims"])


def _declared(ref, known, snapshot, endpoint):
    d = _decision(ref, known)
    if (d["body"]["decision"], d["body"]["evidenceBasis"]) != ("confirm", "declared-by-reviewer"): raise Violation("editor.declaration-not-confirmed", d["id"])
    if not _about(d, snapshot, endpoint): raise Violation("editor.decision-endpoint-mismatch", d["id"])
    return d


def _wire(pin, wire):
    key = (pin["kind"], pin["id"], pin["version"]); name = ":".join(key)
    if key not in wire: raise Violation("pin.wire-missing", name)
    if hashlib.sha256(wire[key]).hexdigest() != pin["sha256"]: raise Violation("pin.wire-mismatch", name)
    doc = parse(wire[key].decode("utf-8"))
    if not isinstance(doc, dict) or [doc.get(k) for k in ("kind", "id", "version")] != list(key): raise Violation("pin.wire-identity", name)
    return doc


def _member(semantic, path):
    if len(path) != 1: raise Violation("wire.member-path-unsupported", "D0 maps one top-level member")
    found = [m for m in semantic["members"] if m["memberId"] == path[0]["memberId"]]
    if len(found) != 1: raise Violation("wire.member-missing", path[0]["memberId"])
    return found[0]


def _d0_snapshot(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("contractVersion") not in D0_SNAPSHOT_VERSIONS:
        raise Violation("editor.snapshot-version-unsupported", str(snapshot.get("contractVersion") if isinstance(snapshot, dict) else None))


def check_semantic_context(context, snapshot, decisions, wire):
    """The context's snapshot and decision pins, and the wire member it is about."""
    check(context); check(snapshot); b = context["body"]; known = {d["digest"]: d for d in decisions}
    _ref(b["snapshotRef"], snapshot, "pin.snapshot-mismatch")
    for part in (b["scope"], b["valueCategory"]):
        for ref in part["confirmation"]["decisionRefs"]: _decision(ref, known)
    try: _member(_wire(b["semanticDefinition"], wire), b["memberPath"])
    except (KeyError, TypeError, AttributeError) as e: raise Violation("wire.shape", str(e))


def check_generation_contract(contract, snapshot, bundle, profile, decisions, context, wire):
    """Endpoint, closure, exclusions, rule, declarations and generated wire documents of one GenerationContract."""
    _d0_snapshot(snapshot); check(contract); check_pinned(snapshot, bundle, profile); check_decisions(decisions, snapshot)
    b = contract["body"]
    _ref(b["snapshotRef"], snapshot, "pin.snapshot-mismatch"); _ref(b["bundleRef"], bundle, "pin.bundle-mismatch")
    _ref(b["profileRef"], profile, "pin.profile-mismatch"); _ref(b["semanticContextRef"], context, "pin.semantic-context-mismatch")
    check_semantic_context(context, snapshot, decisions, wire)
    nodes = {n["nodeId"]: n for n in snapshot["body"]["nativeNodes"]}; claims = {c["claimId"]: c for c in snapshot["body"]["claims"]}
    ep = b["endpoint"]; endpoint = ep["nativeNodeId"]
    if endpoint not in nodes: raise Violation("editor.target-missing", endpoint)
    node = nodes[endpoint]
    if ep["nodeKey"] != {"namespace": node["namespace"], "nativeId": node["nativeId"]}: raise Violation("editor.node-key-mismatch", endpoint)
    if sum((n["namespace"], n["nativeId"]) == (node["namespace"], node["nativeId"]) for n in nodes.values()) > 1:
        raise Violation("editor.native-key-ambiguous", endpoint)
    for i in ep["claimIds"]:
        if i not in claims or claims[i]["subject"]["nodeId"] != endpoint or claims[i]["status"] != "asserted": raise Violation("editor.claim-not-about-endpoint", i)
    computed = interpretation_closure.closure(snapshot, endpoint, profile["body"]["limits"]["maxReferenceDepth"])
    if computed["completeness"] != "complete": raise Violation("editor.closure-incomplete", ",".join(r["ref"] for r in computed["reasons"]))
    blockers = interpretation_closure.conversion_blockers(computed)
    if blockers: raise Violation("editor.plan-blocked", ",".join(f"{k}:{r}" for k, r in blockers))
    c = b["closure"]
    if (sorted(c["nodeIds"]), sorted(c["edgeIds"])) != (computed["nodeIds"], computed["edgeIds"]): raise Violation("editor.closure-mismatch", endpoint)
    if c["digest"] != closure_digest(snapshot["digest"], endpoint, c["nodeIds"], c["edgeIds"]): raise Violation("editor.closure-digest-mismatch", endpoint)
    if b["captureScope"] != snapshot["body"]["coverage"]["capture"]: raise Violation("editor.capture-mismatch", b["captureScope"])
    pairs = lambda xs: sorted((x["unresolvedId"], x["relation"]) for x in xs)
    if pairs(b["exclusions"]) != pairs(exclusions(snapshot, computed, endpoint)): raise Violation("editor.exclusions-mismatch", endpoint)
    known = {d["digest"]: d for d in decisions}; rule = TRANSFORM_RULES[b["transform"]["ruleId"]]
    _declared(b["transform"]["decisionRef"], known, snapshot, endpoint)
    if [claims[i]["value"] for i in ep["claimIds"] if claims[i]["subject"]["field"] == "dataType"] != [rule["nativeDataType"]]:
        raise Violation("editor.transform-rule-mismatch", "dataType")
    declared = {}
    for d in b["declarations"]:
        if d["field"] in declared: raise Violation("editor.declaration-duplicate", d["field"])
        _declared(d["decisionRef"], known, snapshot, endpoint); declared[d["field"]] = d["value"]
    if set(declared) != {"unit", "accessMode"}: raise Violation("editor.declaration-missing", ",".join(sorted({"unit", "accessMode"} - set(declared))))
    t = b["targets"]
    if (t["semanticDefinition"], t["memberPath"]) != (context["body"]["semanticDefinition"], context["body"]["memberPath"]):
        raise Violation("pin.semantic-context-mismatch", "semanticDefinition/memberPath")
    try:
        src, semantic, target, mapping_set = (_wire(t[k], wire) for k in WIRE_TARGETS); a = src["access"]
        if (src.get("sourceKind"), a["kind"]) != ("solution-tag", "solution-tag"): raise Violation("wire.source-kind-unsupported", src["id"])
        if a["tagPath"] != node["nativeId"]: raise Violation("wire.tag-path-mismatch", a["tagPath"])
        if not any(s["product"] == a["solutionName"] and a["solutionVersion"] in s["versions"] for s in profile["body"]["supports"]):
            raise Violation("wire.solution-unsupported", a["solutionName"] + " " + a["solutionVersion"])
        if src["status"] != "ready": raise Violation("wire.source-not-ready", src["id"])
        if src["rawRepresentation"] != {"mode": "typed", "valueType": rule["valueType"]}: raise Violation("editor.transform-rule-mismatch", "valueType")
        if src["accessMode"] != declared["accessMode"]: raise Violation("editor.declaration-mismatch", "accessMode")
        if src["unit"] != {"status": "known", "code": declared["unit"]}: raise Violation("editor.declaration-mismatch", "unit")
        found = [m for m in mapping_set["mappings"] if m["mappingId"] == t["mappingId"]]
        if len(found) != 1: raise Violation("wire.mapping-missing", t["mappingId"])
        m = found[0]
        if m["valueRef"] != {"kind": "source", "sourceRef": {"id": src["id"], "version": src["version"]}}: raise Violation("wire.mapping-source-mismatch", t["mappingId"])
        if m["memberPath"] != t["memberPath"]: raise Violation("wire.member-path-mismatch", t["mappingId"])
        if m["transform"] != []: raise Violation("editor.transform-rule-mismatch", "transform")
        if m["outputUnit"] != src["unit"]: raise Violation("editor.declaration-mismatch", "outputUnit")
        if mapping_set["targetInstanceRef"] != {"id": target["id"], "version": target["version"]}: raise Violation("wire.target-mismatch", mapping_set["id"])
        if target["semanticDefinitionRef"] != {"id": semantic["id"], "version": semantic["version"]}: raise Violation("wire.target-mismatch", target["id"])
        member = _member(semantic, t["memberPath"])
        if (member["valueType"], member["unit"]) != (rule["valueType"], src["unit"]): raise Violation("wire.member-mismatch", member["memberId"])
        if len({src["equipmentInstanceId"], target["equipmentInstanceId"], mapping_set["equipmentInstanceId"]}) != 1: raise Violation("wire.equipment-mismatch", src["id"])
    except (KeyError, TypeError, AttributeError) as e: raise Violation("wire.shape", str(e))
    return computed


def _oracle(plan, contract, equivalence, raw):
    b = plan["body"]; pin = b["oracle"]
    if hashlib.sha256(raw).hexdigest() != pin["resultSha256"]: raise Violation("pin.oracle-mismatch", pin["oracle"])
    r = parse(raw.decode("utf-8")); t = contract["body"]["targets"]
    try:
        if not isinstance(r, dict) or set(r) != ORACLE_FIELDS: raise Violation("oracle.shape", "fields")
        if (r["oracle"], r["harnessVersion"]) != (pin["oracle"], pin["harnessVersion"]): raise Violation("pin.oracle-mismatch", r["oracle"])
        if (r["mappingSetId"], r["mappingId"]) != (t["mappingSet"]["id"], t["mappingId"]): raise Violation("oracle.mapping-mismatch", r["mappingId"])
        if r["workspaceSha256"] != b["workspace"]["sha256"]: raise Violation("oracle.workspace-mismatch", r["workspaceSha256"])
        ids = [c["caseId"] for c in r["cases"]]
        if len(set(ids)) != len(ids) or sorted(ids) != sorted(pin["caseIds"]): raise Violation("oracle.cases-mismatch", pin["oracle"])
        v = equivalence["body"].get("virtualCase"); digests = oracle_digests(r["cases"])
        if v is None or (v["caseId"], v["harnessVersion"]) != (pin["oracle"], pin["harnessVersion"]): raise Violation("editor.equivalence-not-passed", equivalence["id"])
        if (v["inputDigest"], v["expectedDigest"], v["observedDigest"]) != (digests["sample"], digests["expected"], digests["observed"]):
            raise Violation("pin.oracle-mismatch", "virtualCase digests")
        return [c["caseId"] for c in r["cases"] if c["expected"] != c["observed"]]
    except (KeyError, TypeError, AttributeError) as e: raise Violation("oracle.shape", str(e))


def check_plan_d0(plan, assessment, snapshot, profile, decisions=(), *, bundle, semantic_context, generation_contract, wire, oracle_result):
    """ConversionPlan 2.2.0 (P4-F D0): every pin, the decisions themselves, one endpoint throughout, the oracle result,
    and for "candidate" a confirmed meaning, a passed oracle, validation passed and no loss. No status beyond candidate."""
    _d0_snapshot(snapshot); check(plan); b = plan["body"]
    if plan["contractVersion"] != "2.2.0": raise Violation("contract.version-unsupported", plan["contractVersion"])
    check_assessment(assessment, snapshot, profile, decisions)
    check_generation_contract(generation_contract, snapshot, bundle, profile, decisions, semantic_context, wire)
    for key, doc, code in (("assessmentRef", assessment, "pin.assessment-mismatch"), ("semanticContextRef", semantic_context, "pin.semantic-context-mismatch"),
                           ("generationContractRef", generation_contract, "pin.generation-contract-mismatch"), ("snapshotRef", snapshot, "pin.snapshot-mismatch"),
                           ("bundleRef", bundle, "pin.bundle-mismatch"), ("profileRef", profile, "pin.profile-mismatch")):
        _ref(b[key], doc, code)
    g = generation_contract["body"]; s = semantic_context["body"]; known = {d["digest"]: d for d in decisions}
    if b["closureDigest"] != g["closure"]["digest"]: raise Violation("editor.closure-digest-mismatch", plan["id"])
    if not b["decisionRefs"]: raise Violation("editor.plan-decisions-empty", plan["id"])
    listed = {_decision(ref, known)["digest"] for ref in b["decisionRefs"]}
    used = {b["meaningDecisionRef"]["digest"], b["equivalenceDecisionRef"]["digest"], g["transform"]["decisionRef"]["digest"]}
    used |= {d["decisionRef"]["digest"] for d in g["declarations"]} | {r["digest"] for r in s["scope"]["confirmation"]["decisionRefs"]}
    if not used <= listed: raise Violation("editor.plan-decision-unlisted", plan["id"])
    endpoint = assessment["body"]["endpoint"]["nodeId"]
    if g["endpoint"]["nativeNodeId"] != endpoint: raise Violation("editor.endpoint-mismatch", g["endpoint"]["nativeNodeId"])
    for m in b["mappings"]:
        if (m["nativeNodeId"], m["nodeKey"]) != (endpoint, g["endpoint"]["nodeKey"]): raise Violation("editor.endpoint-mismatch", m["nativeNodeId"])
    if sorted(json.dumps(m["target"], sort_keys=True) for m in b["mappings"]) != sorted(json.dumps(g["targets"][k], sort_keys=True) for k in WIRE_TARGETS):
        raise Violation("editor.plan-targets-mismatch", plan["id"])
    meaning, equivalence = _decision(b["meaningDecisionRef"], known), _decision(b["equivalenceDecisionRef"], known)
    for d in (meaning, equivalence):
        if not _about(d, snapshot, endpoint): raise Violation("editor.decision-endpoint-mismatch", d["id"])
    failed = _oracle(plan, generation_contract, equivalence, oracle_result)
    if b["status"] != "candidate": return
    if not _axes_ready(assessment, b["losses"]): raise Violation("editor.plan-overclaimed", plan["id"])
    if b["validation"]["status"] != "passed": raise Violation("editor.plan-validation-not-passed", b["validation"]["status"])
    if (meaning["body"]["decision"], meaning["body"]["evidenceBasis"]) != ("confirm", "declared-by-reviewer") \
            or s["scope"]["confirmation"]["status"] != "confirmed" or b["meaningDecisionRef"] not in s["scope"]["confirmation"]["decisionRefs"]:
        raise Violation("editor.meaning-not-confirmed", meaning["id"])
    v = equivalence["body"].get("virtualCase") or {}
    if (equivalence["body"]["decision"], equivalence["body"]["evidenceBasis"]) != ("confirm", "verified-by-virtual-case") \
            or v.get("expectedDigest") != v.get("observedDigest") or failed:
        raise Violation("editor.equivalence-not-passed", ",".join(failed) or equivalence["id"])
