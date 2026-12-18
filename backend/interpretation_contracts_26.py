"""Editor 2.6.0: a generation contract whose value is one member of a wire record mapping 2.22.0.

The record and its template are pinned; the record is compiled with no row identity (scripts/record_mappings.compile,
the workspace's own compiler) and the generated documents and sources are not pinned on their own. The checker
classifies every generated mapping by the inputs its value depends on and compares that list with the contract's. Only
a member whose value reads common solution-tag inputs alone can pass, and it then gets the 2.4.0 checks with record
policies. A row field has no snapshot 1.1.0 basis (no result-set, column, key or row-selection node), so a member that
reads one is refused, and every passing contract carries two fixed blockers: which rows receive the common value and the
record object's business context are not checked here.
"""
import sys
from pathlib import Path
import interpretation_contracts_23 as c23
import interpretation_contracts_24 as c24
import interpretation_contracts_25 as c25
import interpretation_intake as ii
from interpretation_intake import Violation

R = Path(__file__).resolve().parents[1]
if str(R/"scripts") not in sys.path: sys.path.append(str(R/"scripts"))
import mapping_templates  # noqa: E402  (same repository: the template pin and model check the workspace uses)
import record_mappings  # noqa: E402  (same repository: the record compiler the workspace uses)

VERSION = "2.6.0"
RECORD_VERSION = "2.22.0"
KINDS = {"generation-contract"}
FIXED_BLOCKERS = ("record-selection-origin-unverified", "record-object-context-not-checked")
SELECTION_STATUSES = ("referenced", "unknown", "unsupported")


def _own(doc):
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") not in KINDS: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, doc["kind"])
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", f"{doc['kind']}:{doc['id']}")


def _key(r): return (r["id"], r["version"])


def _solution_tag(src):
    return (src.get("sourceKind"), (src.get("access") or {}).get("kind"), (src.get("rawRepresentation") or {}).get("mode")) == ("solution-tag", "solution-tag", "typed")


def value_sources(graphs, value_ref):
    """Sources a value reads, through any graph or node reference; no op is judged here (a sibling member's op must not
    decide this member's contract). A reference to a missing graph or node adds nothing."""
    found, seen, todo = set(), set(), [value_ref]
    while todo:
        r = todo.pop()
        if r["kind"] == "source": found.add(_key(r["sourceRef"])); continue
        if r["kind"] != "graph": continue
        k = (_key(r["graphRef"]), r["nodeId"])
        if k in seen: continue
        seen.add(k)
        g = graphs.get(k[0]); n = next((x for x in (g or {}).get("nodes", []) if x["nodeId"] == k[1]), None)
        for v in (n or {}).get("inputs", {}).values():
            todo.append({"kind": "graph", "graphRef": r["graphRef"], "nodeId": v["nodeId"]} if v["kind"] == "node" else v)
    return found


def member_accounts(record, generated, sources):
    """Every generated mapping, in mappingId order, with the class of the inputs its value depends on."""
    graphs = {_key(d): d for d in generated if d["kind"] == "value-graph"}
    mapping_set = next(d for d in generated if d["kind"] == "mapping-set")
    common = {_key(s) for s in record["commonSources"]}
    rows = {_key(s): s for k, s in sources.items() if k not in common}
    fields = {s["id"]: s["rawAddressText"].rsplit(".", 1)[-1] for s in rows.values()}  # compile writes valueKey.fieldId
    out = []
    for m in mapping_set["mappings"]:
        deps = value_sources(graphs, m["valueRef"])
        c = sorted(k[0] for k in deps if k in common); r = sorted(fields[k[0]] for k in deps if k in rows)
        if not deps: cls = "no-source"
        elif r and c: cls = "mixed"
        elif r: cls = "row"
        elif all(_solution_tag(sources[k]) for k in deps): cls = "common-solution-tag"
        else: cls = "common-other"
        out.append({"mappingId": m["mappingId"], "memberPath": m["memberPath"], "class": cls, "commonSources": c, "rowFields": r})
    return sorted(out, key=lambda x: x["mappingId"])


