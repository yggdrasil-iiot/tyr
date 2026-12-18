"""Editor contract 2.5.0: a generation contract whose value is the output of a mapping template application.

The generated documents are not pinned on their own: they are read from the pinned application and must equal what
the pinned template produces for it (scripts/mapping_templates.materialize, the same function the workspace uses).
An embedded document's bytes are its saved form (indent 2, UTF-8, LF, final newline); a 2.3.0 semantic context pins
the generated semantic definition by those bytes. From the mapping on, the checks are the 2.4.0 ones, with the
application's documents as a pool the value draws from and a mapping that may read one source directly.
The template and application revision chains are not checked here: whether this is the latest revision is unknown.
"""
import hashlib, json, sys
from pathlib import Path
import interpretation_contracts_23 as c23
import interpretation_contracts_24 as c24
import interpretation_intake as ii
from interpretation_intake import Violation

R = Path(__file__).resolve().parents[1]
if str(R/"scripts") not in sys.path: sys.path.append(str(R/"scripts"))
import mapping_templates  # noqa: E402  (same repository: the materialization the workspace runs)

VERSION = "2.5.0"
KINDS = {"generation-contract"}


def _own(doc):
    if not isinstance(doc, dict): raise Violation("contract.not-an-object")
    if doc.get("kind") not in KINDS: raise Violation("contract.kind-unknown", str(doc.get("kind")))
    if doc.get("contractVersion") != VERSION: raise Violation("contract.version-unsupported", str(doc.get("contractVersion")))
    ii.jcs(doc); ii._schema(doc, doc["kind"])
    if ii.digest(doc) != doc["digest"]: raise Violation("digest.mismatch", f"{doc['kind']}:{doc['id']}")


def text(doc):
    """The saved form of an embedded document."""
    return (json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _embedded(docs):
    """Check each embedded document against the wire schema of its own schemaVersion; return them keyed and as bytes."""
    keyed, wire = {}, {}
    for d in docs:
        if not isinstance(d, dict) or not all(isinstance(d.get(k), str) for k in ("kind", "id", "version")): raise Violation("wire.schema", "embedded document")
        k = (d["kind"], d["id"], d["version"])
        if k in keyed: raise Violation("editor.template-embedded-duplicate", ":".join(k))
        wire[k] = text(d)
        c23.wire_document({"kind": k[0], "id": k[1], "version": k[2], "sha256": hashlib.sha256(wire[k]).hexdigest()}, wire)
        keyed[k] = d
    return keyed, wire


def check_generation_contract_25(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts=()):
    """One 2.5.0 generation contract (template-application shape). Refuses with one code; otherwise returns verdicts and blockers."""
    _own(contract); b = contract["body"]
    side = c24.snapshot_side(b, snapshot, bundle, profile, decisions)
    a = b["assembly"]
    template = c23.wire_document(a["template"], wire)
    application = c23.wire_document(a["application"], wire)
    if application["templateRef"] != mapping_templates.pin(template): raise Violation("editor.template-pin-mismatch", application["id"])
    try: produced = mapping_templates.materialize(template, application)
    except ValueError as e: raise Violation("editor.template-invalid", str(e)) from None
    if application["generated"] != produced: raise Violation("editor.template-materialization-drift", application["id"])
    generated, generated_wire = _embedded(application["generated"])
    snapshots, _ = _embedded(application["sourceSnapshots"])

    r = b["semanticContextRef"]
    if not isinstance(context, dict) or [r[k] for k in ("kind", "contractVersion", "id", "version", "digest")] != [context.get(k) for k in ("kind", "contractVersion", "id", "version", "digest")]:
        raise Violation("pin.semantic-context-mismatch", r["id"])
    meaning = c23.check_semantic_context_23(context, generated_wire, previous_contexts)
    side = side()

    by_kind = lambda kind: [d for d in application["generated"] if d["kind"] == kind]
    semantic, target, mapping_set = by_kind("semantic-definition")[0], by_kind("target-instance")[0], by_kind("mapping-set")[0]
    cb = context["body"]
    if (cb["semanticDefinition"]["id"], cb["semanticDefinition"]["version"]) != (semantic["id"], semantic["version"]) or a["memberPath"] != cb["memberPath"]:
        raise Violation("pin.semantic-context-mismatch", "semanticDefinition/memberPath")
    graphs = {(d["id"], d["version"]): d for d in by_kind("value-graph")}
    sources = {(k[1], k[2]): d for k, d in snapshots.items() if k[0] == "source-definition"}
    if len({mapping_set["equipmentInstanceId"], application["equipmentInstanceId"]}) != 1: raise Violation("wire.equipment-mismatch", application["id"])
    return c24.assess(b, side, snapshot, profile, decisions, meaning, semantic, target, mapping_set, graphs, sources, a["mappingId"], a["memberPath"],
                      exact_pins=False, direct=True)
