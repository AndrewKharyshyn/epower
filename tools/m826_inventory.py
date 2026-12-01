"""M826 (analyses/M826_spec.md Rev 2): script-written inventory of the leaf-level leaked-token candidates. Reads tabtext/_leaf_candidates.json (node dump_tabs.js first).
Writes analyses/M826_inventory.json (element and state counts, the leaves that contain each word with their shortest lengths, the L1 / L1-node / L2 hits, the Python-origin token hits and the prose samples)
and, with --write-cases, the `leafProse` list of tests/leak_token_cases.json (verbatim shortest prose leaves). Usage: python tools/m826_inventory.py [--write-cases]"""
import collections, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import leaf_leaks as L

doc = json.load(open(os.path.join("tabtext", "_leaf_candidates.json"), encoding="utf-8"))
WORDS = ("NaN", "undefined", "Infinity", "null")
PY = ("nan", "None", "inf", "-inf")
leaves = {}
for c in doc["candidates"]:
    leaves.setdefault(c["text"], set()).add((c["tab"], c["mode"]))
by_word = {w: [] for w in WORDS}
for t in leaves:
    for w in WORDS:
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(w) + r"(?![A-Za-z0-9_])", t):
            by_word[w].append(t)
py_hits = {w: sum(1 for c in doc["candidates"] if L.norm(c["text"]) == w or any(L.norm(n) == w for n in c["nodeTexts"])) for w in PY}
flagged = [(L.leaf_flag(c["text"], c["nodeTexts"]), c["tab"], c["mode"], c["text"][:80]) for c in doc["candidates"] if L.leaf_flag(c["text"], c["nodeTexts"])]
inv = {"spec": "analyses/M826_spec.md Rev 2", "source": "tabtext/_leaf_candidates.json (dump_tabs.js)", "statesScanned": doc["statesScanned"], "elementsScanned": doc["elementsScanned"], "candidateLeavesRaw": len(doc["candidates"]), "candidateLeavesDistinct": len(leaves),
       "wordLeaves": {w: {"nDistinctLeaves": len(v), "shortestLengths": sorted(len(x) for x in v)[:5], "shortest": sorted(v, key=len)[:3]} for w, v in by_word.items()},
       "ruleHits": {"L1_or_L1node_or_L2": len(flagged), "examples": flagged[:5]}, "pythonOriginTokenHits": py_hits,
       "pythonOriginTokensIncluded": all(v == 0 for v in py_hits.values()),
       "proseSamples": sorted({x for w in ("NaN", "undefined", "Infinity") for x in sorted(by_word[w], key=len)[:3]} | set(sorted(by_word["null"], key=len)[:3]), key=len)}
with open(os.path.join("analyses", "M826_inventory.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(inv, f, ensure_ascii=False, indent=1)
print(json.dumps({k: inv[k] for k in ("statesScanned", "elementsScanned", "candidateLeavesDistinct", "pythonOriginTokenHits", "pythonOriginTokensIncluded")}), "ruleHits", len(flagged))
for w in WORDS:
    print(w, inv["wordLeaves"][w]["nDistinctLeaves"], inv["wordLeaves"][w]["shortestLengths"])
if "--write-cases" in sys.argv:
    p = os.path.join("tests", "leak_token_cases.json")
    cases = json.load(open(p, encoding="utf-8"))
    cases["leafProse"] = [s[:400] for s in inv["proseSamples"]]
    cases["leafLeak"] = ["NaN", "undefined", "Infinity", "-Infinity", "null", "[object Object]", "Invalid Date", "share NaN%", "Loaded spread NaN mV.", "ratio NaN (", "p=NaN,", "(NaN%", "Rate: undefined", "x Infinity y"]
    cases["leafLeakNodeText"] = [["Share ", "NaN", "% of drives and a long sentence that goes on for more than sixty characters so that only the single node rule applies"]]
    cases["leafKnownGap"] = ["Valueundefined", "RatioNaN%", "cell_NaN_total"]
    json.dump(cases, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    print("wrote cases:", {k: len(v) for k, v in cases.items() if isinstance(v, list)})
