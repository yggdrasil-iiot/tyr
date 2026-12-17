"""E02 (Mimir, Tyr, Bifrost): MI-02 and TY-02 as two gate-checked chains, plus the cross-link between them.

Chain 1 (MI-02). The real Mimir CLI, built from a checkout at a pinned commit, interprets Mimir's fixed Ignition
source. Before the CLI runs, the source bytes are hashed here and compared with Mimir's pinned input manifest; a
mismatch stops the Mimir stage and nothing is handed to Tyr. Every hash in the CLI output is recomputed here: the
source against the snapshot's inputManifest and the bundle, and each document digest with Tyr's own JCS
implementation. The output must equal Mimir's pinned valid set. The set is then handed to Tyr's check_pinned: the
valid set is accepted and copied to Tyr's inbox once; a body-only tamper and a bundle whose digest was recomputed
while the snapshot's reference was not are refused with zero deliveries, both when derived from the CLI output
and as Mimir's pinned variants.

Chain 2 (TY-02). Tyr's publication adapter and Bifrost's MappingGate (the gates jar from a checkout at a pinned
commit, run as its own process) take a Tyr workspace through proposal -> validation -> separate approval ->
publication. A proposal alone never publishes, a bundle changed after approval is not published, the approved
bundle hash equals the published one, and the link table source -> workspace snapshot -> submission evidence ->
proposal -> bundle -> validation -> approval -> publication has no missing link. The flow reuses the World and
chain helpers of scripts/test_ty02_publication.py.

Cross-link. Tyr has no path that adopts a Mimir interpretation snapshot into a submission (P4-F D is not
implemented). The case E02-XLINK-SNAPSHOT-TO-SUBMISSION probes for one and reports BLOCKED; it is listed in
scripts/e02-known-blocked.json. The probe is diagnostic only. A submission file that merely contains the snapshot's
id or digest is not a link: it FAILs the case, so the known-blocked entry cannot be removed on that evidence. Before
the entry is removed, the case has to check a structured evidence manifest in the submission that names the Mimir
snapshot, bundle and profile digests and the input manifest hash (the Mimir interpretation snapshot, not Tyr's
workspace snapshot of chain 2), recompute those hashes through the same submission's proposal, approval and
publication, require Bifrost's receiving check of that manifest, and refuse a tampered snapshot digest, a submission
from an unrelated workspace and an id pasted into an unrelated file. The interpretationSnapshots refusal below only
shows that the existing workspace schema refuses the field, which stays true with or without P4-F D; it goes with
the replacement.

Exit codes: 0 when every case is PASS or a listed known-blocked case reporting BLOCKED with the listed reason
(the integration release candidate still counts such a run as BLOCKED);
1 when any case FAILs, including a known-blocked case that reports anything other than BLOCKED (remove its entry);
3 when a case is BLOCKED and not listed (a missing prerequisite is never a pass).

  python -B scripts/e02_gate.py --mimir ../mimir --mimir-commit <sha> --bifrost ../bifrost --bifrost-commit <sha>

Each run writes <report-root>/<run-id>/summary.json and versions.json (default report root build/e02/reports).
Bifrost signing keys are generated per run into temporary directories and removed with them.
"""
import argparse, copy, datetime, hashlib, json, os, platform, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii

MIMIR_SOURCE = "fixtures/ignition/8.3.10/dev-1/export.json"
MIMIR_PIN = "fixtures/p2/mi02/input-manifest.json"
MIMIR_HANDOFF = "fixtures/p2/mi02/handoff"
TYR_MI02 = R/"fixtures/mi02"
DOCS = ("interpretation-snapshot.json", "source-bundle.json", "interpretation-profile.json")
KNOWN = R/"scripts/e02-known-blocked.json"
XLINK = "E02-XLINK-SNAPSHOT-TO-SUBMISSION"
XLINK_REASON = ("Tyr has no path that adopts a Mimir interpretation snapshot into a submission: P4-F D (opt-in evidence "
                "contract, Bifrost receiving check, explicit adoption) is not implemented; see MVP-PLAN.md P4-F and docs/"
                "P4-F-A2-INTAKE.md section 5")
# Every case the gate reports, in order. A case that did not run because an earlier step stopped is BLOCKED.
CASES = ("E02-PIN-MIMIR", "MI02-SOURCE-PIN", "MI02-CLI-RUN", "MI02-INPUT-MANIFEST", "MI02-DOC-DIGESTS", "MI02-CLI-EQUALS-PIN",
         "MI02-HANDOFF-VALID", "MI02-HANDOFF-BODY-TAMPERED", "MI02-HANDOFF-REF-BROKEN", "MI02-SOURCE-ONLY-CONTROL",
         "E02-PIN-BIFROST", "TY02-FLOW", "TY02-PROPOSAL-ONLY-NOT-PUBLISHED", "TY02-VALIDATION", "TY02-APPROVAL-SEPARATE",
         "TY02-APPROVED-EQ-PUBLISHED", "TY02-LINK-TABLE", "TY02-LINK-TABLE-CONTROL", "TY02-TAMPER-AFTER-APPROVAL", XLINK)
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def sha(b): return hashlib.sha256(b).hexdigest()


