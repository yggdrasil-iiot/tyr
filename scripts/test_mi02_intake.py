"""MI-02, Tyr half: check_pinned over a Mimir snapshot/bundle/profile set read from a fixture directory pinned by SHA-256.

The fixture directory (fixtures/mi02, see its MANIFEST.json) holds byte copies of Mimir's MI-02 hand-off set: the valid
set, a body-only tamper and a set whose bundle digest was recomputed while the snapshot's reference was not, with
Mimir's expected.json naming the outcome of each. The hand-off below is the only path from a received set to a submission in this test: check_pinned first, and
only an accepted set is counted as submitted. A refused set must give the expected reason and zero submissions.
"""
import hashlib, json, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
import interpretation_intake as ii

FIX = R/"fixtures/mi02"
MANIFEST = json.loads((FIX/"MANIFEST.json").read_text(encoding="utf-8"))
EXPECTED = {v: e.get("code", "accepted") for v, e in json.loads((FIX/"expected.json").read_text(encoding="utf-8"))["variants"].items()}
DOCS = ("interpretation-snapshot.json", "source-bundle.json", "interpretation-profile.json")


def received(variant):
    """The three documents of one variant, each checked against its pin before Tyr parses it."""
    out = []
    for d in DOCS:
        data = (FIX/variant/d).read_bytes()
        if hashlib.sha256(data).hexdigest() != MANIFEST["files"][f"{variant}/{d}"]:
            raise AssertionError(f"fixture {variant}/{d} differs from MANIFEST.json")
        out.append(ii.parse(data.decode("utf-8")))
    return out


class HandOff:
    """Counts what would be handed on to a submission; a set check_pinned refuses never reaches it."""
    def __init__(self): self.submitted = []

    def receive(self, variant):
        snapshot, bundle, profile = received(variant)
        try:
            ii.check_pinned(snapshot, bundle, profile)
        except ii.Violation as e:
            return {"variant": variant, "accepted": False, "reason": e.code}
        self.submitted.append(snapshot["digest"])
        return {"variant": variant, "accepted": True, "reason": None}


class Fixtures(unittest.TestCase):
    def test_every_file_matches_its_pin_and_nothing_is_unlisted(self):
        on_disk = {p.relative_to(FIX).as_posix() for p in FIX.rglob("*") if p.is_file()} - {"MANIFEST.json"}
        self.assertEqual(on_disk, set(MANIFEST["files"]))
        for rel, h in MANIFEST["files"].items():
            self.assertEqual(hashlib.sha256((FIX/rel).read_bytes()).hexdigest(), h, rel)

    def test_source_sha256_computed_independently_matches_the_input_manifest(self):
        source = hashlib.sha256((FIX/"source/export.json").read_bytes()).hexdigest()
        snapshot, bundle, _ = received("valid")
        self.assertEqual([p["sha256"] for p in snapshot["body"]["inputManifest"]], [source])
        self.assertEqual([a["sha256"] for a in bundle["body"]["artifacts"]], [source])

    def test_variants_differ_from_valid_only_where_intended(self):
        self.assertEqual(EXPECTED, {"valid": "accepted", "body-tampered": "digest.mismatch", "ref-broken": "pin.bundle-mismatch"})
        changed = {v: [d for d in DOCS if MANIFEST["files"][f"{v}/{d}"] != MANIFEST["files"][f"valid/{d}"]] for v in EXPECTED}
        self.assertEqual(changed, {"valid": [], "body-tampered": [DOCS[0]], "ref-broken": [DOCS[1]]})

    def test_document_digests_valid_except_the_body_tamper(self):
        for v in ("valid", "ref-broken"):
            for doc in received(v):
                self.assertEqual(ii.digest(doc), doc["digest"], (v, doc["kind"]))
        snapshot, _, _ = received("body-tampered")
        self.assertNotEqual(ii.digest(snapshot), snapshot["digest"])


class CheckPinned(unittest.TestCase):
    def test_valid_set_accepted_and_handed_on_once(self):
        h = HandOff()
        self.assertEqual(h.receive("valid"), {"variant": "valid", "accepted": True, "reason": None})
        self.assertEqual(h.submitted, [received("valid")[0]["digest"]])

    def test_refused_sets_give_the_expected_reason_and_zero_submissions(self):
        for variant, code in EXPECTED.items():
            if variant == "valid": continue
            with self.subTest(variant):
                h = HandOff()
                self.assertEqual(h.receive(variant), {"variant": variant, "accepted": False, "reason": code})
                self.assertEqual(h.submitted, [])

    def test_refusal_leaves_the_fixture_bytes_unchanged(self):
        before = {rel: (FIX/rel).read_bytes() for rel in MANIFEST["files"]}
        h = HandOff()
        for v in EXPECTED: h.receive(v)
        self.assertEqual(before, {rel: (FIX/rel).read_bytes() for rel in MANIFEST["files"]})
        self.assertEqual(len(h.submitted), 1)


if __name__ == "__main__":
    unittest.main()
