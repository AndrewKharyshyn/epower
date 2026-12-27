"""M980 splice (analyses/M980_spec.md Rev 1): write the leaves that differ between the control and the patched build, all of them on analyses/M980_allow_list.json, into summary_arrays.json.
usage: python tools/m980_splice.py <control tree> <patched tree> [--arrays-into-tree | --write]
Each tree holds the arrays build (build_ctl.json / build_pat.json of tools/m919_arrays_build.py) and a summary_arrays.json after the later stages.
--arrays-into-tree writes only the arrays-build leaves into <patched tree>/summary_arrays.json, before its stages run. Without a flag: check only.
Guards: an unlisted leaf stops; before a value is replaced the live value must equal the control value (code hashes and times excepted); a changed leaf of a regeneration block may move by at most 0.2 points."""
import copy, json, os, re, shutil, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from m979_splice import ABS, diff, load, node
SIDECARS = ("analyses/M341_check.json", "analyses/M343_check.json", "analyses/M925_result.json")
NOTE = "M980: missing rpm is not engine-off; the SoC ceiling windows carry limits by calendar day and by highway interval (analyses/M980_spec.md)."


def rules():
    a = load(ROOT, "analyses", "M980_allow_list.json")
    return [re.compile(x) for x in a["provenance"]], [re.compile(x) for x in list(a["arraysBuild"]) + list(a["laterStages"])]


def check(changes):
    """changes: (path, old, new). Returns (value changes, provenance changes); an unlisted leaf stops."""
    prov, listed = rules()
    val, pv, bad = [], [], []
    for p, o, n in changes:
        s = "/".join(map(str, p))
        if any(r.match(s) for r in listed) and not any(r.match(s) for r in prov):
            val.append((p, o, n))
        elif any(r.match(s) for r in prov):
            pv.append((p, o, n))
        else:
            bad.append((s, str(o)[:80], str(n)[:80]))
        if "egen" in s and "Meta" not in s and isinstance(o, float) and isinstance(n, float) and abs(o - n) > 0.2 + 1e-9:
            bad.append((s + " moves by more than 0.2", o, n))
    if bad:
        sys.exit("STOP: %d leaves outside the allow-list: %s" % (len(bad), json.dumps(bad[:20], ensure_ascii=False)))
    return val, pv


def put(A, changes, strict=True):
    for p, o, n in changes:
        d, k = node(A, p[:-1]), p[-1]
        have = d.get(k, ABS) if isinstance(d, dict) else d[k]
        assert not strict or have == o or have == n, ("live value differs from the control", p, have, o)
        assert not (isinstance(n, str) and n == ABS), ("a leaf would be lost", p)
        d[k] = n


def main(ctl, pat, mode):
    live_p = os.path.join(ROOT, "summary_arrays.json")
    with open(live_p, encoding="utf-8") as f:
        text = f.read()
    A = json.loads(text)
    before = copy.deepcopy(A)
    build = load(pat, "build_pat.json")
    raw = list(diff(load(ctl, "build_ctl.json"), build))
    first, fp = check(raw)
    if mode == "--arrays-into-tree":
        A = load(pat, "summary_arrays.json")
        A = load(pat, "summary_arrays.json")
        put(A, [x for x in first if x[0][0] != "records"])                 # the Records rows are written by their own stage
        with open(os.path.join(pat, "summary_arrays.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
        print(json.dumps({"arraysLeaves": len(first), "provenanceLeaves": len(fp), "blocks": sorted({p[0] for p, _, _ in first})}))
        return
    S = load(pat, "summary_arrays.json")
    later, lp = check([x for x in diff(load(ctl, "summary_arrays.json"), S) if x[0][0] != "_artifactStamps"])
    later_top = {p[0] for p, _, _ in later + lp}
    arr = [x for x in first if x[0][0] != "records"]
    todo = {p: (o, n) for p, o, n in arr + later}
    put(A, [(p, o, n) for p, (o, n) in todo.items()])
    put(A, lp, strict=False)
    now = build["_artifactStamps"]["cycleBySpeed"]["generatedAt"]
    fk = {p[0] for p, _, _ in arr}
    for k in sorted(fk):
        st = A["_artifactStamps"].get(k)
        if st:
            st.update(generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatusNote=NOTE)
            for x in ("reissuedFrom", "reissueNote"):
                st.pop(x, None)
    for k in sorted(later_top - fk):
        if k in S["_artifactStamps"]:
            A["_artifactStamps"][k] = S["_artifactStamps"][k]
    ok = set(todo) | {p for p, _, _ in lp}
    stray = [p for p, _, _ in diff(before, A) if p not in ok and not (p[0] == "_artifactStamps" and p[1] in fk | later_top)]
    assert not stray, stray[:5]
    if mode == "--write":
        with open(live_p, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
        for f in SIDECARS:
            shutil.copyfile(os.path.join(pat, f), os.path.join(ROOT, f))
    left = [("/".join(map(str, p)), str(o)[:60], str(n)[:60]) for p, o, n in diff(A, S) if p[0] != "_artifactStamps"]
    print(json.dumps({"written": mode == "--write", "valueLeaves": len(todo), "provenanceLeaves": len(lp), "blocks": sorted(fk | later_top), "liveAgainstPatchedTree": left[:20]}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