def fsha(p): return sha(Path(p).read_bytes())


class Fail(Exception):
    def __init__(self, msg, actual=None): super().__init__(msg); self.actual = actual


class Blocked(Exception): pass


class Stopped(Exception):
    """The Mimir stage stopped before the CLI ran."""
    def __init__(self, code, detail): super().__init__(f"{code}: {detail}"); self.code = code


def check(ok, msg, actual=None):
    if not ok: raise Fail(msg, actual)


class Gate:
    def __init__(self): self.cases = []; self.ctx = {}

    def case(self, case_id, chain, expected, fn, needs=()):
        t0 = time.monotonic(); inputs = {}; actual = None; reason = None
        missing = [n for n in needs if n not in self.ctx]
        try:
            if missing: raise Blocked("prerequisite missing: " + ", ".join(missing))
            actual, inputs = fn()
            status = "PASS"
        except Blocked as e: status, reason = "BLOCKED", str(e)
        except Fail as e: status, reason, actual = "FAIL", str(e), e.actual
        except Exception as e: status, reason = "FAIL", f"{type(e).__name__}: {e}"
        self.cases.append({"caseId": case_id, "chain": chain, "status": status, "expected": expected, "actual": actual,
                           "inputHashes": inputs, "skipReason": reason if status == "BLOCKED" else None,
                           "failReason": reason if status == "FAIL" else None,
                           "durationMs": round((time.monotonic() - t0) * 1000)})
        print(f"[E02] {status} {case_id}" + (f" - {reason}" if reason else ""), flush=True)
        return status == "PASS"


# ---- Chain 1: Mimir CLI -> recomputed hashes -> Tyr check_pinned ------------------------------------------

def git_head(d):
    p = subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


def pinned_checkout(name, d, commit, jar):
    def fn():
        if not SHA_RE.match(commit or ""): raise Blocked(f"{name} commit is not a full 40-character SHA: {commit!r}")
        if not (Path(d)/".git").exists(): raise Blocked(f"{name} checkout not found at {d}")
        head = git_head(d)
        if head != commit: raise Blocked(f"{name} HEAD {head} is not the pinned {commit}")
        if not Path(jar).is_file(): raise Blocked(f"{name} jar not found at {jar} (build it from the pinned checkout)")
        if shutil.which("java") is None: raise Blocked("java not on PATH")
        return {"head": head, "jar": Path(jar).name}, {"jarSha256": fsha(jar)}
    return fn


def load_docs(folder):
    return [ii.parse((Path(folder)/d).read_bytes().decode("utf-8")) for d in DOCS]


class Tyr:
    """Tyr's receiving side of the hand-off: check_pinned first; only an accepted set is copied to the inbox."""
    def __init__(self, inbox): self.inbox = Path(inbox); self.inbox.mkdir(parents=True, exist_ok=True)

    def deliveries(self): return sorted(p.name for p in self.inbox.iterdir())

    def receive(self, folder):
        snapshot, bundle, profile = load_docs(folder)
        try:
            ii.check_pinned(snapshot, bundle, profile)
        except ii.Violation as e:
            return {"accepted": False, "code": e.code}
        dest = self.inbox/f"{len(self.deliveries()) + 1:03d}"; dest.mkdir()
        for d in DOCS: shutil.copyfile(Path(folder)/d, dest/d)
        return {"accepted": True, "code": None, "delivery": dest.name}


