"""Synthetic fixtures for editor 2.3.0 generation contracts over Tyr's synthetic-pio-like snapshot.

Written by Tyr: wire documents, 2.3.0 semantic contexts, review decisions and contracts, plus refused variants.
No product file and no interpreter output. `--check` fails when a generated file is out of date. Expected results
live in oracle.json, written separately from RULES.md and these files.
"""
import copy, hashlib, json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R/"backend"))
import interpretation_closure as cl, interpretation_intake as ii

OUT = R/"fixtures/solution-intake/generation-contract-2.3.0"
SET = R/"fixtures/solution-intake/synthetic-1.1.0/synthetic-pio-like"
SET_REL = "../synthetic-1.1.0/synthetic-pio-like"
OLD_SET_REL = "../mimir-1.0.0/valid/pio-like"
AT = "2026-12-18T10:00:00Z"
EQ = "syn-pio-line1"
URN = "urn:tyr:concept:syn-pio."
EVIDENCE = [{"artifactId": "synthetic-pio-like-manual", "locator": {"kind": "text-line", "line": 1}}]


def dump(v): return json.dumps(v, indent=2, ensure_ascii=False) + "\n"
def raw(doc): return dump(doc).encode("utf-8")
def sha(b): return hashlib.sha256(b).hexdigest()
def wpin(doc): return {"kind": doc["kind"], "id": doc["id"], "version": doc["version"], "sha256": sha(raw(doc))}
def ref(doc): return {k: doc[k] for k in ("kind", "id", "version", "digest")}
def stamp(doc): doc.pop("digest", None); doc["digest"] = ii.digest(doc); return doc


def snapshot_docs(): return {k: ii.load(SET/f"{k}.json") for k in ("interpretation-snapshot", "source-bundle", "interpretation-profile")}


# ---- wire ----
def leaf(mid, vt, unit, role, rng=None):
    return {"memberId": mid, "name": mid, "semanticId": URN + mid, "description": f"Synthetic Line1 {mid}.", "valueType": vt, "unit": unit, "role": role, "range": rng}


KNOWN = lambda c: {"status": "known", "code": c}
SEMANTIC = {"kind": "semantic-definition", "schemaVersion": "2.12.0", "id": "syn-pio-line1-model", "version": "1.0.0", "members": [
    leaf("temp", "Double", KNOWN("Cel"), "measurement", {"low": "-50", "high": "250"}), leaf("speed", "Double", KNOWN("rpm"), "measurement"),
    leaf("mode", "Int32", KNOWN("1"), "status", {"low": "0", "high": "1"}), leaf("reset", "Int32", KNOWN("1"), "status", {"low": "0", "high": "1"})]}
TARGET = {"kind": "target-instance", "schemaVersion": "2.0.0", "id": EQ, "version": "1.0.0", "equipmentInstanceId": EQ,
          "label": "Synthetic Line1 (generation contract fixture)", "semanticDefinitionRef": {"id": SEMANTIC["id"], "version": "1.0.0"}, "evidenceRefs": EVIDENCE}


def source(sid, tag, vt, unit, stage="raw", eq=EQ):
    return {"kind": "source-definition", "schemaVersion": "2.7.0", "id": sid, "version": "1.0.0", "sourceKind": "solution-tag", "accessMode": "read",
            "equipmentInstanceId": eq, "connectionProfileRef": None, "accessProfileRef": "solution-tag-v1", "status": "ready",
            "rawAddressText": "solution-tag:" + tag, "addressRadix": None,
            "access": {"kind": "solution-tag", "solutionInstanceRef": "syn-pio-1", "solutionName": "synthetic-pio-like", "solutionVersion": "1", "tagPath": tag},
            "rawRepresentation": {"mode": "typed", "valueType": vt}, "inputStage": stage, "unit": unit, "evidenceRefs": EVIDENCE, "viewOf": None}


