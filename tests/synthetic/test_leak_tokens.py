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
# M826 (analyses/M826_spec.md Rev 2): leaf-level rules, Python mirror
sys.path.insert(0, os.path.join(ROOT, "tools"))
import leaf_leaks as LL
ok("leaf prose is not flagged (%d)" % len(cases["leafProse"]), all(LL.leaf_flag(x, [x]) is None for x in cases["leafProse"]), [x for x in cases["leafProse"] if LL.leaf_flag(x, [x])])
ok("leaf leak shapes are flagged (%d)" % len(cases["leafLeak"]), all(LL.leaf_flag(x, [x]) for x in cases["leafLeak"]), [x for x in cases["leafLeak"] if not LL.leaf_flag(x, [x])])
ok("a single text node equal to a token in a long leaf is flagged (L1node)", all(LL.leaf_flag("".join(n), n) == "L1node" for n in cases["leafLeakNodeText"]))
ok("glued tokens remain documented gaps", all(LL.leaf_flag(x, [x]) is None for x in cases["leafKnownGap"]))
ok("the M820 pattern still misses the M820 knownGap strings; L2 catches those with the token as a whole word",
   all(not rx.search(x) for x in cases["knownGap"]) and all(LL.leaf_flag(x, [x]) == "L2" for x in ["Loaded spread NaN mV.", "share NaN%", "(NaN%", "ratio NaN (", "p=NaN,"]) and all(LL.leaf_flag(x, [x]) is None for x in ["Valueundefined", "RatioNaN%"]))
ok("whitespace runs are collapsed before the exact rule", LL.leaf_flag("  NaN \n ", ["  NaN \n "]) == "L1")
ok("length in code points: 60 checked, 61 not (L2)", LL.leaf_flag("x" * 50 + " NaN " + "y" * 5, []) == "L2" and LL.leaf_flag("x" * 57 + " NaN " + "y" * 5, []) is None)
ok("the gate fails on a missing or empty candidate document, a scanned state without a dump, and a flagged leaf",
   not LL.check_candidates(None, [])[0] and not LL.check_candidates({"statesScanned": 0, "states": [], "elementsScanned": 5, "candidates": []}, [])[0]
   and not LL.check_candidates({"statesScanned": 1, "states": ["a__all"], "elementsScanned": 0, "candidates": []}, ["a__all"])[0]
   and not LL.check_candidates({"statesScanned": 1, "states": ["a__all"], "elementsScanned": 5, "candidates": []}, ["b__all"])[0]
   and not LL.check_candidates({"statesScanned": 1, "states": ["a__all"], "elementsScanned": 5, "candidates": [{"tab": "a", "mode": "all", "text": "NaN", "nodeTexts": ["NaN"]}]}, ["a__all"])[0]
   and LL.check_candidates({"statesScanned": 1, "states": ["a__all"], "elementsScanned": 5, "candidates": [{"tab": "a", "mode": "all", "text": "is NaN for this leg and a long validity sentence beyond sixty characters", "nodeTexts": []}]}, ["a__all"])[0])
inv = json.load(open(os.path.join("analyses", "M826_inventory.json"), encoding="utf-8"))
ok("the Python-origin tokens are in L1 only because the inventory shows zero hits", inv["pythonOriginTokensIncluded"] is True and len(spec["leaf"]["l1PythonTokens"]) == 4 and inv["ruleHits"]["L1_or_L1node_or_L2"] == 0)
ok("the semantic gate applies the leaf rules in Python to the dump_tabs candidates", "import leaf_leaks" in sg and "_leaf_candidates.json" in sg and "check_candidates" in sg)
print("test_leak_tokens: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