class Mimir:
    def __init__(self, checkout, jar, work):
        self.dir = Path(checkout); self.jar = Path(jar); self.work = Path(work); self.cli_runs = 0
        self.pin = json.loads((self.dir/MIMIR_PIN).read_text(encoding="utf-8"))

    def stage(self, source, name):
        """The source is checked against the pinned inputManifest before the CLI runs; a mismatch stops here."""
        work = self.work/name; work.mkdir(parents=True)
        got = sha(source)
        if got != self.pin["sha256"]: raise Stopped("source.sha256-mismatch", f"{got} != pinned {self.pin['sha256']}")
        if len(source) != self.pin["sizeBytes"]: raise Stopped("source.size-mismatch", f"{len(source)} != {self.pin['sizeBytes']}")
        src = work/self.pin["exportPath"]; src.write_bytes(source)
        # The CLI records the export's modification time as obtained.at; use the pinned value.
        t = datetime.datetime.fromisoformat(self.pin["obtainedAt"].replace("Z", "+00:00")).timestamp(); os.utime(src, (t, t))
        out = work/"out"
        p = subprocess.run(["java", "-jar", str(self.jar), "ignition-interpret", str(src), self.pin["name"], str(out),
                            "--product-version", self.pin["productVersion"]], capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.cli_runs += 1
        check(p.returncode == 0, f"Mimir CLI exit {p.returncode}: {p.stderr.strip()[-400:]}")
        return out, p.stdout.strip()


def write_doc(folder, name, doc):
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder)/name).write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def chain1(g, a, work):
    mimir_jar = Path(a.mimir_jar or Path(a.mimir)/"target/mimir.jar")
    g.case("E02-PIN-MIMIR", "prerequisite", "Mimir checkout at the pinned commit and its jar built",
           lambda: _set(g, "mimir", pinned_checkout("Mimir", a.mimir, a.mimir_commit, mimir_jar)()))
    if "mimir" not in g.ctx: return
    m = Mimir(a.mimir, mimir_jar, work/"mimir"); tyr = Tyr(work/"tyr-inbox"); g.ctx["tyr"] = tyr
    source = (m.dir/MIMIR_SOURCE).read_bytes()

    def source_pin():
        got = sha(source); pin = m.pin
        check(pin["source"] == MIMIR_SOURCE and pin["artifactId"] == "export", f"pinned manifest names {pin['source']}/{pin['artifactId']}")
        check(got == pin["sha256"], f"source {got} != pinned {pin['sha256']}")
        check(len(source) == pin["sizeBytes"], f"size {len(source)} != pinned {pin['sizeBytes']}")
        copy_ = (TYR_MI02/"source/export.json").read_bytes()
        check(copy_ == source, "Tyr's fixtures/mi02/source/export.json differs from Mimir's source")
        return {"sourceSha256": got, "sizeBytes": len(source)}, {"source": got, "inputManifest": fsha(m.dir/MIMIR_PIN)}
    g.case("MI02-SOURCE-PIN", "chain1", "source SHA-256 and size recomputed here equal Mimir's pinned input manifest", source_pin)

    def cli():
        out, line = m.stage(source, "valid")
        for d in DOCS: check((out/d).is_file(), f"CLI did not write {d}")
        g.ctx["cli_out"] = out
        return {"stdout": line, "files": {d: fsha(out/d) for d in DOCS}}, {"source": sha(source), "mimirJar": fsha(m.jar)}
    g.case("MI02-CLI-RUN", "chain1", "Mimir CLI ignition-interpret writes snapshot, bundle and profile", cli, needs=())
    if "cli_out" not in g.ctx: return
    out = g.ctx["cli_out"]; snapshot, bundle, profile = load_docs(out); src_sha = sha(source)

    def input_manifest():
        im = snapshot["body"]["inputManifest"]; arts = bundle["body"]["artifacts"]
        check(im == [{"artifactId": m.pin["artifactId"], "sha256": src_sha}], "snapshot inputManifest differs from the recomputed source hash", im)
        check([(x["artifactId"], x["sha256"], x["sizeBytes"]) for x in arts] == [(m.pin["artifactId"], src_sha, len(source))],
              "bundle artifact differs from the recomputed source hash/size", arts)
        return {"inputManifest": im, "bundleArtifact": {k: arts[0][k] for k in ("artifactId", "sha256", "sizeBytes")}}, {"source": src_sha}
    g.case("MI02-INPUT-MANIFEST", "chain1", "snapshot inputManifest and bundle artifact carry the recomputed source SHA-256", input_manifest)

    def digests():
        got = {}
        for doc in (snapshot, bundle, profile):
            d = ii.digest(doc); got[doc["kind"]] = d
            check(d == doc["digest"], f"{doc['kind']}: recomputed digest {d} != declared {doc['digest']}")
        b = snapshot["body"]
        check(b["bundleRef"]["digest"] == got["source-bundle"], "snapshot bundleRef does not name the bundle's recomputed digest")
        check(b["profileRef"]["digest"] == got["interpretation-profile"], "snapshot profileRef does not name the profile's recomputed digest")
        g.ctx["snapshot"] = {"id": snapshot["id"], "digest": got["interpretation-snapshot"], "fileSha256": fsha(out/DOCS[0])}
        return {"digests": got, "snapshotId": snapshot["id"]}, {d: fsha(out/d) for d in DOCS}
    g.case("MI02-DOC-DIGESTS", "chain1", "every document digest recomputed with Tyr's JCS equals the declared digest and the snapshot's refs", digests)

    pinned_dir = m.dir/MIMIR_HANDOFF

    def equals_pin():
        sums = {}
        for line in (pinned_dir/"SHA256SUMS").read_text(encoding="utf-8").splitlines():
            h, rel = line.split("  ", 1); sums[rel] = h
            check(fsha(pinned_dir/rel) == h, f"SHA256SUMS mismatch for {rel}")
        manifest = json.loads((TYR_MI02/"MANIFEST.json").read_text(encoding="utf-8"))
        for rel, h in manifest["files"].items():
            if rel != "source/export.json": check(sums.get(rel) == h, f"Tyr fixtures/mi02/{rel} is not Mimir's pinned {rel}")
        diff = [d for d, cli_doc, pin_doc in zip(DOCS, (snapshot, bundle, profile), load_docs(pinned_dir/"valid")) if ii.jcs(cli_doc) != ii.jcs(pin_doc)]
        check(not diff, f"CLI output differs from Mimir's pinned valid set in {diff}", diff)
        return {"equalDocuments": list(DOCS)}, {f"valid/{d}": sums[f"valid/{d}"] for d in DOCS}
    g.case("MI02-CLI-EQUALS-PIN", "chain1", "CLI output equals Mimir's pinned valid set (JCS form); SHA256SUMS and Tyr's byte copies hold", equals_pin)

    def valid():
        before = tyr.deliveries(); r = tyr.receive(out); after = tyr.deliveries()
        check(r["accepted"], f"check_pinned refused the CLI output: {r['code']}", r)
        check(len(after) - len(before) == 1, f"expected 1 delivery, got {len(after) - len(before)}")
        got = {d: fsha(tyr.inbox/r["delivery"]/d) for d in DOCS}
        check(got == {d: fsha(out/d) for d in DOCS}, "delivered bytes differ from the CLI output")
        g.ctx["accepted"] = tyr.inbox/r["delivery"]
        return {"accepted": True, "deliveries": len(after) - len(before)}, got
    g.case("MI02-HANDOFF-VALID", "chain1", "check_pinned accepts the CLI output; exactly 1 delivery to Tyr's inbox", valid)

    expected = {v: e.get("code") for v, e in json.loads((pinned_dir/"expected.json").read_text(encoding="utf-8"))["variants"].items()}

    def derived(variant):
        folder = work/"variants"/variant
        s, b, p = copy.deepcopy(snapshot), copy.deepcopy(bundle), copy.deepcopy(profile)
        if variant == "body-tampered":
            s["body"]["nativeNodes"][0]["nativeId"] += "-tampered"            # digest left as it was
        else:
            b["body"]["artifacts"][0]["obtained"]["at"] = "2026-12-16T00:00:01Z"
            b["digest"] = ii.digest(b)                                        # bundle valid on its own, ref stale
        for name, doc in zip(DOCS, (s, b, p)): write_doc(folder, name, doc)
        return folder

    def refused(variant, case_id):
        def fn():
            got = {}
            for origin, folder in (("cli", derived(variant)), ("pinned", pinned_dir/variant)):
                before = tyr.deliveries(); r = tyr.receive(folder); delta = len(tyr.deliveries()) - len(before)
                got[origin] = {"accepted": r["accepted"], "code": r["code"], "deliveries": delta}
                check(not r["accepted"] and r["code"] == expected[variant], f"{origin}: expected refusal {expected[variant]}, got {r}", got)
                check(delta == 0, f"{origin}: {delta} deliveries after a refusal", got)
            return got, {f"{o}/{d}": fsha((derived(variant) if o == "cli" else pinned_dir/variant)/d) for o in ("cli", "pinned") for d in DOCS}
        g.case(case_id, "chain1", f"check_pinned refuses with {expected[variant]}; 0 deliveries (CLI-derived and pinned variant)", fn)
    refused("body-tampered", "MI02-HANDOFF-BODY-TAMPERED")
    refused("ref-broken", "MI02-HANDOFF-REF-BROKEN")

    def source_only():
        changed = source.replace(b'"SpeedAlias"', b'"SpeedAlias2"', 1)
        check(changed != source, "control could not change the source")
        pin_before = fsha(m.dir/MIMIR_PIN); sums_before = fsha(pinned_dir/"SHA256SUMS")
        runs, delivered = m.cli_runs, len(tyr.deliveries())
        try:
            m.stage(changed, "source-only"); raise Fail("the Mimir stage did not stop on a changed source")
        except Stopped as e:
            code = e.code
        got = {"stoppedWith": code, "cliRuns": m.cli_runs - runs, "deliveries": len(tyr.deliveries()) - delivered,
               "outputWritten": (m.work/"source-only/out").exists(),
               "pinUnchanged": fsha(m.dir/MIMIR_PIN) == pin_before and fsha(pinned_dir/"SHA256SUMS") == sums_before}
        check(got == {"stoppedWith": "source.sha256-mismatch", "cliRuns": 0, "deliveries": 0, "outputWritten": False, "pinUnchanged": True},
              "control did not stop for the intended reason with zero side effects", got)
        return got, {"changedSource": sha(changed), "pinnedSource": m.pin["sha256"]}
    g.case("MI02-SOURCE-ONLY-CONTROL", "chain1", "a source-only change stops the Mimir stage (source.sha256-mismatch): 0 CLI runs, 0 deliveries, pins unchanged", source_only)


