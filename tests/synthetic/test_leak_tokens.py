"""M820 (analyses/M820_spec.md Rev 2): parity test of the shared leaked-token pattern (Python side; the JavaScript side is test_leak_tokens.js). Both read tests/leak_token_cases.json and leak_tokens.json."""
import json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
os.chdir(ROOT)
fails = []
def ok(name, cond, extra=""):
    print(("  ok: " if cond else "FAIL: ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        fails.append(name)

spec = json.load(open("leak_tokens.json", encoding="utf-8"))
cases = json.load(open(os.path.join("tests", "leak_token_cases.json"), encoding="utf-8"))
rx = re.compile(spec["pattern"])
ok("the pattern file has no flags (Python re.compile(pattern) and JavaScript new RegExp(pattern) agree)", spec["flags"] == "")
ok("prose contexts from the rendered dumps are not flagged (%d)" % len(cases["prose"]), all(not rx.search(s) for s in cases["prose"]), [s for s in cases["prose"] if rx.search(s)])
ok("leak shapes are flagged (%d)" % len(cases["leak"]), all(rx.search(s) for s in cases["leak"]), [s for s in cases["leak"] if not rx.search(s)])
ok("documented known gaps are not flagged by design (%d)" % len(cases["knownGap"]), all(not rx.search(s) for s in cases["knownGap"]), [s for s in cases["knownGap"] if rx.search(s)])
p = spec["pattern"]
ok("the pattern holds omega U+03A9, degree U+00B0 and en dash U+2013 (no mojibake)", "Ω" in p and "°" in p and "–" in p and not re.search("Î|Â|â€", p))
sg = open("semantic_gate.py", encoding="utf-8").read()
ok("semantic_gate.py loads the shared pattern (no inline copy of the leaked-token regex)", 'leak_tokens.json' in sg and 'LEAK = re.compile(json.load(' in sg and not re.search(r'LEAK = re\.compile\(r"', sg))
rc = open("release_check.py", encoding="utf-8").read()
ok("release_check.py copies leak_tokens.json and leak_tokens.js into the clean tree", '"leak_tokens.json"' in rc and '"leak_tokens.js"' in rc)
print("test_leak_tokens: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
