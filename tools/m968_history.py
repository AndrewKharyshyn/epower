"""M968: count, over the git history of summary_arrays.json, the distinct master states and raw corpora on which the registered challenger of each resistance-proxy design held. Writes analyses/M968_history.json."""
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def show(rev, path):
    r = subprocess.run(["git", "show", "%s:%s" % (rev, path)], capture_output=True, cwd=ROOT)
    return json.loads(r.stdout.decode("utf-8")) if r.returncode == 0 else None


def main():
    revs = subprocess.run(["git", "log", "--first-parent", "--reverse", "--format=%h", "--", "summary_arrays.json"], capture_output=True, encoding="utf-8", cwd=ROOT).stdout.split()
    per = {}
    for metric in ("resistanceProxyS0", "resistanceProxyS1"):
        per[metric] = count(revs, metric)
    with open(os.path.join(ROOT, "analyses", "M968_history.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(per, f, indent=1)
    print({k: (v["challenger"], v["masterStates"], v["rawCorpora"]) for k, v in per.items()})


def count(revs, metric):
    states = []
    for h in revs:
        b = (show(h, "summary_arrays.json") or {}).get("powerFadeTemperatureControls")
        if not b:
            continue
        ret = b[metric]["crossValidation"]["retention"]
        states.append({"commit": h, "masterMd5": ret.get("masterMd5"), "rawCorpusHash": (show(h, "raw_" + "manifest.json") or {}).get("corpusHash"), "challenger": ret.get("challenger")})
    last = states[-1]["challenger"]
    run = []
    for s in reversed(states):
        if s["challenger"] != last:
            break
        run.append(s)
    out = {"challenger": last, "masterStates": len({s["masterMd5"] for s in run}), "rawCorpora": len({s["rawCorpusHash"] for s in run}),
           "states": [s for i, s in enumerate(states) if i == 0 or (s["masterMd5"], s["rawCorpusHash"]) != (states[i - 1]["masterMd5"], states[i - 1]["rawCorpusHash"])]}
    return out


if __name__ == "__main__":
    main()