def _set(g, key, result):
    g.ctx[key] = result[0]; return result


# ---- Chain 2: TY-02 with Bifrost MappingGate --------------------------------------------------------------

def chain2(g, a, tmp_root):
    jar = Path(a.bifrost_jar or Path(a.bifrost)/"gates/target/bifrost-gates.jar")
    g.case("E02-PIN-BIFROST", "prerequisite", "Bifrost checkout at the pinned commit and its gates jar built",
           lambda: _set(g, "bifrost", pinned_checkout("Bifrost", a.bifrost, a.bifrost_commit, jar)()))
    if "bifrost" not in g.ctx: return
    os.environ["TYR_BIFROST_JAR"] = str(jar)
    import test_ty02_publication as ty
    import publication as pub, server
    ty.JAR = jar
    wsha = fsha(ty.WORKSPACE); inputs = {"workspace": wsha, "bifrostJar": fsha(jar)}
    t1 = tempfile.TemporaryDirectory(dir=tmp_root); g.ctx["tmp"] = [t1]
    s = {}

    def flow():
        w = ty.World(t1.name); s["w"] = w
        s["record"] = r = w.export("s1"); s["folder"] = folder = Path(r["path"])
        s["status_after_proposal"] = w.status(); s["releases_after_proposal"] = w.releases()
        s["early_publish"] = w.publish(folder, "rel-early", "approval-1"); s["status_after_early"] = w.status()
        s["validated"] = w.refresh("s1")
        s["approval"] = w.approve(folder, "approval-1")
        s["approved"] = w.refresh("s1"); s["releases_after_approval"] = w.releases()
        s["published_release"] = w.publish(folder, "rel-1", "approval-1")
        s["status_published"] = w.status(); s["published"] = w.refresh("s1")
        g.ctx["submission"] = folder
        return {"submissionId": "s1", "bundleSha256": r["bundleSha256"], "proposalSha256": r["proposalSha256"]}, inputs
    g.case("TY02-FLOW", "chain2", "export -> refresh -> approve -> refresh -> publish -> refresh ran to completion", flow)
    if "submission" not in g.ctx: return
    rec = s["record"]

    def proposal_only():
        st = s["status_after_proposal"]; rc, body = s["early_publish"]; se = s["status_after_early"]
        got = {"preflightFindings": rec["preflightFindings"], "head": st["head"], "release": st["release"], "approvals": st["approvals"],
               "releases": s["releases_after_proposal"], "earlyPublish": {"exit": rc, "kind": body.get("kind"), "accepted": body.get("accepted"), "error": body.get("error")},
               "afterEarlyPublish": {"head": se["head"], "release": se["release"]}, "state": s["validated"]["publicationState"]}
        check(rec["preflightFindings"] == [] and (st["head"], st["release"], st["approvals"]) == (None, None, []) and s["releases_after_proposal"] == [], "proposal changed the registry", got)
        check((rc, body.get("kind"), body.get("accepted")) == (1, "mapping-refusal", False), "publish without approval was not refused", got)
        check(str(body.get("error", "")).replace("\\", "/").endswith("mappings/approvals/approval-1.json"), "refusal reason is not the missing approval record", got)
        check((se["head"], se["release"]) == (None, None) and got["state"] == "awaiting-approval", "proposal reached a published state", got)
        return got, inputs
    g.case("TY02-PROPOSAL-ONLY-NOT-PUBLISHED", "chain2", "proposal alone: no head, no release, publish refused for the missing approval, state awaiting-approval", proposal_only)

    def validation():
        v = s["validated"]["validation"]; got = {k: v[k] for k in ("accepted", "proposalSha256", "bundleSha256")}
        check(v["accepted"] and (v["proposalSha256"], v["bundleSha256"]) == (rec["proposalSha256"], rec["bundleSha256"]), "validation differs from the submission", dict(got, findings=v.get("findings")))
        return got, inputs
    g.case("TY02-VALIDATION", "chain2", "Bifrost validation accepts the submission's proposalSha256 and bundleSha256", validation)

    def approval():
        rc, ap = s["approval"]; p = ap.get("payload", {})
        got = {"exit": rc, "kind": ap.get("kind"), "proposedBy": p.get("proposedBy"), "approvedBy": p.get("approvedBy"), "bundleSha256": p.get("bundleSha256"),
               "state": s["approved"]["publicationState"], "releases": s["releases_after_approval"], "release": s["approved"]["publication"]["release"]}
        check((rc, got["kind"]) == (0, "mapping-approval"), "approval not recorded", got)
        check((got["proposedBy"], got["approvedBy"]) == ("proposer", "approver"), "approver is not a separate principal", got)
        check(p.get("bundleSha256") == rec["bundleSha256"] and p.get("proposalSha256") == rec["proposalSha256"], "approval names another bundle", got)
        check(got["state"] == "approved" and got["releases"] == [] and got["release"] is None, "approval published something", got)
        return got, inputs
    g.case("TY02-APPROVAL-SEPARATE", "chain2", "separate approver approves the same bundle; nothing is published by the approval", approval)

    def approved_eq_published():
        rc, rel = s["published_release"]; payload = s["w"].reg/"mappings/releases/rel-1/1.0.0/payload"
        got = {"exit": rc, "approved": s["approval"][1]["payload"]["bundleSha256"], "releaseReported": rel.get("bundleSha256"),
               "status": s["status_published"]["release"]["bundleSha256"] if s["status_published"]["release"] else None,
               "publishedFilesRecomputed": ty.inventory_digest(payload), "state": s["published"]["publicationState"]}
        check(rc == 0 and "error" not in rel, "publish failed", got)
        check(len({got["approved"], got["releaseReported"], got["status"], got["publishedFilesRecomputed"], rec["bundleSha256"]}) == 1, "approved and published bundle hashes differ", got)
        check(got["state"] == "published" and s["status_published"]["head"]["id"] == "rel-1", "submission not in the published state", got)
        return got, inputs
    g.case("TY02-APPROVED-EQ-PUBLISHED", "chain2", "approved bundleSha256 == published bundleSha256 (recomputed from the published files)", approved_eq_published)

    def link_table():
        c = ty.chain(s["w"], rec); e = c["evidence"]; rel = s["status_published"]["release"] or {}
        payload = ty.inventory_digest(s["w"].reg/"mappings/releases/rel-1/1.0.0/payload")
        links = [
            ("source", f"readBinding {c['source']['id']}", c["source"]["sha256"], c["source"]["sha256"] == c["source"]["declared"]),
            ("snapshot", f"workspace revision {c['snapshot']['revision']}", c["snapshot"]["workspaceSha256"],
             (c["snapshot"]["revision"], c["snapshot"]["workspaceSha256"]) == (rec["workspaceRevision"], rec["workspaceSha256"])),
            ("evidence-file", e["file"], e["fileSha256"], e["fileSha256"] == e["declaredFile"] == c["source"]["sha256"]),
            ("evidence-artifact", e["path"], e["sha256"], e["sha256"] == e["proposalEntry"]),
            ("proposal", "proposal.json", c["proposalSha256"], c["proposalSha256"] == c["submissionProposalSha256"] == rec["proposalSha256"]),
            ("bundle", "submission folder", c["bundleSha256"], c["bundleSha256"] == rec["bundleSha256"]),
            ("validation", "Bifrost validation", s["validated"]["validation"]["bundleSha256"], s["validated"]["validation"]["bundleSha256"] == rec["bundleSha256"]),
            ("approval", "approval-1", s["approval"][1]["payload"]["bundleSha256"], s["approval"][1]["payload"]["bundleSha256"] == rec["bundleSha256"]),
            ("publication", "release rel-1 (status)", rel.get("bundleSha256"), rel.get("bundleSha256") == rec["bundleSha256"]),
            ("published-files", "rel-1/1.0.0/payload", payload, payload == rec["bundleSha256"]),
        ]
        table = [{"link": n, "at": at, "sha256": h, "ok": ok} for n, at, h, ok in links]
        for row in table: print(f"[E02]   {'ok  ' if row['ok'] else 'MISS'} {row['link']:<18} {row['at']:<34} {row['sha256']}")
        missing = [r["link"] for r in table if not r["ok"]]
        stages = {"validation": links[6][2], "approval": links[7][2], "publication": links[8][2]}
        check(len(table) == 10, "link table is incomplete", table)
        check(not missing and ty.broken(c, rec, stages) is None, f"missing links: {missing or ty.broken(c, rec, stages)}", table)
        return {"links": table, "missing": 0}, inputs
    g.case("TY02-LINK-TABLE", "chain2", "source -> workspace snapshot -> evidence -> proposal -> bundle -> validation -> approval -> publication: 10 links, 0 missing", link_table)

    def link_control():
        got = {}
        with tempfile.TemporaryDirectory(dir=tmp_root) as t:
            for link, relpath in (("evidence", ty.chain(s["w"], rec)["evidence"]["file"]), ("proposal", "proposal.json")):
                cp = Path(t)/link; shutil.copytree(s["folder"], cp); (cp/relpath).write_bytes((cp/relpath).read_bytes() + b" ")
                r2 = dict(rec, path=str(cp)); got[link] = ty.broken(ty.chain(s["w"], r2), r2, {})
        check(got == {"evidence": "evidence", "proposal": "proposal"}, "a changed byte was not detected at its own link", got)
        return got, inputs
    g.case("TY02-LINK-TABLE-CONTROL", "chain2", "changing one byte of the evidence file / proposal.json (in a copy) breaks exactly that link", link_control)

    def tamper():
        with tempfile.TemporaryDirectory(dir=tmp_root) as t:
            w = ty.World(t); r = w.export("s2"); folder = Path(r["path"])
            rc, ap = w.approve(folder, "approval-2"); check((rc, ap.get("kind")) == (0, "mapping-approval"), "approval failed", ap)
            target = folder/"semantics/0.json"; target.write_bytes(target.read_bytes().replace(b"}", b" }", 1))
            entry = next(x for x in server.contracts.load(folder/"proposal.json")["files"] if x["path"] == "semantics/0.json")
            check(fsha(target) != entry["sha256"], "tamper did not change the approved bytes")
            rc, body = w.publish(folder, "rel-2", "approval-2"); st = w.status()
            try: w.refresh("s2"); tyr_refusal = None
            except ValueError as e: tyr_refusal = str(e)
            got = {"exit": rc, "kind": body.get("kind"), "accepted": body.get("accepted"), "error": body.get("error"),
                   "head": st["head"], "release": st["release"], "releases": w.releases(), "tyrRefresh": tyr_refusal}
            check((rc, got["kind"], got["accepted"]) == (1, "mapping-refusal", False), "tampered bundle was not refused", got)
            check("mapping.validation-refused" in body["error"] and "bundle.digest:semantics/0.json" in body["error"], "refusal reason is not the changed file digest", got)
            check((st["head"], st["release"], got["releases"]) == (None, None, []), "something was published", got)
            check(tyr_refusal is not None and "Submission file digest mismatch" in tyr_refusal, "Tyr did not refuse the changed submission", got)
            return got, dict(inputs, approvedBundle=r["bundleSha256"])
    g.case("TY02-TAMPER-AFTER-APPROVAL", "chain2", "bundle changed after approval: publish refused (bundle.digest:semantics/0.json), 0 releases", tamper)


