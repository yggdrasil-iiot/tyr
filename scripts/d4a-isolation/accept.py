"""P4-F D4a: the D-stage and regression test modules run inside `docker run --network none` (run.ps1).

The container has no network interface but loopback; this is recorded first, with socket attempts that must fail. The
modules then run one by one as separate processes (for test_a07 and test_p6 only the storage tests the trace names: their
contract tests read documents and the Bifrost source tree, which the package does not carry), with two Bifrost gates jars mounted read-only: one built with 2.29.0
support (TYR_BIFROST_JAR) and one built before it (TYR_BIFROST_JAR_PRE229). A module passes only when it ran at least
one test, reported OK and skipped none. Every check and each module's output are written under /evidence. No socket
patch or proxy stands in for the isolation.
"""
import hashlib, json, os, re, socket, subprocess, sys, tarfile, traceback
from pathlib import Path

E = Path("/evidence"); R = Path("/work/tyr")
JARS = {"TYR_BIFROST_JAR": Path("/input/bifrost-gates.jar"), "TYR_BIFROST_JAR_PRE229": Path("/input/bifrost-pre229.jar")}
MODULES = ["test_p4f_sidecar1", "test_p4f_sidecar2", "test_p4f_sidecar4", "test_p4f_sidecar4_plans", "test_a07.StorageAPI", "test_p6.Adapter.test_reopen",
           "test_p6.Adapter.test_duplicate_id_conflict", "test_p6.Adapter.test_additive_table_preserves_workspace",
           "test_ty02_publication", "test_p4f_d0_adoption", "test_p4f_evidence229", "test_p4f_evidence_builder",
           "test_p4f_adoption216", "test_p4f_submission229", "test_p4f_d4a_regression",
           "test_p4f_adoption216_api"]
report = {"passed": False, "checks": [], "modules": {}, "scope": "synthetic fixtures only; no device, SQL or write execution"}


def save(): (E/"d4a-isolation-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def check(id, ok, **details):
    print(id, bool(ok), flush=True); report["checks"].append(dict(id=id, passed=bool(ok), **details)); save(); assert ok, (id, details)


def cmd(args): p = subprocess.run(args, capture_output=True, text=True); return {"code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}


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
    p = subprocess.run(["java", "-version"], capture_output=True, text=True)
    check("java.present", p.returncode == 0, version=p.stderr.strip().splitlines()[:1])


def main():
    with tarfile.open("/input/package.tar") as t: t.extractall("/work", filter="data")
    os.chdir(R)
    check("input.driver-matches-archive", Path("/input/accept.py").read_bytes() == (R/"scripts/d4a-isolation/accept.py").read_bytes())
    network()
    declared = json.loads(Path("/input/jars.json").read_text(encoding="utf-8"))
    for var, path in JARS.items():
        check("jar." + var, path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == declared[var]["sha256"], **declared[var])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **{k: str(v) for k, v in JARS.items()})
    for m in MODULES:
        p = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", m], cwd=R/"scripts", env=env, capture_output=True, text=True, timeout=3600)
        (E/f"{m}.log").write_text(p.stdout + p.stderr, encoding="utf-8")
        tail = p.stderr.strip().splitlines()
        ran = next((int(x) for x in re.findall(r"^Ran (\d+) tests? in", p.stderr, re.M)), 0)
        skipped = sum(1 for line in p.stderr.splitlines() if re.search(r"\.\.\. skipped", line))
        report["modules"][m] = {"exit": p.returncode, "ran": ran, "skipped": skipped, "last": tail[-1] if tail else ""}
        check("module." + m, p.returncode == 0 and ran > 0 and skipped == 0 and tail and tail[-1] == "OK", **report["modules"][m])
    report["passed"] = True; save()


if __name__ == "__main__":
    try: main()
    except BaseException:
        report["error"] = traceback.format_exc(); save(); print(report["error"], flush=True); sys.exit(1)
