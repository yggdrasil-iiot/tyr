"""P4-F C5b: isolated browser acceptance of the interpretation chain screen (fixtures/solution-intake/chain-1/RULES.md,
docs/P4-F-C5B-CHAIN-SCREEN.md).

Runs inside `docker run --network none` (run.ps1): a real headless Chromium drives the editor served from the same network
namespace. The stored documents are written first through the same HTTP API the cases use (a g211 set with its decisions,
two semantic contexts, two generation contracts, two virtual runs and two conversion plans: one candidate, one blocked by
losses). The browser then opens the chain of that snapshot, compares the screen with the three downloaded files and
checks that nothing was written. Every check is recorded in /evidence/chain-screen-results.json. No socket patch, proxy
or browser route stands in for the isolation.
"""
import base64, hashlib, json, os, socket, sqlite3, subprocess, sys, tarfile, threading, traceback
from pathlib import Path

E = Path("/evidence"); R = Path("/work/tyr")
report = {"passed": False, "checks": [], "scope": "synthetic fixtures only; no device, SQL or write execution"}
SECTIONS = ["pins", "contracts", "meaning", "runs", "plans", "damaged"]
PUTS = {"/api/interpretations-chain"}  # the only non-GET call the screen may make: a read-only report


def save(): (E/"chain-screen-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def check(id, ok, **details):
    print(id, bool(ok), flush=True); report["checks"].append(dict(id=id, passed=bool(ok), **details)); save(); assert ok, (id, details)


def cmd(args): p = subprocess.run(args, capture_output=True, text=True); return {"code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}


def dump(p):
    with sqlite3.connect(f"file:{p}?mode=ro", uri=True) as c: return hashlib.sha256("\n".join(c.iterdump()).encode()).hexdigest()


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


def main():
    with tarfile.open("/input/package.tar") as t: t.extractall("/work", filter="data")
    os.chdir(R); sys.path[:0] = [str(R/"backend"), str(R/"scripts")]
    check("input.driver-matches-archive", Path("/input/accept.py").read_bytes() == (R/"scripts/chain-screen/accept.py").read_bytes())
    network()
    import server, interpretation_sidecar as sc
    import generate_sidecar_4_plans as gp, test_p4f_chain1 as tc, test_p4f_sidecar4 as t4, test_p4f_sidecar4_plans as tp
    from playwright.sync_api import sync_playwright, expect

    # Stored documents, through the HTTP API: recipe-a with a passed run and a candidate plan, count with a run and a plan
    # blocked by losses.
    steps = gp.CHAIN + [gp.E(gp.CTX_C, "e4", gp.R1), gp.E(gp.REC_C, "e5", gp.R1 + 1), gp.E(gp.RUN_C, "e6", gp.R1 + 2),
                        gp.P("p1", gp.R1 + 3, "plans/count", gp.REC_C, gp.RUN_C), gp.P("p2", gp.R1 + 4, gp.A, gp.REC_A, gp.RUN_A)]
    seen = tp.run_case({"steps": steps})
    check("seed.stored", all(s["http"] == 200 for s in seen), steps=[[s["op"], s["http"], s.get("code")] for s in seen])
    db = tp.ROOT/"a"/"editor.sqlite3"; side = sc.path(db); digest = t4.snapshot_digest("g211")
    workspace, sidecar = dump(db), dump(side); revision = sc.status(db)["revision"]
    http = server.make_server(server.Store(db), 0); threading.Thread(target=http.serve_forever, daemon=True).start()
    origin = "http://127.0.0.1:" + str(http.server_port); errors = []; requests = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"])
        context = browser.new_context(viewport={"width": 1500, "height": 1100}, accept_downloads=True)
        probe = context.new_page()
        try: probe.goto("http://192.0.2.1:443/", timeout=10000)
        except Exception as e: check("browser.deny.192.0.2.1", "ERR_" in str(e), error=str(e)[:200])
        else: check("browser.deny.192.0.2.1", False)
        finally: probe.close()

        page = context.new_page(); page.set_default_timeout(60000)
        page.on("pageerror", lambda e: errors.append(str(e))); page.on("request", lambda r: requests.append((r.method, r.url)))
        page.add_init_script("window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.sourceFile + ':' + e.lineNumber))")
        page.goto(origin); page.locator('[data-tab="interpretations"]').click()
        page.locator(f'[data-it-chain="{digest}"]').click(); page.locator('#it-chain-doc [data-it-chain-section="damaged"]').wait_for()
        page.screenshot(path=str(E/"chain.png"), full_page=True)
        screen = page.evaluate("""() => { const box = document.getElementById('it-chain-doc');
            return {paragraphs: [...box.querySelectorAll(':scope > p')].map(p => p.textContent),
                    tables: Object.fromEntries([...box.querySelectorAll(':scope > section')].map(s => [s.dataset.itChainSection,
                        [...s.querySelectorAll('tr')].map(r => [...r.children].map(c => c.textContent))])),
                    buttons: [...document.getElementById('it-chain').querySelectorAll('button')].map(b => b.dataset.itChainReturn || b.textContent)}; }""")
        statement = screen["paragraphs"][0] if screen["paragraphs"] else ""
        check("browser.chain-statement", all(x in statement for x in ("Bifrost 승인이 아니다", "제품 동등성이 아니다", "의미 문맥의 확인 기록으로만", "2.29.0 제안으로 전달")), statement=statement)
        check("browser.chain-sections", list(screen["tables"]) == SECTIONS, sections=list(screen["tables"]))
        check("browser.chain-read-only-controls", screen["buttons"] == ["html", "xlsx", "json"], buttons=screen["buttons"])

        files = {}
        for fmt in ("html", "xlsx", "json"):
            with page.expect_download() as dl: page.locator(f'[data-it-chain-return="{fmt}"]').click()
            dl.value.save_as(str(E/dl.value.suggested_filename)); files[fmt] = Path(dl.value.path()).read_bytes()
        html = files["html"].decode("utf-8"); doc = tc.page(html); model = json.loads(files["json"].decode("utf-8"))
        check("browser.screen-equals-html", screen["tables"] == doc.tables and screen["paragraphs"][:2] == doc.paragraphs[:2])
        check("browser.xlsx-equals-html", {k: v for k, v in tc.workbook(files["xlsx"]).items() if k != "info"} == doc.tables)
        check("browser.html-names-json", f"JSON 보고서 sha256 {hashlib.sha256(files['json']).hexdigest()}" in html and "<script" not in html.lower())
        plans = {p["plan"]["id"]: p for x in model["contracts"] for p in x["plans"]}
        check("browser.candidate-and-blocked", plans[gp.A]["status"] == "candidate" and plans[gp.A]["blockers"] == []
              and plans["plans/count"]["status"] == "blocked" and any(b.startswith("interpretation-loss:") for b in plans["plans/count"]["blockers"]),
              plans={k: [p["status"], p["blockers"]] for k, p in plans.items()})
        check("browser.not-approval-not-adoption", model["scope"] == {"approval": "not-requested", "adoption": "explicit-one-candidate", "submission": "one-adoption-2.29.0", "virtualRuns": "in-scope-cases-only"})
        period = [r for r in screen["tables"]["meaning"][1:] if r[2] == "period"]
        check("browser.meaning-from-confirmation", period and all(r[4] == "unknown" and r[3] == "-" for r in period), period=period)
        csp = page.evaluate("window.__csp")
        context.close(); browser.close()
    http.shutdown(); http.server_close()
    check("browser.no-script-errors", not errors, errors=errors)
    check("browser.no-policy-violations", not csp, violations=csp)
    check("browser.only-loopback", all(u.startswith(origin) or u.startswith("blob:") or u == "http://192.0.2.1:443/" for _, u in requests), requests=len(requests))
    api = sorted({(m, u[len(origin):].split("?")[0]) for m, u in requests if u.startswith(origin + "/api/")})
    check("browser.reads-only", any(x == ("PUT", "/api/interpretations-chain") for x in api) and all(m == "GET" or path in PUTS for m, path in api), api=api)
    check("sidecar.unchanged", dump(side) == sidecar and sc.status(db)["revision"] == revision)
    check("sqlite.workspace-unchanged", dump(db) == workspace)
    report["passed"] = True; save()


if __name__ == "__main__":
    try: main()
    except BaseException:
        report["error"] = traceback.format_exc(); save(); print(report["error"], flush=True); sys.exit(1)