# ---- Cross-link -------------------------------------------------------------------------------------------

def xlink(g):
    def fn():
        if "accepted" not in g.ctx or "submission" not in g.ctx:
            raise Blocked("prerequisite missing: " + ", ".join(k for k in ("accepted", "submission") if k not in g.ctx))
        snap = g.ctx["snapshot"]; folder = Path(g.ctx["submission"])
        hits = [p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
                and (fsha(p) == snap["fileSha256"] or snap["digest"].encode() in p.read_bytes() or snap["id"].encode() in p.read_bytes())]
        inputs = {"snapshotDigest": snap["digest"], "snapshotFile": snap["fileSha256"]}
        if hits:
            # Naming the snapshot is not linking it (see the module docstring): never a PASS.
            raise Fail("submission files %s name the snapshot, but a name is not a link; replace this probe with the "
                       "structured evidence check before removing the known-blocked entry" % hits)
        import server, test_ty02_publication as ty
        snapshot, bundle, profile = load_docs(g.ctx["accepted"])
        state = dict(server.contracts.load(ty.WORKSPACE), interpretationSnapshots=[snapshot, bundle, profile])
        try:
            server.check_state(state); refusal = None
        except ValueError as e:
            refusal = str(e)
        if refusal is None:
            raise Fail("Tyr's workspace accepted an interpretation-snapshot section; extend E02 to follow it into the submission")
        g.ctx["xlink"] = ({"submissionFilesNamingSnapshot": 0, "workspaceRefusal": refusal}, inputs)
        raise Blocked(XLINK_REASON)
    g.case(XLINK, "cross-link", "the accepted Mimir snapshot is named by a Tyr submission's evidence", fn)
    c = g.cases[-1]
    if "xlink" in g.ctx: c["actual"], c["inputHashes"] = g.ctx["xlink"]


