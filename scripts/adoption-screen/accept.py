"""P4-F D4b: isolated browser acceptance of the direct screen path, source material to submission
(fixtures/solution-intake/adoption-screen-1/RULES.md, docs/P4-F-D4B-ADOPTION-SCREEN.md).

Runs inside `docker run --network none` (run.ps1). For each synthetic scenario a real headless Chromium drives the editor
from the same network namespace: it starts the sidecar, imports the snapshot, bundle and profile files, opens the review
report, uploads the review decision documents, records one review decision with the judge form where an issue is open,
uploads the editor documents, creates a conversion plan, adopts the candidate, opens the adopted mapping set on the
submission screen, exports it and asks Bifrost to check it. Signed approval and publication stay with the Bifrost command line (two keys made in a temporary
directory); the screen then shows the release. Every check is recorded in /evidence/adoption-screen-results.json. No
socket patch, proxy or browser route stands in for the isolation.
"""
import hashlib, json, os, socket, sqlite3, subprocess, sys, tarfile, tempfile, threading, traceback
from pathlib import Path

E = Path("/evidence"); R = Path("/work/tyr"); JAR = Path("/input/bifrost-gates.jar")
SCENARIOS = ("g23-temp", "g211-recipe-a")
STREAM = "line1"
report = {"passed": False, "checks": [], "scope": "synthetic fixtures only; no device, SQL or write execution"}


