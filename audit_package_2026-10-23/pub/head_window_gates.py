"""Locate the spec-hash records that tools/*_gate / regen_std / zero_fuel look for inside a CHANGELOG head window. Read-only.
Usage: python head_window_gates.py <repo_root>  -> head_window_gates.json"""
import json, os, sys
root = sys.argv[1]
c = open(os.path.join(root, "CHANGELOG.md"), encoding="utf-8").read()
out = {"changelogChars": len(c)}
for tag, win, src in [("M442", 60000, "tools/m442_gate.py:36"), ("M444", 80000, "tools/regen_std.py:430"),
                      ("M460", 150000, "tools/zero_fuel.py:191"), ("M446", None, "tools/regen_display.py:374 (whole file, M490)")]:
    i = c.find(tag + " spec sha256 ")
    out[tag] = {"firstIndex": i, "window": win, "source": src, "insideWindow": i >= 0 and (win is None or i + 90 <= win)}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "head_window_gates.json"), "w", encoding="utf-8"), indent=1)
print(json.dumps(out))