def plc_source(sid, eq, unit):
    """A 2.2.0 PLC register source (no sourceKind): the shape a graph or mapping may read but this version refuses."""
    return {"kind": "source-definition", "schemaVersion": "2.2.0", "id": sid, "version": "1.0.0", "equipmentInstanceId": eq, "connectionProfileRef": "syn-melsec",
            "accessProfileRef": "melsec-device-v1", "status": "ready", "rawAddressText": "D1000", "addressRadix": 10,
            "access": {"kind": "device-register", "deviceArea": "D", "addressIndex": 1000, "addressUnit": "word16", "wordCount": 1, "bitOffset": None},
            "rawRepresentation": {"mode": "bytes", "valueType": "UInt16", "byteOrder": "little", "wordOrder": "low-first"}, "inputStage": "raw",
            "unit": unit, "evidenceRefs": EVIDENCE, "viewOf": None}


SOURCES = {
    "temp": source("syn-l1-temp", "Line1.Temp", "Double", KNOWN("Cel"), stage="already-engineered"),
    "speed": source("syn-l1-speed", "Line1.Motor1.Speed", "Double", KNOWN("rpm")),
    "mode": source("syn-l1-mode", "Line1.Mode", "Int32", KNOWN("1")),
    "reset": source("syn-l1-reset", "Line1.Reset", "Int32", KNOWN("1")),
    "temp-line2": source("syn-l2-temp", "Line2.Temp", "Double", KNOWN("Cel"), stage="already-engineered"),
    "temp-raw-stage": source("syn-l1-temp-raw-stage", "Line1.Temp", "Double", KNOWN("Cel"), stage="raw"),
    "temp-other-equipment": source("syn-l1-temp-eq2", "Line1.Temp", "Double", KNOWN("Cel"), stage="already-engineered", eq="syn-pio-line2"),
}
TEMPORAL = {"timestampBasis": "source", "maxAgeMs": 5000, "maxSkewMs": 0, "uncertainInput": "reject", "missingInput": "reject", "badInput": "propagate", "assembly": "latest"}


def mapping(mid, src, member, transform=(), temporal=True):
    m = {"mappingId": mid, "valueRef": {"kind": "source", "sourceRef": {"id": src["id"], "version": "1.0.0"}},
         "memberPath": [{"kind": "member", "memberId": member}], "transform": list(transform), "outputUnit": src["unit"],
         "invalidValuePolicy": "bad-quality", "evidenceRefs": EVIDENCE}
    if temporal: m["temporalPolicy"] = TEMPORAL
    return m


MAPPING_SET = {"kind": "mapping-set", "schemaVersion": "2.12.0", "id": "syn-pio-line1-mapping", "version": "1.0.0", "equipmentInstanceId": EQ,
               "targetInstanceRef": {"id": EQ, "version": "1.0.0"}, "mappings": [
    mapping("temp", SOURCES["temp"], "temp"), mapping("speed", SOURCES["speed"], "speed", temporal=False),
    mapping("mode", SOURCES["mode"], "mode"), mapping("reset", SOURCES["reset"], "reset"),
    mapping("temp-line2", SOURCES["temp-line2"], "temp"), mapping("temp-raw-stage", SOURCES["temp-raw-stage"], "temp"),
    mapping("temp-scaled-again", SOURCES["temp"], "temp", transform=[{"op": "linear", "factor": "0.1", "offset": "0"}]),
    mapping("temp-other-equipment", SOURCES["temp-other-equipment"], "temp")]}
PLC = plc_source("syn-l1-temp-plc", EQ, KNOWN("Cel"))
WIRE = {"semantic.json": SEMANTIC, "target.json": TARGET, "mapping-set.json": MAPPING_SET, **{f"source-{k}.json": v for k, v in SOURCES.items()}, "source-plc.json": PLC}


# ---- semantic contexts (2.3.0) ----
def yes(reason): return {"status": "confirmed", "evidenceBasis": "declared-by-reviewer", "reviewer": "synthetic-reviewer-a", "reason": reason, "decidedAt": AT, "evidenceRefs": ["synthetic line notes"]}
def no(): return {"status": "unknown", "reason": "not reviewed"}
def txt(t, c): return {"text": t, "confirmation": c} if t else {"confirmation": c}
def val(v, c): return {"value": v, "confirmation": c}


