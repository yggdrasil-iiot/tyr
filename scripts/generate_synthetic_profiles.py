"""P4-F stage A synthetic scenario sets: two 1.1.0 snapshots written by Tyr, synthetic-pio-like and synthetic-kepware-like
(rules: fixtures/solution-intake/synthetic-1.1.0/RULES.md).

They are virtual profiles, not the export format of any product, and no interpreter produced them: no artifact bytes are
shipped. This script writes only the input documents and stamps their digests. The expected results are not written here:
oracle.json is written separately from RULES.md and the snapshots. Run with --check to verify the files on disk."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend")]
import interpretation_intake as ii

OUT = R/"fixtures/solution-intake/synthetic-1.1.0"


class Set:
    def __init__(self, name, ns, capture, depth, artifacts, skipped):
        self.name, self.ns, self.capture, self.depth, self.artifacts, self.skipped = name, ns, capture, depth, artifacts, skipped
        self.nodes, self.edges, self.claims, self.unresolved, self.line = [], [], [], [], 0

    def at(self):
        self.line += 1
        return {"artifactId": self.artifacts[0][0], "at": {"kind": "text-line", "line": self.line}}

    def node(self, i, native, kind="tag", state=None, kinds=None, opaque=False):
        n = {"nodeId": i, "namespace": self.ns, "nativeId": native, "kind": kind, "locator": self.at()}
        if opaque: n["payload"] = self.at()
        if state: n["state"] = state
        if kinds: n["stateKinds"] = kinds
        if state in ("stateless", "stateful"):
            n["stateClaimId"] = "c." + i[2:] + "-state"; self.claim(n["stateClaimId"], i, "state", state)
        self.nodes.append(n)

    def edge(self, i, owner, relation, access, target=None, resolution="resolved", text=None, field="source", candidates=None):
        e = {"edgeId": i, "owner": {"nodeId": owner, "field": field}, "relation": relation, "targetText": text or target,
             "resolution": resolution, "basis": "synthetic"}
        if relation != "contains": e["access"] = access
        if resolution == "resolved": e["targetNodeId"] = target
        if candidates: e["candidates"] = list(candidates)
        self.edges.append(e)

    def claim(self, i, subject, field, value, status="asserted", claims=(), edges=()):
        c = {"claimId": i, "subject": {"nodeId": subject, "field": field}, "value": value, "evidenceBasis": "observed-in-artifact",
             "status": status, "locators": [self.at()]}
        deps = {**({"claimIds": list(claims)} if claims else {}), **({"edgeIds": list(edges)} if edges else {})}
        if deps: c["dependsOn"] = deps
        self.claims.append(c)

    def issue(self, i, code, reason, node=None, edge=None, affected=(), locator=False):
        u = {"issueId": i, "code": code, "reason": reason, "affectedNodeIds": list(affected)}
        if node: u["nodeId"] = node
        if edge: u["edgeId"] = edge
        if locator: u["locator"] = self.at()
        self.unresolved.append(u)

    def documents(self):
        base = "synthetic/" + self.name
        arts = [{"artifactId": a, "path": f"artifacts/{a}.txt", "sha256": h, "sizeBytes": 1, "role": "configuration",
                 "obtained": {"at": "2026-12-18T00:00:00Z", "method": "handed-over"}} for a, h in self.artifacts]
        bundle = {"kind": "source-bundle", "contractVersion": "1.1.0", "id": base + "/bundle", "version": "1.0.0",
                  "body": {"origin": "synthetic", "captureScope": self.capture, "artifacts": arts,
                           "productClaims": [{"subject": "product", "value": self.name, "basis": "stated-by-provider"}]}}
        profile = {"kind": "interpretation-profile", "contractVersion": "1.1.0", "id": base + "/profile", "version": "1.0.0",
                   "body": {"interpreter": {"name": "tyr-synthetic-fixture", "version": "0.1.0", "implementationDigest": "e" * 64},
                            "supports": [{"product": self.name, "versions": ["1"], "inputFormats": ["synthetic"]}],
                            "unknownVersionPolicy": "reject", "rules": [],
                            "limits": {"maxArtifacts": 10, "maxTotalBytes": 1048576, "maxReferenceDepth": self.depth, "maxNodes": 1000},
                            "knownGaps": ["virtual profile written by Tyr as a test fixture; not the export format of any product; "
                                          "no artifact bytes are shipped and no interpreter ran"]}}
        bundle["digest"] = ii.digest(bundle); profile["digest"] = ii.digest(profile)
        ref = lambda d: {k: d[k] for k in ("kind", "id", "version", "digest")}
        read = len(self.artifacts) - self.skipped
        snapshot = {"kind": "interpretation-snapshot", "contractVersion": "1.1.0", "id": base + "/snapshot", "version": "1.0.0",
                    "body": {"bundleRef": ref(bundle), "profileRef": ref(profile),
                             "inputManifest": [{"artifactId": a, "sha256": h} for a, h in self.artifacts[:read]], "context": [],
                             "nativeNodes": self.nodes, "referenceEdges": self.edges, "claims": self.claims, "unresolved": self.unresolved,
                             "coverage": {"capture": self.capture, "artifactsRead": read, "artifactsSkipped": self.skipped}, "diagnostics": []}}
        snapshot["digest"] = ii.digest(snapshot)
        return {"source-bundle.json": bundle, "interpretation-profile.json": profile, "interpretation-snapshot.json": snapshot}


def pio():
    s = Set("synthetic-pio-like", "synthetic-pio-like", "partial", 4, [("cfg", "a" * 63 + "1"), ("ext", "a" * 63 + "2")], 1)
    s.node("n.p-plc1", "PLC1", "connection"); s.claim("c.p-plc1-address", "n.p-plc1", "address", "192.0.2.10")
    s.node("n.p-line1", "Line1", "group"); s.node("n.p-line2", "Line2", "group")
    s.edge("e.p-line1-has-temp", "n.p-line1", "contains", None, "n.p-l1-temp")
    s.edge("e.p-line2-has-temp", "n.p-line2", "contains", None, "n.p-l2-temp")
    # SI01, SI09: a scaled point from a raw register; no unit claim anywhere
    s.node("n.p-l1-raw", "Line1.TempRaw"); s.edge("e.p-l1-raw-plc", "n.p-l1-raw", "reference", "read", "n.p-plc1", field="device")
    s.claim("c.p-l1-raw-address", "n.p-l1-raw", "address", "40001", edges=["e.p-l1-raw-plc"])
    s.node("n.p-l1-temp", "Line1.Temp"); s.edge("e.p-l1-temp-raw", "n.p-l1-temp", "input", "read", "n.p-l1-raw")
    s.claim("c.p-l1-temp-scale", "n.p-l1-temp", "scale", "0.1", claims=["c.p-l1-raw-address"])
    # SI03: the same point name on another line, its own register
    s.node("n.p-l2-raw", "Line2.TempRaw"); s.edge("e.p-l2-raw-plc", "n.p-l2-raw", "reference", "read", "n.p-plc1", field="device")
    s.claim("c.p-l2-raw-address", "n.p-l2-raw", "address", "40101")
    s.node("n.p-l2-temp", "Line2.Temp"); s.edge("e.p-l2-temp-raw", "n.p-l2-temp", "input", "read", "n.p-l2-raw")
    # SI03, SI06: an average that names "Temp" without a line
    s.node("n.p-avg", "Plant.AvgTemp", "operation", "stateless")
    s.edge("e.p-avg-temp", "n.p-avg", "input", "read", resolution="ambiguous", text="Temp",
           candidates=["n.p-l1-temp", "n.p-l2-temp"])
    s.issue("u.p-avg-temp", "ambiguous", "two points are named Temp; the reference names no line", edge="e.p-avg-temp", affected=["n.p-avg"])
    # SI05: inheritance, override and a shared deadband policy
    s.node("n.p-tpl", "Template.Motor"); s.claim("c.p-tpl-unit", "n.p-tpl", "unit", "rpm")
    s.node("n.p-deadband", "Policy.Deadband", "policy"); s.claim("c.p-deadband", "n.p-deadband", "deadband", "0.5")
    s.node("n.p-m1-raw", "Line1.Motor1.Raw"); s.edge("e.p-m1-raw-plc", "n.p-m1-raw", "reference", "read", "n.p-plc1", field="device")
    s.claim("c.p-m1-raw-address", "n.p-m1-raw", "address", "40011")
    s.node("n.p-m1-speed", "Line1.Motor1.Speed")
    s.edge("e.p-m1-inherits", "n.p-m1-speed", "inherits", "read", "n.p-tpl", field="template")
    s.edge("e.p-m1-input", "n.p-m1-speed", "input", "read", "n.p-m1-raw")
    s.edge("e.p-m1-policy", "n.p-m1-speed", "policy", "read", "n.p-deadband", field="deadband")
    s.node("n.p-m1-override", "Line1.Motor1.Speed.UnitOverride"); s.claim("c.p-m1-override", "n.p-m1-override", "unit", "1/min")
    s.edge("e.p-m1-overrides", "n.p-m1-speed", "overrides", "read", "n.p-m1-override", field="unit")
    # SI08: a counter whose value an accumulating script computes (an input edge, not only containment)
    s.node("n.p-count", "Line1.Count"); s.node("n.p-count-script", "Line1.Count#script", "operation", "stateful", ["accumulator"])
    s.edge("e.p-count-has-script", "n.p-count", "contains", None, "n.p-count-script")
    s.edge("e.p-count-input", "n.p-count", "input", "read", "n.p-count-script")
    s.edge("e.p-count-script-raw", "n.p-count-script", "input", "read", "n.p-l1-raw")
    # SI08: a reset point whose script writes to the counter
    s.node("n.p-reset", "Line1.Reset"); s.claim("c.p-reset-address", "n.p-reset", "address", "M20")
    s.node("n.p-reset-script", "Line1.Reset#script", "operation", "stateless")
    s.edge("e.p-reset-has-script", "n.p-reset", "contains", None, "n.p-reset-script")
    s.edge("e.p-reset-input", "n.p-reset", "input", "read", "n.p-reset-script")
    s.edge("e.p-reset-script-write", "n.p-reset-script", "reference", "write", "n.p-count", field="target")
    # Contained event script that writes elsewhere and is not an input (the D0 shape)
    s.node("n.p-mode", "Line1.Mode"); s.claim("c.p-mode-address", "n.p-mode", "address", "M30")
    s.node("n.p-mode-script", "Line1.Mode#onChange", "operation", "stateless")
    s.edge("e.p-mode-has-script", "n.p-mode", "contains", None, "n.p-mode-script")
    s.edge("e.p-mode-script-write", "n.p-mode-script", "reference", "write", "n.p-reset", field="target")
    # SI06: external code, a file not handed over, an unsupported construct
    s.node("n.p-ext", "Line1.Ext"); s.edge("e.p-ext", "n.p-ext", "external", "read", resolution="external-required", text="lib:vendorcalc")
    s.issue("u.p-ext", "external-required", "the value comes from a library outside the export", edge="e.p-ext", affected=["n.p-ext"])
    s.node("n.p-sub", "Line1.Sub"); s.edge("e.p-sub", "n.p-sub", "reference", "read", resolution="missing", text="ext:Line1.Sub")
    s.issue("u.p-sub", "missing", "the point is defined in a second file that was not handed over", edge="e.p-sub", affected=["n.p-sub"])
    s.node("n.p-fmt", "Line1.Fmt"); s.edge("e.p-fmt", "n.p-fmt", "reference", "read", resolution="unsupported", text="fmt:%x")
    s.issue("u.p-fmt", "unsupported", "a format expression this profile does not read", edge="e.p-fmt", affected=["n.p-fmt"])
    # SI07: an evaluation cycle, and a containment cycle that is not one
    s.node("n.p-loop-a", "Line1.LoopA"); s.node("n.p-loop-b", "Line1.LoopB")
    s.edge("e.p-loop-ab", "n.p-loop-a", "input", "read", "n.p-loop-b"); s.edge("e.p-loop-ba", "n.p-loop-b", "input", "read", "n.p-loop-a")
    s.node("n.p-area", "Area", "group"); s.node("n.p-cell", "Area.Cell", "group"); s.node("n.p-panel", "Area.Cell.Panel")
    s.edge("e.p-area-cell", "n.p-area", "contains", None, "n.p-cell"); s.edge("e.p-cell-area", "n.p-cell", "contains", None, "n.p-area")
    s.edge("e.p-panel-in", "n.p-panel", "reference", "read", "n.p-cell", field="parent")
    s.claim("c.p-cell", "n.p-cell", "label", "Cell")
    # SI10: an opaque block whose behaviour is not read
    s.node("n.p-blob", "Line1.Blob", "opaque", "unknown", opaque=True)
    s.issue("u.p-blob", "behavior-unknown", "binary block; not decoded", node="n.p-blob", affected=["n.p-blob"])
    s.node("n.p-blobtag", "Line1.BlobTag"); s.edge("e.p-blobtag", "n.p-blobtag", "input", "read", "n.p-blob")
    # A note that only a locator anchors
    s.issue("u.p-note", "missing", "a comment refers to a commissioning sheet that was not handed over", locator=True)
    return s


def kepware():
    s = Set("synthetic-kepware-like", "synthetic-kepware-like", "unknown", 3, [("prj", "b" * 63 + "1")], 0)
    s.node("n.k-ch1", "Ch1", "connection"); s.claim("c.k-ch1-driver", "n.k-ch1", "driver", "synthetic-serial")
    s.node("n.k-dev1", "Ch1.Dev1", "group"); s.node("n.k-dev2", "Ch1.Dev2", "group")
    s.edge("e.k-ch1-dev1", "n.k-ch1", "contains", None, "n.k-dev1"); s.edge("e.k-ch1-dev2", "n.k-ch1", "contains", None, "n.k-dev2")
    s.edge("e.k-dev1-ch1", "n.k-dev1", "reference", "read", "n.k-ch1", field="channel")
    s.edge("e.k-dev2-ch1", "n.k-dev2", "reference", "read", "n.k-ch1", field="channel")
    # SI09: linear scaling stated by claims; SI03: the same tag name on another device
    for dev, addr in (("1", "400010"), ("2", "400020")):
        i = f"n.k-d{dev}-speed"; s.node(i, f"Ch1.Dev{dev}.Speed", "tag", "stateless")
        s.edge(f"e.k-d{dev}-speed-dev", i, "reference", "read", f"n.k-dev{dev}", field="device")
        s.claim(f"c.k-d{dev}-speed-address", i, "address", addr)
        s.claim(f"c.k-d{dev}-speed-scale", i, "scaling", "linear 0..4000 -> 0..1500", claims=[f"c.k-d{dev}-speed-address"])
    # SI06: an alias to a tag that is not in the project; an unknown access with two candidates
    s.node("n.k-alias", "Ch1.Dev1.Alias"); s.edge("e.k-alias", "n.k-alias", "reference", "read", resolution="missing", text="Ch1.Dev9.Speed")
    s.issue("u.k-alias", "missing", "the aliased device is not in the project", edge="e.k-alias", affected=["n.k-alias"])
    s.node("n.k-pick", "Ch1.Dev1.Pick"); s.edge("e.k-pick", "n.k-pick", "reference", "unknown", resolution="ambiguous", text="Speed",
           candidates=["n.k-d1-speed", "n.k-d2-speed"])
    s.issue("u.k-pick", "ambiguous", "Speed exists on two devices and the access is not stated", edge="e.k-pick", affected=["n.k-pick"])
    # SI08: an event-triggered status, a previous-value delta, a timer
    s.node("n.k-trigger", "Ch1.Dev1.Trigger"); s.claim("c.k-trigger-address", "n.k-trigger", "address", "000005")
    s.node("n.k-status", "Ch1.Dev1.Status"); s.edge("e.k-status-trigger", "n.k-status", "reference", "event", "n.k-trigger", field="trigger")
    s.claim("c.k-status-address", "n.k-status", "address", "400030")
    s.node("n.k-delta-op", "Ch1.Dev1.Delta#op", "operation", "stateful", ["previous-value"])
    s.edge("e.k-delta-op-speed", "n.k-delta-op", "input", "read", "n.k-d1-speed")
    s.node("n.k-delta", "Ch1.Dev1.Delta"); s.edge("e.k-delta-op", "n.k-delta", "input", "read", "n.k-delta-op")
    s.node("n.k-timer-op", "Ch1.Dev1.OnTime#op", "operation", "stateful", ["timer"])
    s.edge("e.k-timer-op-status", "n.k-timer-op", "input", "read", "n.k-status")
    s.node("n.k-ontime", "Ch1.Dev1.OnTime"); s.edge("e.k-ontime-op", "n.k-ontime", "input", "read", "n.k-timer-op")
    # Depth: a derived chain longer than the profile's limit of 3
    prev = "n.k-d1-speed"
    for k in range(1, 5):
        i = f"n.k-calc{k}"; s.node(i, f"Ch1.Dev1.Calc{k}", "operation", "stateless")
        s.edge(f"e.k-calc{k}", i, "input", "read", prev); prev = i
    s.node("n.k-final", "Ch1.Dev1.Final"); s.edge("e.k-final", "n.k-final", "input", "read", prev)
    # Evidence: a tag explained only by a partial claim
    s.node("n.k-hint", "Ch1.Dev1.Hint"); s.claim("c.k-hint", "n.k-hint", "address", "4000??", status="partial")
    return s


def sets(): return {"synthetic-pio-like": pio(), "synthetic-kepware-like": kepware()}


def render(doc): return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main(check=False):
    bad = []
    for name, st in sets().items():
        docs = st.documents()
        ii.check_pinned(docs["interpretation-snapshot.json"], docs["source-bundle.json"], docs["interpretation-profile.json"])
        for f, doc in docs.items():
            path = OUT/name/f
            if check:
                if not path.exists() or path.read_bytes() != render(doc): bad.append(f"{name}/{f}")
            else:
                path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(render(doc))
    if bad: sys.exit("stale: " + ", ".join(bad))
    print("synthetic-1.1.0 " + ("up to date" if check else "written"))


if __name__ == "__main__":
    main("--check" in sys.argv[1:])
