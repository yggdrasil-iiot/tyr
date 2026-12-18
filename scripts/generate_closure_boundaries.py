"""P4-F closure boundary fixtures: one synthetic 1.1.0 snapshot (closure-d) for the cases in
fixtures/solution-intake/closure-boundaries/RULES.md.

This script writes only the input documents and stamps their digests. The expected results are not written here:
oracle.json is written separately from RULES.md and the snapshot. Run with --check to verify the files on disk."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend")]
import interpretation_intake as ii

OUT = R/"fixtures/solution-intake/closure-boundaries/closure-d"
NS = "synthetic-closure-d"
ART = {"artifactId": "cfg", "sha256": "d" * 63 + "1"}
_line = [0]


def at():
    _line[0] += 1
    return {"artifactId": "cfg", "at": {"kind": "text-line", "line": _line[0]}}


def node(i, native, kind="tag", **extra): return {"nodeId": i, "namespace": NS, "nativeId": native, "kind": kind, "locator": at(), **extra}


def edge(i, owner, access, target=None, resolution="resolved", relation="reference", text=None):
    e = {"edgeId": i, "owner": {"nodeId": owner, "field": "source"}, "relation": relation, "access": access,
         "targetText": text or (target or "unknown"), "resolution": resolution, "basis": "synthetic"}
    if target and resolution == "resolved": e["targetNodeId"] = target
    return e


def claim(i, subject, status="asserted", claims=(), edges=(), field="address", value="M1"):
    c = {"claimId": i, "subject": {"nodeId": subject, "field": field}, "value": value, "evidenceBasis": "observed-in-artifact",
         "status": status, "locators": [at()]}
    deps = {**({"claimIds": list(claims)} if claims else {}), **({"edgeIds": list(edges)} if edges else {})}
    if deps: c["dependsOn"] = deps
    return c


def documents():
    _line[0] = 0
    nodes = [
        node("n.d-self", "Self"),
        node("n.d-wloop-a", "WLoop.A"), node("n.d-wloop-b", "WLoop.B"),
        node("n.d-wonly", "WOnly"), node("n.d-wonly-ok", "WOnlyOk"),
        node("n.d-wtarget", "WTarget"),
        node("n.d-ev-a", "Event.A"), node("n.d-ev-b", "Event.B"),
        node("n.d-upstream", "Upstream"), node("n.d-cyc-x", "Cycle.X"), node("n.d-cyc-y", "Cycle.Y"),
        node("n.d-dc0", "Cut.0"), node("n.d-dc1", "Cut.1"), node("n.d-dc2", "Cut.2"), node("n.d-dc3", "Cut.3"),
        node("n.d-lf-ok", "Leaf.Ok"), node("n.d-lf-partial", "Leaf.Partial"), node("n.d-lf-edge", "Leaf.Edge"),
        node("n.d-lf-loop", "Leaf.Loop"), node("n.d-lf-mixed", "Leaf.Mixed"), node("n.d-lf-unknown", "Leaf.Unknown"),
        node("n.d-src", "Source"), node("n.d-misc", "Misc"),
        node("n.d-plain", "Plain"),
        node("n.d-twin1", "Twin"), node("n.d-twin2", "Twin"),
    ]
    edges = [
        edge("e.self", "n.d-self", "read", "n.d-self"),
        edge("e.wloop-read", "n.d-wloop-a", "read", "n.d-wloop-b"),
        edge("e.wloop-write", "n.d-wloop-b", "write", "n.d-wloop-a"),
        edge("e.wonly", "n.d-wonly", "write", "n.d-wtarget"),
        edge("e.wonly-ok", "n.d-wonly-ok", "write", "n.d-wtarget"),
        edge("e.ev-ab", "n.d-ev-a", "event", "n.d-ev-b"),
        edge("e.ev-ba", "n.d-ev-b", "read", "n.d-ev-a"),
        edge("e.up-x", "n.d-upstream", "read", "n.d-cyc-x"),
        edge("e.x-y", "n.d-cyc-x", "read", "n.d-cyc-y"),
        edge("e.y-x", "n.d-cyc-y", "read", "n.d-cyc-x"),
        edge("e.dc01", "n.d-dc0", "read", "n.d-dc1"),
        edge("e.dc12", "n.d-dc1", "read", "n.d-dc2"),
        edge("e.dc23", "n.d-dc2", "read", "n.d-dc3"),
        edge("e.dc31", "n.d-dc3", "read", "n.d-dc1"),
        edge("e.misc-src", "n.d-misc", "read", "n.d-src"),
        edge("e.misc-gone", "n.d-misc", "read", resolution="missing", text="Gone"),
        edge("e.misc-guess", "n.d-misc", "unknown", "n.d-src"),
    ]
    claims = [
        claim("c.wloop-b", "n.d-wloop-b"),
        claim("c.wonly-ok", "n.d-wonly-ok"),
        claim("c.wtarget", "n.d-wtarget"),
        claim("c.src", "n.d-src"),
        claim("c.lf-ok-base", "n.d-src", field="scale", value="0.1"),
        claim("c.lf-ok", "n.d-lf-ok", claims=["c.lf-ok-base"], edges=["e.misc-src"]),
        claim("c.lf-partial-base", "n.d-src", status="partial", field="unit", value="degC"),
        claim("c.lf-partial", "n.d-lf-partial", claims=["c.lf-partial-base"]),
        claim("c.lf-edge", "n.d-lf-edge", edges=["e.misc-gone"]),
        claim("c.lf-loop-a", "n.d-lf-loop", claims=["c.lf-loop-b"]),
        claim("c.lf-loop-b", "n.d-lf-loop", claims=["c.lf-loop-a"], field="unit", value="degC"),
        claim("c.lf-mixed-good", "n.d-lf-mixed"),
        claim("c.lf-mixed-bad", "n.d-lf-mixed", claims=["c.lf-partial-base"], field="unit", value="degC"),
        claim("c.lf-unknown", "n.d-lf-unknown", edges=["e.misc-guess"]),
        claim("c.dc3", "n.d-dc3"),
        claim("c.plain", "n.d-plain"),
        claim("c.twin1", "n.d-twin1"), claim("c.twin2", "n.d-twin2"),
    ]
    unresolved = [
        {"issueId": "u.misc-gone", "code": "missing", "edgeId": "e.misc-gone", "reason": "the source is not in the export", "affectedNodeIds": ["n.d-misc"]},
        {"issueId": "u.misc-guess", "code": "behavior-unknown", "edgeId": "e.misc-guess", "reason": "the access kind is not stated", "affectedNodeIds": ["n.d-misc"]},
        {"issueId": "u.skipped", "code": "missing", "reason": "a second configuration file was named but not handed over",
         "affectedNodeIds": [], "locator": at()},
    ]
    bundle = {"kind": "source-bundle", "contractVersion": "1.1.0", "id": "synthetic/closure-d/bundle", "version": "1.0.0",
              "body": {"origin": "synthetic", "captureScope": "unknown",
                       "artifacts": [{"artifactId": "cfg", "path": "artifacts/config.txt", "sha256": ART["sha256"], "sizeBytes": 1,
                                      "role": "configuration", "obtained": {"at": "2026-12-18T00:00:00Z", "method": "handed-over"}},
                                     {"artifactId": "cfg2", "path": "artifacts/config-2.txt", "sha256": "d" * 63 + "2", "sizeBytes": 1,
                                      "role": "configuration", "obtained": {"at": "2026-12-18T00:00:00Z", "method": "handed-over"}}],
                       "productClaims": [{"subject": "product", "value": "synthetic-closure-d", "basis": "stated-by-provider"}]}}
    profile = {"kind": "interpretation-profile", "contractVersion": "1.1.0", "id": "synthetic/closure-d/profile", "version": "1.0.0",
               "body": {"interpreter": {"name": "synthetic-closure-interpreter", "version": "0.1.0", "implementationDigest": "e" * 64},
                        "supports": [{"product": "synthetic-closure-d", "versions": ["1"], "inputFormats": ["synthetic"]}],
                        "unknownVersionPolicy": "reject", "rules": [],
                        "limits": {"maxArtifacts": 10, "maxTotalBytes": 1048576, "maxReferenceDepth": 3, "maxNodes": 1000},
                        "knownGaps": ["synthetic closure fixture written by Tyr; no artifact bytes are shipped and no interpreter ran"]}}
    bundle["digest"] = ii.digest(bundle); profile["digest"] = ii.digest(profile)
    ref = lambda d: {"kind": d["kind"], "id": d["id"], "version": d["version"], "digest": d["digest"]}
    snapshot = {"kind": "interpretation-snapshot", "contractVersion": "1.1.0", "id": "synthetic/closure-d/snapshot", "version": "1.0.0",
                "body": {"bundleRef": ref(bundle), "profileRef": ref(profile), "inputManifest": [ART], "context": [],
                         "nativeNodes": nodes, "referenceEdges": edges, "claims": claims, "unresolved": unresolved,
                         "coverage": {"capture": "unknown", "artifactsRead": 1, "artifactsSkipped": 1}, "diagnostics": []}}
    snapshot["digest"] = ii.digest(snapshot)
    return {"source-bundle.json": bundle, "interpretation-profile.json": profile, "interpretation-snapshot.json": snapshot}


def render(doc): return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main(check=False):
    docs = documents(); bad = []
    for name, doc in docs.items():
        path = OUT/name
        if check:
            if not path.exists() or path.read_bytes() != render(doc): bad.append(name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(render(doc))
    ii.check_pinned(docs["interpretation-snapshot.json"], docs["source-bundle.json"], docs["interpretation-profile.json"])
    if bad: sys.exit("stale: " + ", ".join(bad))
    print("closure-d " + ("up to date" if check else "written"))


if __name__ == "__main__":
    main("--check" in sys.argv[1:])