def context(member, definition, codes=(), identity="One synthetic line.", observation="instantaneous"):
    status = bool(codes)
    body = {"semanticDefinition": wpin(SEMANTIC), "memberPath": [{"kind": "member", "memberId": member}], "previousContextRef": None,
            "businessDefinition": txt(definition, yes("synthetic line notes")), "identityBasis": txt(identity, yes("one model per line") if identity else no()),
            "workScope": val("unscoped", yes("not tied to work")), "observation": val("not-applicable" if status else observation, yes("as read")),
            "period": txt(None, no()), "quantityCategory": val("not-a-quantity", yes("not a count")),
            "validity": {"absent": val("error", yes("missing is an error")), "undefinedCode": val("unknown-state" if status else "not-applicable", yes("as stated"))},
            "codeDictionary": {"entries": [{"code": c, "meaning": mn} for c, mn in codes], "confirmation": yes("synthetic code table")}}
    return stamp({"kind": "semantic-context", "contractVersion": "2.3.0", "id": f"synthetic/gc23/context-{member}", "version": "1.0.0", "body": body})


CONTEXTS = {"temp": context("temp", "Temperature of Line1 as the product reports it, already scaled."),
            "speed": context("speed", "Speed of Line1 motor 1."),
            "mode": context("mode", "Operating mode of Line1.", codes=[(0, "AUTO"), (1, "MANUAL")]),
            "reset": context("reset", "Reset request of Line1's counter.", codes=[(0, "IDLE"), (1, "RESET")], identity=None)}


# ---- review decisions over the synthetic-pio-like snapshot ----
def decisions(snapshot):
    specs = [("temp-facts", "n.p-l1-temp", "Line1.Temp is read as Double in Cel; the product already applies the 0.1 scale, so the mapping adds none."),
             ("temp-fit", "n.p-l1-temp", "The product's Line1.Temp is the line temperature the context describes."),
             ("speed-facts", "n.p-m1-speed", "Speed is read as Double; the template says rpm and the override says 1/min, which name the same unit; rpm is declared."),
             ("speed-fit", "n.p-m1-speed", "Line1.Motor1.Speed is the motor speed the context describes."),
             ("mode-facts", "n.p-mode", "Line1.Mode is read as Int32 code without unit conversion."),
             ("mode-fit", "n.p-mode", "Line1.Mode is the operating mode the context describes."),
             ("mode-script", "n.p-mode-script", "The on-change script only writes Line1.Reset; it does not compute Line1.Mode."),
             ("reset-facts", "n.p-reset", "Line1.Reset is read as Int32 code without unit conversion."),
             ("reset-fit", "n.p-reset", "Line1.Reset is the reset request the context describes.")]
    out, previous = {}, None
    for i, (name, node, reason) in enumerate(specs):
        d = stamp({"kind": "review-decision", "contractVersion": "2.0.0", "id": f"synthetic/gc23/decision-{name}", "version": "1.0.0",
                   "body": {"snapshotRef": ref(snapshot), "target": {"type": "node", "id": node}, "decision": "confirm", "evidenceBasis": "declared-by-reviewer",
                            "reviewer": "synthetic-reviewer-a", "reason": reason, "decidedAt": f"2026-12-18T10:00:{i:02d}Z", "previousDecisionDigest": previous, "evidenceRefs": ["synthetic line notes"]}})
        out[name] = d; previous = d["digest"]
    return out