def check_generation_contract_26(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts=()):
    """One 2.6.0 generation contract (record-mapping shape). Refuses with one code; otherwise returns verdicts and blockers."""
    _own(contract); b = contract["body"]
    side = c24.snapshot_side(b, snapshot, bundle, profile, decisions)
    a = b["assembly"]
    record = c23.wire_document(a["recordMapping"], wire)
    template = c23.wire_document(a["template"], wire)
    model = c23.wire_document(a["semanticDefinition"], wire)
    if record["schemaVersion"] != RECORD_VERSION: raise Violation("editor.record-version-unsupported", record["schemaVersion"])
    if record["templateRef"] != mapping_templates.pin(template): raise Violation("editor.template-pin-mismatch", record["id"])
    if record["semanticDefinitionRef"] != {"id": model["id"], "version": model["version"]} or mapping_templates.clean(model) != template["model"]:
        raise Violation("editor.record-semantic-mismatch", model["id"])
    try: application = record_mappings.compile(record, template, None)
    except ValueError as e: raise Violation("editor.record-invalid", str(e)) from None
    c25._embedded(application["generated"])
    snapshots, _ = c25._embedded(application["sourceSnapshots"])

    r = b["semanticContextRef"]
    if not isinstance(context, dict) or [r[k] for k in ("kind", "contractVersion", "id", "version", "digest")] != [context.get(k) for k in ("kind", "contractVersion", "id", "version", "digest")]:
        raise Violation("pin.semantic-context-mismatch", r["id"])
    meaning = c23.check_semantic_context_23(context, wire, previous_contexts)
    cb = context["body"]
    if (cb["semanticDefinition"], cb["memberPath"]) != (a["semanticDefinition"], a["memberPath"]): raise Violation("pin.semantic-context-mismatch", "semanticDefinition/memberPath")
    side = side()

    generated = application["generated"]
    sources = {(k[1], k[2]): d for k, d in snapshots.items() if k[0] == "source-definition"}
    accounts = member_accounts(record, generated, sources)
    if a["memberAccounts"] != accounts: raise Violation("editor.record-members-mismatch", record["id"])
    own = next((x for x in accounts if x["mappingId"] == a["mappingId"]), None)
    if own is None: raise Violation("wire.mapping-missing", a["mappingId"])
    if own["class"] in ("row", "mixed"): raise Violation("editor.record-member-row-bound", own["rowFields"][0])
    if own["class"] != "common-solution-tag": raise Violation("editor.assembly-shape-unsupported", own["class"])

    by_kind = lambda kind: [d for d in generated if d["kind"] == kind]
    semantic, target, mapping_set = by_kind("semantic-definition")[0], by_kind("target-instance")[0], by_kind("mapping-set")[0]
    graphs = {_key(d): d for d in by_kind("value-graph")}
    m = next(x for x in mapping_set["mappings"] if x["mappingId"] == a["mappingId"])
    holders = {"selection": {"selection": record}, "condition": {}, "time": {"commonPolicy": record}, "quality": {"commonPolicy": record},
               "error": {"invalidValuePolicy": m, "rowErrorPolicy": record}}
    passed = sum(x["class"] == "common-solution-tag" for x in accounts)
    extra = {"record": {"declaration": "wire-consistent", "objectContext": "not-checked",
                        "members": {"commonSolutionTag": passed, "noSnapshotBasis": len(accounts) - passed}}}
    return c24.assess(b, side, snapshot, profile, decisions, meaning, semantic, target, mapping_set, graphs, sources, a["mappingId"], a["memberPath"],
                      exact_pins=False, direct=True, selection_statuses=SELECTION_STATUSES, policy_holders=holders,
                      pre_loss_blockers=FIXED_BLOCKERS, extra=extra)
