"""M979 splice (analyses/M979_spec.md): write the leaves that differ between the control tree and build A into summary_arrays.json and copy the stage sidecars.
usage: python tools/m979_splice.py <control tree> <build A tree> [--write]
Each tree holds the arrays build (build_ctl.json / build_pat.json of tools/m919_arrays_build.py) and a summary_arrays.json after the later stages.
Guard: before a value is replaced, the live value must equal the control value (times and hashes excepted). The live file keeps everything else."""
import copy, datetime, json, os, re, shutil, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ABS = "<absent>"
PROV = re.compile(r"generatedAt|buildSeconds|[Hh]ash|[Ss]ha256|cacheKey|masterMd5|closureSrc")
SIDECARS = ("stopgo_per_drive.csv", "analyses/M341_check.json", "analyses/M549_check.json", "analyses/M559_check.json", "analyses/M560_check.json", "analyses/M560_window_keys.json",
            "analyses/M923_result.json", "analyses/M924_result.json")
NOTE = "M979: rebuilt with the frame loader that quarantines out-of-range samples at the source (sample_bounds.py)."


def load(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return json.load(f)


def diff(a, b, p=()):
    if type(a) is type(b) and isinstance(a, dict):
        for k in dict.fromkeys(list(a) + list(b)):
            if k in a and k in b:
                yield from diff(a[k], b[k], p + (k,))
            else:
                yield p + (k,), a.get(k, ABS), b.get(k, ABS)
    elif type(a) is type(b) and isinstance(a, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from diff(x, y, p + (i,))
    elif a != b:
        yield p, a, b


def node(o, path):
    for k in path:
        o = o[k]
    return o


def main(ctl, pat, write):
    live_p = os.path.join(ROOT, "summary_arrays.json")
    text = open(live_p, encoding="utf-8").read()
    A = json.loads(text)
    before = copy.deepcopy(A)
    build = load(pat, "build_pat.json")
    first = [x for x in diff(load(ctl, "build_ctl.json"), build) if x[0][0] not in ("_artifactStamps", "evidenceLedger")]      # ledger rows hold the build clock only: the live rows follow the live stamps
    later = [x for x in diff(load(ctl, "summary_arrays.json"), load(pat, "summary_arrays.json")) if x[0][0] != "_artifactStamps"]
    S = load(pat, "summary_arrays.json")
    todo = {p: (o, n) for p, o, n in first + later}
    for p, (o, n) in todo.items():
        d = node(A, p[:-1])
        assert ABS not in (o, n) if isinstance(o, str) and isinstance(n, str) else True, p
        assert PROV.search(str(p[-1])) or d[p[-1]] == o, ("live value differs from the control", p, d[p[-1]], o)
        d[p[-1]] = n
    now = build["_artifactStamps"]["cycleBySpeed"]["generatedAt"]
    fk, lk = {p[0] for p, _, _ in first}, {p[0] for p, _, _ in later}
    for k in sorted(fk):                                     # arrays-build blocks: the live stamp with the build time of A
        st = A["_artifactStamps"].get(k)
        if st:
            st.update(generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatusNote=NOTE)
    for k in sorted(lk - fk):                                # stage blocks: the stamp the stage wrote
        if k in S["_artifactStamps"]:
            A["_artifactStamps"][k] = S["_artifactStamps"][k]
    moved = [p for p, _, _ in diff(before, A)]
    stray = [p for p in moved if p not in todo and not (p[0] == "_artifactStamps" and p[1] in fk | lk)]
    assert not stray, stray[:5]
    if write:
        with open(live_p, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
        for f in SIDECARS:
            shutil.copyfile(os.path.join(pat, f), os.path.join(ROOT, f))
    left = [("/".join(map(str, p)), str(o)[:60], str(n)[:60]) for p, o, n in diff(A, S)]
    print(json.dumps({"written": write, "leavesReplaced": len(todo), "blocks": sorted(fk | lk), "liveAgainstBuildA": len(left), "liveAgainstBuildAValues": [x for x in left if not x[0].startswith("_artifactStamps")]}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--write" in sys.argv)