# ---- contracts ----
def contract(name, endpoint, member, mapping_id, source_key, facts, accounts, contained, inbound, policies, fit, loss, docs, ds):
    s, b, p = docs["interpretation-snapshot"], docs["source-bundle"], docs["interpretation-profile"]
    node = next(n for n in s["body"]["nativeNodes"] if n["nodeId"] == endpoint)
    c = cl.closure(s, endpoint, p["body"]["limits"]["maxReferenceDepth"])
    body = {"snapshotRef": ref(s), "bundleRef": ref(b), "profileRef": ref(p), "semanticContextRef": dict(ref(CONTEXTS[member]), contractVersion="2.3.0"),
            "endpoint": {"nativeNodeId": endpoint, "nodeKey": {"namespace": node["namespace"], "nativeId": node["nativeId"]}},
            "closure": {"nodeIds": c["nodeIds"], "edgeIds": c["edgeIds"], "digest": ii.closure_digest(s["digest"], endpoint, c["nodeIds"], c["edgeIds"])},
            "captureScope": s["body"]["coverage"]["capture"], "exclusions": ii.exclusions(s, c, endpoint),
            "assembly": {"shape": "mapping", "sourceDefinition": wpin(SOURCES[source_key]), "semanticDefinition": wpin(SEMANTIC), "targetInstance": wpin(TARGET),
                         "mappingSet": wpin(MAPPING_SET), "mappingId": mapping_id, "memberPath": [{"kind": "member", "memberId": member}]},
            "valueFacts": facts, "nodeAccounts": accounts, "containedNodes": contained, "inboundWrites": inbound, "policies": policies,
            "businessFit": fit, "interpretationLoss": loss, "virtualEquivalence": "not-run"}
    return stamp({"kind": "generation-contract", "contractVersion": "2.3.0", "id": f"synthetic/gc23/contract-{name}", "version": "1.0.0", "body": body})


def fact(field, wire_value, considered, basis): return {"field": field, "wireValue": wire_value, "claimsConsidered": considered, "basis": basis}
def by(d): return {"decisionRef": ref(d)}
def acct(n, a, why): return {"nodeId": n, "account": a, "reason": why}
def pol(status, x): return {"status": "referenced", "field": x} if status == "referenced" else {"status": status, "reason": x}


FULL_POLICIES = {"selection": pol("not-applicable", "one source, no record"), "condition": pol("not-applicable", "no condition"),
                 "time": pol("referenced", "temporalPolicy"), "error": pol("referenced", "invalidValuePolicy"), "quality": pol("referenced", "temporalPolicy")}
NO_TIME = dict(FULL_POLICIES, time=pol("unknown", "the mapping states no temporal policy"), quality=pol("unknown", "the mapping states no temporal policy"))


def valid(docs, ds):
    T = ii.jcs([])
    temp = contract("temp", "n.p-l1-temp", "temp", "temp", "temp",
                    [fact("valueType", "Double", [], by(ds["temp-facts"])), fact("unit", "Cel", [], by(ds["temp-facts"])),
                     fact("transform", T, ["c.p-l1-temp-scale"], by(ds["temp-facts"]))],
                    [acct("n.p-l1-raw", "computed-by-product", "the product scales the raw register"), acct("n.p-plc1", "computed-by-product", "the product reads the PLC")],
                    [], [], FULL_POLICIES, {"status": "confirmed", "decisionRef": ref(ds["temp-fit"])}, "none", docs, ds)
    speed = contract("speed", "n.p-m1-speed", "speed", "speed", "speed",
                     [fact("valueType", "Double", [], by(ds["speed-facts"])), fact("unit", "rpm", ["c.p-m1-override", "c.p-tpl-unit"], by(ds["speed-facts"])),
                      fact("transform", T, [], by(ds["speed-facts"]))],
                     [acct("n.p-deadband", "not-represented", "the mapping has no deadband"), acct("n.p-m1-override", "claim-considered", "unit override"),
                      acct("n.p-m1-raw", "computed-by-product", "the product reads the raw value"), acct("n.p-plc1", "computed-by-product", "the product reads the PLC"),
                      acct("n.p-tpl", "claim-considered", "template unit")],
                     [], [], NO_TIME, {"status": "confirmed", "decisionRef": ref(ds["speed-fit"])}, "lossy", docs, ds)
    mode = contract("mode", "n.p-mode", "mode", "mode", "mode",
                    [fact("valueType", "Int32", [], by(ds["mode-facts"])), fact("unit", "1", [], by(ds["mode-facts"])), fact("transform", T, [], by(ds["mode-facts"]))],
                    [], [{"nodeId": "n.p-mode-script", "involvement": "not-in-value", "decisionRef": ref(ds["mode-script"])}], [],
                    FULL_POLICIES, {"status": "confirmed", "decisionRef": ref(ds["mode-fit"])}, "none", docs, ds)
    reset = contract("reset", "n.p-reset", "reset", "reset", "reset",
                     [fact("valueType", "Int32", [], by(ds["reset-facts"])), fact("unit", "1", [], by(ds["reset-facts"])), fact("transform", T, [], by(ds["reset-facts"]))],
                     [acct("n.p-reset-script", "computed-by-product", "the product runs the script")], [], ["e.p-mode-script-write"],
                     FULL_POLICIES, {"status": "unknown"}, "unknown", docs, ds)
    return {"temp": temp, "speed": speed, "mode": mode, "reset": reset}