# ---- Verdict and reports ----------------------------------------------------------------------------------

def verdict(g, known):
    listed = {k["caseId"]: k["reason"] for k in known["cases"]}
    seen = {c["caseId"]: c for c in g.cases}
    for cid, reason in listed.items():
        c = seen.get(cid)
        if c is None:
            g.cases.append({"caseId": cid, "chain": "known-blocked", "status": "FAIL", "expected": "BLOCKED", "actual": None, "inputHashes": {},
                            "skipReason": None, "failReason": "listed in e02-known-blocked.json but never ran", "durationMs": 0})
            print(f"[E02] FAIL {cid} - listed as known-blocked but never ran")
        elif c["status"] != "BLOCKED":
            c["knownBlocked"] = True; prior = c["status"]; c["status"] = "FAIL"
            c["failReason"] = f"known-blocked case reported {prior}; remove it from scripts/e02-known-blocked.json" + (f" ({c['failReason']})" if c.get("failReason") else "")
            print(f"[E02] FAIL {cid} - {c['failReason']}")
        else:
            c["knownBlocked"] = c["skipReason"] == reason
    fails = [c["caseId"] for c in g.cases if c["status"] == "FAIL"]
    blocked = [c["caseId"] for c in g.cases if c["status"] == "BLOCKED" and not c.get("knownBlocked")]
    known_b = [c["caseId"] for c in g.cases if c["status"] == "BLOCKED" and c.get("knownBlocked")]
    if fails: return 1, "FAIL", fails, blocked, known_b
    if blocked: return 3, "BLOCKED", fails, blocked, known_b
    return 0, "PASS", fails, blocked, known_b


