"""P4-F B4b: isolated browser acceptance of the interpretation screens (fixtures/solution-intake/revision-screen-1/RULES.md section 3).

Runs inside `docker run --network none` (run.ps1): a real headless Chromium drives the editor served from the same network
namespace. It follows the end condition of plan stage B on an empty workspace and records every check in
/evidence/revision-screen-results.json. No socket patch, proxy or browser route stands in for the isolation.
"""
import hashlib, json, os, socket, sqlite3, subprocess, sys, tarfile, threading, traceback
from pathlib import Path

E = Path("/evidence"); R = Path("/work/tyr")
report = {"passed": False, "checks": [], "scope": "synthetic fixtures only; no device, SQL or write execution"}


def save(): (E/"revision-screen-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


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
    check("input.driver-matches-archive", Path("/input/accept.py").read_bytes() == (R/"scripts/revision-screen/accept.py").read_bytes())
    network()
    import server, interpretation_sidecar as sc
    from playwright.sync_api import sync_playwright, expect
    F = R/"fixtures/solution-intake"; FILES = {"snapshot": "interpretation-snapshot.json", "bundle": "source-bundle.json", "profile": "interpretation-profile.json"}
    SETS = {"kepware": "synthetic-1.1.0/synthetic-kepware-like", "s1": "mimir-1.1.0/valid/pio-like", "address": "revision-1.1.0/02-address-change/s2", "rename": "revision-1.1.0/03-rename/s2"}
    digest = {k: json.loads((F/v/FILES["snapshot"]).read_text(encoding="utf-8"))["digest"] for k, v in SETS.items()}
    db = E/"editor.sqlite3"; server.Store(db); workspace = dump(db)

    def serve():
        http = server.make_server(server.Store(db), 0); threading.Thread(target=http.serve_forever, daemon=True).start()
        return http, "http://127.0.0.1:" + str(http.server_port)

    http, origin = serve(); errors = []; requests = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"])
        context = browser.new_context(viewport={"width": 1500, "height": 1100}, accept_downloads=True)

        def page_at(origin):
            page = context.new_page(); page.set_default_timeout(60000)
            page.on("pageerror", lambda e: errors.append(str(e))); page.on("request", lambda r: requests.append(r.url))
            page.goto(origin); page.locator('[data-tab="interpretations"]').click(); return page

        probe = context.new_page()
        try: probe.goto("http://192.0.2.1:443/", timeout=10000)
        except Exception as e: check("browser.deny.192.0.2.1", "ERR_" in str(e), error=str(e)[:200])
        else: check("browser.deny.192.0.2.1", False)
        finally: probe.close()

        page = page_at(origin)
        page.locator("#it-start").click(); page.locator('[data-it-entry="definition"]').wait_for()
        check("browser.entry-points", page.locator("[data-it-entry]").count() == 4 and sc.status(db)["state"] == "ready")

        def imp(name):
            page.locator('[data-it-entry="definition"]').click()
            for role, f in FILES.items(): page.locator("#it-" + role).set_input_files(str(F/SETS[name]/f))
            with page.expect_response(lambda r: r.url.endswith("/api/interpretations-import")) as rr: page.locator('#it-import button[type="submit"]').click()
            assert rr.value.status == 200, rr.value.text(); page.locator(f'[data-it-set="{digest[name]}"]').wait_for()

        def judge(target, decision, reason):
            page.locator("#it-target").select_option(target); page.locator("#it-decision").select_option(decision)
            page.locator("#it-reviewer").fill("reviewer-a"); page.locator("#it-reason").fill(reason); page.locator("#it-evidence").fill("site sheet 4, row 12")
            with page.expect_response(lambda r: r.url.endswith("/api/interpretations-report")):  # the screen reloads the view after a judgement
                with page.expect_response(lambda r: r.url.endswith("/api/interpretations-judge")) as rr: page.locator('#it-judge button[type="submit"]').click()
            assert rr.value.status == 200, rr.value.text(); expect(page.locator("#message")).to_contain_text("판단을 기록했습니다"); page.locator("#it-judge").wait_for()

        # Definition from one configuration: import, explore a final tag, hold its issue, return the definition.
        imp("kepware"); page.locator(f'[data-it-set="{digest["kepware"]}"]').click(); page.locator('[data-it-endpoint="n.k-alias"]').first.click()
        page.locator("#it-judge").wait_for(); judge("issue|u.k-alias", "hold", "Alias target is not in the export; held until the site sheet is checked.")
        held = page.locator("#it-explore").inner_text(); check("browser.final-tag-issue-held", "보류" in held and "u.k-alias" in held)
        page.locator("[data-it-back]").first.click(); expect(page.locator("#it-explore h2").first).to_have_text("최종 태그"); page.locator("[data-it-report]").click()
        with page.expect_download() as dl: page.locator('[data-it-return="html"]').click()
        html = Path(dl.value.path()).read_text(encoding="utf-8"); dl.value.save_as(str(E/"definition.html"))
        check("browser.definition-returned", "u.k-alias" in html and "Alias target is not in the export" in html and "<script" not in html.lower())
        page.screenshot(path=str(E/"report.png"), full_page=True)

        # Reopen: a new server on the same files shows the same decisions, evidence and unresolved items.
        def endpoint_text(page):
            page.locator(f'[data-it-set="{digest["kepware"]}"]').click(); page.locator('[data-it-endpoint="n.k-alias"]').first.click(); page.locator("#it-judge").wait_for()
            text = page.locator("#it-explore").inner_text()
            page.locator("[data-it-back]").first.click(); expect(page.locator("#it-explore h2").first).to_have_text("최종 태그"); page.locator("[data-it-report]").click()
            return text + "\n----\n" + page.locator("#it-explore").inner_text()
        before = endpoint_text(page); page.close(); http.shutdown(); http.server_close()
        http, origin = serve(); page = page_at(origin); after = endpoint_text(page)
        (E/"reopen-before.txt").write_text(before, encoding="utf-8"); (E/"reopen-after.txt").write_text(after, encoding="utf-8")
        check("browser.reopen-same-review", before == after and "site sheet 4, row 12" in after)

        # Revision: judge on S1, import S2 with a changed address, compare, transfer, re-review.
        imp("s1"); page.locator(f'[data-it-set="{digest["s1"]}"]').click(); page.locator('[data-it-endpoint="n.line1-temp"]').first.click(); page.locator("#it-judge").wait_for()
        judge("node|n.line1-temp", "hold", "Temperature tag held until its address is confirmed.")
        imp("address"); imp("rename")
        page.locator('[data-it-entry="revision"]').click(); page.locator("#it-rev-from").select_option(digest["s1"]); page.locator("#it-rev-to").select_option(digest["address"])
        with page.expect_response(lambda r: r.url.endswith("/api/interpretations-revision")) as rr: page.locator('#it-rev button[type="submit"]').click()
        check("browser.revision-keys", rr.value.status == 200 and rr.value.json()["onlyInFrom"] == [] and rr.value.json()["blocked"] is None)
        page.locator("#it-tr-reviewer").fill("reviewer-a"); page.locator("#it-tr-reason").fill("Second export of the same synthetic site.")
        rev = sc.status(db)["revision"]
        with page.expect_response(lambda r: r.url.endswith("/api/interpretations-transfer")) as rr: page.locator('#it-transfer button[type="submit"]').click()
        check("browser.transfer-stored", rr.value.status == 200 and sc.status(db)["revision"] == rev + 1)
        page.locator("#it-rereview").wait_for(); text = page.locator("#it-rereview").inner_text()
        check("browser.changed-dependency-re-review", "재검토" in text and "n2.line1-temp" in text, reReview=text)
        page.screenshot(path=str(E/"revision.png"), full_page=True)
        page.locator('[data-it-goto="node|n2.line1-temp"]').click(); page.locator("#it-judge").wait_for()
        expect(page.locator("#it-explore h2").first).to_contain_text("n2.line1-temp")
        judge("node|n2.line1-temp", "confirm", "Address change checked against the site sheet.")
        check("browser.re-reviewed-on-s2", "확인" in page.locator("#it-explore").inner_text())

        # A rename is carried only with the reviewer's mapping.
        page.locator('[data-it-entry="revision"]').click(); page.locator("#it-rev-to").select_option(digest["rename"])
        with page.expect_response(lambda r: r.url.endswith("/api/interpretations-revision")) as rr: page.locator('#it-rev button[type="submit"]').click()
        keys = rr.value.json(); check("browser.rename-keys", [k["nativeId"] for k in keys["onlyInFrom"]] == ["Line1.Temp"] and [k["nativeId"] for k in keys["onlyInTo"]] == ["Line1.Temperature"])
        page.locator('[data-it-add="map"]').click(); page.locator(".it-map-reason").fill("Renamed in the second export, same address.")
        page.locator("#it-tr-reviewer").fill("reviewer-a"); page.locator("#it-tr-reason").fill("Second export of the same synthetic site.")
        with page.expect_response(lambda r: r.url.endswith("/api/interpretations-transfer")) as rr: page.locator('#it-transfer button[type="submit"]').click()
        out = rr.value.json(); check("browser.rename-mapped-carried", rr.value.status == 200 and out["verdicts"] and all(v["verdict"] == "carried" for v in out["verdicts"]), status=rr.value.status, reply=out)

        # Two sources side by side: nothing is paired.
        page.locator('[data-it-entry="two"]').click(); page.locator("#it-two-left").select_option(digest["kepware"]); page.locator("#it-two-right").select_option(digest["s1"])
        page.locator('#it-two button[type="submit"]').click(); page.locator("#it-two-result").wait_for()
        check("browser.two-sources", page.locator("[data-it-side]").count() == 2 and "n.k-alias" in page.locator("#it-two-result").inner_text())
        page.screenshot(path=str(E/"two-sources.png"), full_page=True)
        context.close(); browser.close()
    http.shutdown(); http.server_close()
    check("browser.no-script-errors", not errors, errors=errors)
    check("browser.only-loopback", all(u.startswith(origin.rsplit(":", 1)[0]) or u.startswith("blob:") or u == "http://192.0.2.1:443/" for u in requests), requests=len(requests))
    check("sqlite.workspace-unchanged", dump(db) == workspace)
    report["passed"] = True; save()


if __name__ == "__main__":
    try: main()
    except BaseException:
        report["error"] = traceback.format_exc(); save(); print(report["error"], flush=True); sys.exit(1)