def variants(v, docs, ds):
    out = []

    def var(name, base, change, restamp=True, **extra):
        d = copy.deepcopy(v[base]); old = d.pop("digest"); change(d["body"])
        out.append((name, base, stamp(d) if restamp else dict(d, digest=old), extra))

    def whole(name, base, change, **extra):
        d = copy.deepcopy(v[base]); d.pop("digest"); change(d); out.append((name, base, stamp(d), extra))

    def put(*path_value):
        *path, value = path_value
        def f(b):
            t = b
            for k in path[:-1]: t = t[k]
            t[path[-1]] = value
        return f

    def facts(i, **kw):
        def f(b): b["valueFacts"][i].update(kw)
        return f

    whole("version-2-2-0", "temp", lambda d: d.update(contractVersion="2.2.0"))
    var("digest-not-restamped", "temp", put("interpretationLoss", "unknown"), restamp=False)
    var("virtual-equivalence-claimed", "temp", put("virtualEquivalence", "passed"))
    var("snapshot-1-0-0", "temp", lambda b: None, set=OLD_SET_REL)
    var("snapshot-ref-wrong", "temp", put("snapshotRef", dict(v["temp"]["body"]["snapshotRef"], digest="0" * 64)))
    var("context-ref-wrong", "temp", put("semanticContextRef", dict(v["temp"]["body"]["semanticContextRef"], digest="1" * 64)))
    var("context-of-another-member", "temp", put("semanticContextRef", dict(ref(CONTEXTS["speed"]), contractVersion="2.3.0")), context="speed")
    var("node-key-wrong", "temp", put("endpoint", "nodeKey", "nativeId", "Line2.Temp"))
    var("closure-short", "speed", lambda b: b["closure"]["nodeIds"].remove("n.p-deadband"))
    var("capture-raised", "temp", put("captureScope", "declared-complete"))
    var("exclusions-dropped", "temp", put("exclusions", []))
    var("source-bytes-changed", "temp", put("assembly", "sourceDefinition", "sha256", "2" * 64))
    var("mapping-missing", "temp", put("assembly", "mappingId", "humidity"))
    var("other-line-same-name", "temp", lambda b: b["assembly"].update(mappingId="temp-line2", sourceDefinition=wpin(SOURCES["temp-line2"])))
    var("source-plc-register", "temp", lambda b: b["assembly"].update(sourceDefinition=wpin(PLC)))
    var("other-equipment", "temp", lambda b: b["assembly"].update(mappingId="temp-other-equipment", sourceDefinition=wpin(SOURCES["temp-other-equipment"])))
    var("value-fact-missing", "temp", lambda b: b["valueFacts"].pop(2))
    var("value-fact-wire-mismatch", "temp", facts(1, wireValue="K"))
    var("claims-unaccounted", "speed", facts(1, claimsConsidered=["c.p-tpl-unit"]))
    var("conflicting-claims-as-basis", "speed", facts(1, basis={"claimIds": ["c.p-tpl-unit"]}))
    var("scale-claim-as-basis", "temp", facts(2, basis={"claimIds": ["c.p-l1-temp-scale"]}))
    var("decision-about-another-node", "temp", facts(0, basis=by(ds["speed-facts"])))
    var("scale-applied-twice-raw-stage", "temp", lambda b: b["assembly"].update(mappingId="temp-raw-stage", sourceDefinition=wpin(SOURCES["temp-raw-stage"])))
    var("scale-applied-twice-transform", "temp", lambda b: (b["assembly"].update(mappingId="temp-scaled-again"),
                                                              b["valueFacts"][2].update(wireValue=ii.jcs([{"op": "linear", "factor": "0.1", "offset": "0"}]))))
    var("node-account-missing", "speed", lambda b: b["nodeAccounts"].pop(0))
    var("node-account-claim-invented", "speed", lambda b: b["nodeAccounts"][0].update(account="claim-considered"))
    var("contained-not-listed", "mode", put("containedNodes", []))
    var("contained-without-decision", "mode", lambda b: b["containedNodes"][0].pop("decisionRef"))
    var("contained-decision-about-endpoint", "mode", lambda b: b["containedNodes"][0].update(decisionRef=ref(ds["mode-facts"])))
    var("inbound-write-not-listed", "reset", put("inboundWrites", []))
    var("selection-referenced", "temp", put("policies", "selection", pol("referenced", "temporalPolicy")))
    var("condition-unknown", "temp", put("policies", "condition", pol("unknown", "not reviewed")))
    var("time-referenced-wrong-field", "temp", put("policies", "time", pol("referenced", "invalidValuePolicy")))
    var("time-referenced-but-absent", "speed", put("policies", "time", pol("referenced", "temporalPolicy")))
    var("fit-confirmed-without-decision", "temp", put("businessFit", {"status": "confirmed"}))
    var("fit-confirmed-over-unknown-context", "reset", put("businessFit", {"status": "confirmed", "decisionRef": ref(ds["reset-fit"])}))
    var("loss-none-over-lossy", "speed", put("interpretationLoss", "none"))
    var("loss-none-over-write", "reset", put("interpretationLoss", "none"))
    var("contained-in-value", "mode", lambda b: (b["containedNodes"][0].update(involvement="in-value"), b.update(interpretationLoss="unknown")), expect_valid=True)
    return out