def java_version():
    p = subprocess.run(["java", "-version"], capture_output=True, text=True) if shutil.which("java") else None
    return p.stderr.splitlines()[0] if p and p.stderr else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--mimir", required=True); ap.add_argument("--mimir-commit", required=True); ap.add_argument("--mimir-jar")
    ap.add_argument("--bifrost", required=True); ap.add_argument("--bifrost-commit", required=True); ap.add_argument("--bifrost-jar")
    ap.add_argument("--report-root", default=str(R/"build/e02/reports"))
    ap.add_argument("--known-blocked", default=str(KNOWN), help="known-blocked list (default scripts/e02-known-blocked.json)")
    ap.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID") or datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    a = ap.parse_args()
    report = Path(a.report_root)/a.run_id
    if report.exists(): shutil.rmtree(report)
    work = report/"work"; work.mkdir(parents=True)
    known_file = Path(a.known_blocked); known = json.loads(known_file.read_text(encoding="utf-8"))
    g = Gate(); t0 = time.monotonic()
    tmp_root = Path(tempfile.mkdtemp(prefix="tyr-e02-"))
    try:
        chain1(g, a, work)
        chain2(g, a, tmp_root)
        xlink(g)
    finally:
        for t in g.ctx.get("tmp", []): t.cleanup()
        shutil.rmtree(tmp_root, ignore_errors=True)  # holds the per-run Bifrost keys
    ran = {c["caseId"] for c in g.cases}
    for cid in CASES:
        if cid not in ran:
            g.cases.append({"caseId": cid, "chain": "not-run", "status": "BLOCKED", "expected": None, "actual": None, "inputHashes": {},
                            "skipReason": "not run: an earlier step of its chain did not pass", "failReason": None, "durationMs": 0})
            print(f"[E02] BLOCKED {cid} - not run: an earlier step of its chain did not pass")
    code, result, fails, blocked, known_b = verdict(g, known)
    summary = {"gate": "E02", "runId": a.run_id, "result": result, "exitCode": code, "durationMs": round((time.monotonic() - t0) * 1000),
               "counts": {s: sum(c["status"] == s for c in g.cases) for s in ("PASS", "FAIL", "BLOCKED")},
               "knownBlocked": known_b, "unlistedBlocked": blocked, "failed": fails, "cases": g.cases}
    tyr_head = git_head(R)
    dirty = subprocess.run(["git", "-C", str(R), "status", "--porcelain"], capture_output=True, text=True).stdout.strip() != ""
    def jar_sha(cid): return next((c["inputHashes"].get("jarSha256") for c in g.cases if c["caseId"] == cid), None)
    versions = {"tyr": {"commit": tyr_head, "dirty": dirty},
                "mimir": {"commit": a.mimir_commit, "head": git_head(a.mimir), "jarSha256": jar_sha("E02-PIN-MIMIR")},
                "bifrost": {"commit": a.bifrost_commit, "head": git_head(a.bifrost), "jarSha256": jar_sha("E02-PIN-BIFROST")},
                "knownBlockedFile": known_file.name, "knownBlockedFileSha256": fsha(known_file), "java": java_version(), "python": platform.python_version()}
    (report/"summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    (report/"versions.json").write_text(json.dumps(versions, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"[E02] cases={len(g.cases)} pass={summary['counts']['PASS']} fail={len(fails)} blocked={len(blocked)} known-blocked={len(known_b)}")
    print(f"[E02] report {report.relative_to(R) if report.is_relative_to(R) else report}")
    print(f"[E02] {result}" + (f" (known-blocked: {', '.join(known_b)})" if known_b and code == 0 else ""))
    return code


if __name__ == "__main__":
    sys.exit(main())
