#!/usr/bin/env python3
"""M935 (spec analyses/M935_spec.md): exact-prefix leaf splice of the two legacy cell-spread notes of the Records rows ('Cell spread under load (per-drive p95)' and '(single-sample)').
The generator (compute_summary_arrays._records) carries the same text, so the next ingestion rebuilds it; this script makes the CURRENT payload equal to it without a rebuild.
Each OLD base string must occur exactly once, at the start of the note; the rest of the note (the 'Set on: ...' suffix) stays; every other leaf of summary_arrays.json must stay identical (deep-diff isolation: any other difference STOPS);
idempotent (a second run changes nothing). Usage: python tools/m935_records_wording_splice.py [--dry-run]"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
P = os.path.join(ROOT, "summary_arrays.json")

OLD_P95 = ("Highest 95th-percentile max-min cell delta under load. A polarization/thermal artifact, not divergence -- it collapses back to the ~10 mV resting baseline within the same drive.")
OLD_SS = ("Highest single-sample cell delta under load -- a transient at a current step, shown for completeness against the p95 row, which is the defensible statistic.")
NEW_P95 = ("Highest per-drive 95th percentile of the max-min cell-voltage spread over a drive's loaded pairs, computed with no minimum number of pairs; the sentence below the table gives the number of loaded pairs behind the value "
           "and the ranking with a declared minimum. A high value can come from polarization, a temperature difference across the pack, timing skew between asynchronously polled readings or a cell-to-cell difference in state of charge or resistance; this row does not identify which.")
NEW_SS = ("Highest single max-min cell-voltage spread among loaded pairs: one paired sample at one moment, so a transient at a current step is one possible reading. Shown beside the per-drive p95 row; neither row is identified here as the preferred statistic, "
          "and the sentence below the table states how many loaded pairs stand behind each value.")
ROWS = {"Cell spread under load (per-drive p95)": (OLD_P95, NEW_P95), "Cell spread under load (single-sample)": (OLD_SS, NEW_SS)}


def apply(arr):
    """returns the list of changed leaf paths; raises SystemExit on any structural surprise."""
    changed = []
    recs = arr["records"]
    for i, r in enumerate(recs):
        old_new = ROWS.get(r.get("metric"))
        if not old_new:
            continue
        old, new = old_new
        note = r["note"]
        if note.startswith(new):
            continue                                                   # idempotent
        if not note.startswith(old) or note.count(old) != 1:
            raise SystemExit("STOP: records[%d] (%s) does not start with the expected old note exactly once" % (i, r["metric"]))
        r["note"] = new + note[len(old):]
        changed.append("/records/%d/note" % i)
    return changed


def main():
    dry = "--dry-run" in sys.argv
    raw = open(P, encoding="utf-8", newline="").read()
    arr = json.loads(raw)
    before = json.loads(raw)
    changed = apply(arr)
    # isolation: only the two notes may differ
    def flat(o, p=""):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from flat(v, p + "/" + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                yield from flat(v, p + "/" + str(i))
        else:
            yield p, o
    a, b = dict(flat(before)), dict(flat(arr))
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    if diff != sorted(changed):
        raise SystemExit("STOP: isolation failed: %s vs %s" % (diff, changed))
    print(json.dumps({"changed": changed, "dryRun": dry}))
    if changed and not dry:
        with open(P, "w", encoding="utf-8", newline="\n") as f:
            json.dump(arr, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