def files():
    docs = snapshot_docs(); ds = decisions(docs["interpretation-snapshot"]); v = valid(docs, ds); out = {}
    for name, doc in WIRE.items(): out[f"wire/{name}"] = raw(doc)
    out["wire/manifest.json"] = raw([{"file": n, "kind": d["kind"], "id": d["id"], "version": d["version"]} for n, d in WIRE.items()])
    for name, doc in CONTEXTS.items(): out[f"contexts/{name}.json"] = raw(doc)
    out["decisions.json"] = raw([ds[k] for k in ds])
    cases = []
    for name, doc in v.items():
        out[f"valid/{name}.json"] = raw(doc)
        cases.append({"case": name, "contract": f"valid/{name}.json", "set": SET_REL, "context": f"contexts/{name}.json"})
    for name, base, doc, extra in variants(v, docs, ds):
        folder = "valid" if extra.get("expect_valid") else "refused"
        out[f"{folder}/{name}.json"] = raw(doc)
        cases.append({"case": name, "contract": f"{folder}/{name}.json", "set": extra.get("set", SET_REL), "context": f"contexts/{extra.get('context', base)}.json"})
    out["cases.json"] = raw({"note": "Synthetic editor 2.3.0 generation-contract cases. Every case uses decisions.json, wire/manifest.json and no earlier context. Expected results are in oracle.json.",
                             "cases": cases})
    return out


def main():
    check = "--check" in sys.argv; stale = []
    for rel, data in files().items():
        p = OUT/rel
        if check:
            if not p.is_file() or p.read_bytes() != data: stale.append(rel)
        else: p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    if stale: print("stale: " + ", ".join(stale)); sys.exit(1)
    print("ok")


if __name__ == "__main__":
    main()