def save(): (E/"adoption-screen-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def check(id, ok, **details):
    print(id, bool(ok), flush=True); report["checks"].append(dict(id=id, passed=bool(ok), **details)); save(); assert ok, (id, details)


def cmd(args): p = subprocess.run([str(a) for a in args], capture_output=True, text=True); return {"code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}


def sha(b): return hashlib.sha256(b).hexdigest()


def java(*args):
    p = cmd(["java", "-jar", JAR, *args]); assert p["code"] in (0, 1), p["stderr"]
    return p["code"], json.loads(p["stdout"])


def network():
    net = {x: cmd(["ip", "-j", *x.split()]) for x in ["link show", "route show", "-6 route show"]}
    net["resolv.conf"] = Path("/etc/resolv.conf").read_text(); (E/"network.json").write_text(json.dumps(net, indent=2))
    links = json.loads(net["link show"]["stdout"])
    check("os.loopback-only", len(links) == 1 and links[0]["ifname"] == "lo" and json.loads(net["route show"]["stdout"]) == [] and json.loads(net["-6 route show"]["stdout"]) == [])
    check("os.dns-loopback", "nameserver 127.0.0.1" in net["resolv.conf"])
    for af, host in [(socket.AF_INET, "192.0.2.1"), (socket.AF_INET6, "2001:db8::1")]:
        with socket.socket(af, socket.SOCK_STREAM) as s:
            s.settimeout(2)
            try: s.connect((host, 443))
            except OSError as e: check("python.deny." + host, e.errno == 101, errno=e.errno)
            else: check("python.deny." + host, False)


def wait_message(page, ending):
    """The status line ends with `ending` (the editor's CSP forbids evaluating strings, so no wait_for_function)."""
    import re
    from playwright.sync_api import expect
    expect(page.locator("#message")).to_have_text(re.compile(re.escape(ending) + "$"), timeout=90000)


def registry(root, keys):
    (root/"identity").mkdir(parents=True)
    lines = [java("identity", "keygen", who, "--out", keys)[1] for who in ("proposer", "approver")]
    (root/"identity/authorized-keys.jsonl").write_text("".join(json.dumps(v) + "\n" for v in lines), encoding="utf-8")
    rules = [{"id": "p", "principal": "proposer", "action": "publish", "target": "mapping-publication", "kind": "mapping-release", "ref": STREAM},
             {"id": "a", "principal": "approver", "action": "approve", "target": "mapping-publication", "kind": "mapping-release", "ref": STREAM}]
    (root/"identity/activation-policy.json").write_text(json.dumps({"version": "1.0.0", "default": "deny", "rules": rules}), encoding="utf-8")


def inputs(name, folder):
    """The scenario's files as a person would hold them: the three source files, the review decision documents in
    review order, and the editor documents with the wire documents the context names."""
    import test_p4f_evidence_builder as eb
    m, carried, wire = eb.scenario(name); folder.mkdir(parents=True, exist_ok=True)
    def put(rel, raw): p = folder/rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(raw); return p
    files = {r: put(f"{r}.json", carried[r]) for r in ("snapshot", "bundle", "profile", "context", "contract", "run")}
    files["decisions"] = [put(f"decisions/{i:02d}.json", d) for i, d in enumerate(carried["decisions"], 1)]
    files["wire"] = [put(f"wire/{i:02d}-{k[0]}.json", b) for i, (k, b) in enumerate(sorted(wire.items()), 1)]
    return files, json.loads(carried["snapshot"])["digest"], carried


def scenario(page, origin, name, store, reg, keys, seen):
    import server, publication as pub, interpretation_sidecar as sc
    files, digest, carried = inputs(name, Path(tempfile.mkdtemp(prefix=name + "-")))
    before = store.read()
    page.goto(origin); page.locator("#counts strong").first.wait_for()
    page.locator('[data-tab="interpretations"]').click()
    if page.locator("#it-start").count(): page.locator("#it-start").click()
    page.locator("#it-import").wait_for()
    for role in ("snapshot", "bundle", "profile"): page.locator(f"#it-{role}").set_input_files(str(files[role]))
    page.locator('#it-import button[type="submit"]').click()
    page.locator(f'[data-it-set="{digest}"]').wait_for()
    check(f"{name}.source-imported", sc.status(store.path)["state"] == "ready" and any(s["snapshot"]["digest"] == digest for s in sc.status(store.path)["sets"]))

    # Issues: the review report and one judge-form decision on an issue outside the adopted closure (g23) or on a node.
    page.locator(f'[data-it-set="{digest}"]').click(); page.locator("#it-explore").wait_for()
    report_button = page.locator('[data-it-report="1"]')
    if report_button.count(): report_button.click(); page.get_by_text("검토 보고").first.wait_for()
    seen[name + ".report"] = page.locator("#view").inner_text()[:2000]
    # The review decision documents form a chain; they go first, and a judge-form decision then appends to it.
    page.locator(f'[data-it-chain="{digest}"]').click(); page.locator("#it-act").wait_for()
    start = sc.status(store.path)["revision"]
    for i, f in enumerate(files["decisions"], 1):
        rev = sc.status(store.path)["revision"]
        page.locator("#it-upload-kind").select_option("decision"); page.locator("#it-upload-doc").set_input_files(str(f))
        page.locator("#it-upload-wire").set_input_files([]); page.locator('#it-upload button[type="submit"]').click()
        wait_message(page, f"sidecar revision {rev + 1}")
    check(f"{name}.decisions-uploaded", sc.status(store.path)["revision"] == start + len(files["decisions"]), decisions=len(files["decisions"]))
    page.locator(f'[data-it-set="{digest}"]').click(); page.locator("#it-explore").wait_for()
    import interpretation_review as irv
    open_issues = [(e["nodeId"], i["target"]) for e in irv.report(store, {"snapshotDigest": digest})["endpoints"] for i in (e.get("issues") or []) if i["status"] == "open"]
    if open_issues:  # g23: hold the first open issue with the judge form; it lies outside the closure the plan pins
        node, target = open_issues[0]; rev = sc.status(store.path)["revision"]
        page.locator(f'[data-it-endpoint="{node}"]').first.click(); page.locator("#it-judge").wait_for()
        page.locator("#it-target").select_option(target["type"] + "|" + target["id"]); page.locator("#it-decision").select_option("hold")
        page.locator("#it-reviewer").fill("screen-reviewer"); page.locator("#it-reason").fill("Held on the screen until the line notes cover it.")
        page.locator('#it-judge button[type="submit"]').click()
        wait_message(page, f"revision {rev + 1}")
        check(f"{name}.judged-on-screen", sc.status(store.path)["revision"] == rev + 1, target=target)
    seen[name + ".openIssues"] = len(open_issues)
    page.locator(f'[data-it-chain="{digest}"]').click(); page.locator("#it-act").wait_for()
    for role, wire in (("context", files["wire"]), ("contract", []), ("run", [])):
        rev = sc.status(store.path)["revision"]
        page.locator("#it-upload-kind").select_option("editor"); page.locator("#it-upload-doc").set_input_files(str(files[role]))
        page.locator("#it-upload-wire").set_input_files([str(w) for w in wire]); page.locator('#it-upload button[type="submit"]').click()
        wait_message(page, f"sidecar revision {rev + 1}")
    contract = json.loads(carried["contract"]); run = json.loads(carried["run"])
    form = page.locator(f'#it-act form.it-plan-form').first
    check(f"{name}.one-contract", page.locator("#it-act form.it-plan-form").count() == 1 and contract["id"] in page.locator("#it-act").inner_text())
    form.locator(".it-plan-id").fill(f"plans/screen-{name}")
    form.locator(".it-plan-run").select_option(label=next(o for o in form.locator(".it-plan-run option").all_inner_texts() if run["id"] in o))
    form.locator('button[type="submit"]').click()
    page.locator(f'#it-act tr[data-it-plan="plans/screen-{name}"] [data-it-adopt]').wait_for()
    check(f"{name}.plan-candidate", "후보" in page.locator(f'#it-act tr[data-it-plan="plans/screen-{name}"]').inner_text())

    page.locator(f'#it-act tr[data-it-plan="plans/screen-{name}"] [data-it-adopt]').click(); page.locator("#it-adopted").wait_for()
    after = store.read(); records = after["workspace"].get("interpretationAdoptions") or []
    check(f"{name}.adopted-once", after["revision"] == before["revision"] + 1 and len(records) == len(before["workspace"].get("interpretationAdoptions") or []) + 1
          and records[-1]["plan"]["id"] == f"plans/screen-{name}", revision=after["revision"])
    mapping = next(g["id"] for g in records[-1]["generated"] if g["kind"] == "mapping-set")
    check(f"{name}.badge-revision", page.locator("#revision").inner_text().endswith(str(after["revision"])))

    page.locator('[data-it-to-submission="1"]').click(); page.locator("#submission-form").wait_for()
    picked = page.eval_on_selector("#submission-mapping", "s => [...s.selectedOptions].map(o => o.value)")
    check(f"{name}.mapping-preselected", picked == [mapping], picked=picked)
    sid = f"screen-{name}"
    page.locator("#submission-id").fill(sid); page.locator("#submission-stream").fill(STREAM); page.locator("#submission-by").fill("proposer")
    page.locator('#submission-form button[type="submit"]').click()
    page.locator(f'[data-submission-refresh="{sid}"]').wait_for()
    row = json.loads(next(b for i, b in sqlite3.connect(store.path).execute("SELECT id, body FROM mapping_submissions") if i == sid))
    folder = Path(row["path"]); proposal = json.loads((folder/"proposal.json").read_bytes())
    check(f"{name}.proposal-2.29.0", proposal["schemaVersion"] == "2.29.0" and (folder/"interpretation/0.json").is_file() and row["preflightFindings"] == [],
          findings=row["preflightFindings"])
    page.locator(f'[data-submission-refresh="{sid}"]').click(); page.get_by_text("승인 대기").first.wait_for()
    row = json.loads(next(b for i, b in sqlite3.connect(store.path).execute("SELECT id, body FROM mapping_submissions") if i == sid))
    check(f"{name}.bifrost-accepted", row["validation"]["accepted"] and row["validation"]["proposalSha256"] == row["proposalSha256"], findings=row["validation"]["findings"])
    rc, ap = java("mapping", "approve", reg, folder, f"approval-{name}", "--by", "proposer", "--by-key", keys/"proposer.key",
                  "--approved-by", "approver", "--approved-by-key", keys/"approver.key")
    check(f"{name}.signed-approval", rc == 0 and ap["kind"] == "mapping-approval", kind=ap.get("kind"))
    rc, rel = java("mapping", "publish", reg, folder, f"rel-{name}", "1.0.0", "--approval", f"approval-{name}")
    check(f"{name}.published", rc == 0, kind=rel.get("kind"))
    page.locator(f'[data-submission-refresh="{sid}"]').click(); page.get_by_text("릴리스 발행됨").first.wait_for()
    payload = reg/f"mappings/releases/rel-{name}/1.0.0/payload"
    check(f"{name}.payload-is-the-bundle", json.loads((payload/"interpretation/0.json").read_bytes())["schemaVersion"] == "2.29.0"
          and sha((payload/"proposal.json").read_bytes()) == sha((folder/"proposal.json").read_bytes()))
    page.screenshot(path=str(E/f"{name}-submission.png"), full_page=True)


def main():
    with tarfile.open("/input/package.tar") as t: t.extractall("/work", filter="data")
    os.chdir(R); sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
    check("input.driver-matches-archive", Path("/input/accept.py").read_bytes() == (R/"scripts/adoption-screen/accept.py").read_bytes())
    declared = json.loads(Path("/input/jar.json").read_text(encoding="utf-8"))
    check("jar.sha256", sha(JAR.read_bytes()) == declared["sha256"], **declared)
    network()
    import server, test_p4f_adoption216_api as api
    from playwright.sync_api import sync_playwright
    errors = []; requests = []; seen = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"])
        for name in SCENARIOS:
            work = Path(f"/work/run/{name}"); reg = work/"registry"; k = work/"keys"; registry(reg, k)
            store = server.Store(work/"editor.sqlite3"); store.migrate(0, {}); store.save(1, api.pre_workspace(name, "none", {}))
            http = server.make_server(store, 0, JAR, reg); threading.Thread(target=http.serve_forever, daemon=True).start()
            origin = "http://127.0.0.1:" + str(http.server_port)
            context = browser.new_context(viewport={"width": 1500, "height": 1100})
            if name == SCENARIOS[0]:
                probe = context.new_page()
                try: probe.goto("http://192.0.2.1:443/", timeout=10000)
                except Exception as e: check("browser.deny.192.0.2.1", "ERR_" in str(e), error=str(e)[:200])
                else: check("browser.deny.192.0.2.1", False)
                finally: probe.close()
            page = context.new_page(); page.set_default_timeout(90000)
            page.on("pageerror", lambda e: errors.append(str(e))); page.on("request", lambda r, o=origin: requests.append((o, r.method, r.url)))
            page.on("dialog", lambda d: (errors.append("dialog " + d.type), d.dismiss()))
            page.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective))")
            scenario(page, origin, name, store, reg, k, seen)
            check(f"{name}.no-policy-violations", not page.evaluate("window.__csp"))
            context.close(); http.shutdown(); http.server_close()
        browser.close()
    (E/"screens.json").write_text(json.dumps(seen, ensure_ascii=False, indent=2), encoding="utf-8")
    check("browser.no-script-errors", not errors, errors=errors)
    check("browser.only-loopback", all(u.startswith(o) or u.startswith("blob:") or u.startswith("data:") or u == "http://192.0.2.1:443/" for o, _, u in requests), requests=len(requests))
    writes = sorted({(m, u[len(o):].split("?")[0]) for o, m, u in requests if u.startswith(o + "/api/") and m != "GET"})
    check("browser.writes", writes, writes=writes)
    report["passed"] = True; save()


if __name__ == "__main__":
    try: main()
    except BaseException:
        report["error"] = traceback.format_exc(); save(); print(report["error"], flush=True); sys.exit(1)
