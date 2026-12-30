"""M990 G1 for the separately staged blocks (Director condition 3): on the published payload (origin/main) run those stages with the former class masses (XT_MASS_MODE=class) and compare with the
published blocks; the tracked files are restored from HEAD afterwards. Writes analyses/M990_control.json."""
import json, os, subprocess, sys

sys.path.insert(0, "tools")
from m990_rebuild import diff

KEYS = ("regenDisplayV2", "regenDisplayV2Compiled", "regenCaptureV2", "regenCaptureV2H", "regenSocStandardized", "regenNetEnergyV2", "bmsRegenState")
CHARTS = ("RegenByZone", "RegenByTempMeasured", "RegenCaptureMeasured", "RegenCaptureMeasuredMassUncertainty")
pub_bytes = subprocess.check_output(["git", "show", "origin/main:summary_arrays.json"])
pub = json.loads(pub_bytes)
env = dict(os.environ, XT_MASS_MODE="class", PYTHONUTF8="1")
res = {"milestone": "M990", "mode": "XT_MASS_MODE=class on origin/main payload", "stages": {}}
try:
    open("summary_arrays.json", "wb").write(pub_bytes)
    for name, cmd in (("refresh_raw_seasonal", ["tools/regen_seasonal_raw.py", "--splice"]), ("regen_v2", ["tools/regen_v2_stage.py"]), ("regen_net_energy", ["tools/regen_net_energy.py", "--splice"]),
                      ("regen_compiled", ["tools/regen_compiled.py", "--splice"]), ("bms_regen_state", ["tools/m825_bms_regen_state.py", "--raw-dir", "raw_only"])):
        if sys.argv[1:] and name not in sys.argv[1:]:
            continue
        before = open("summary_arrays.json", "rb").read()
        for attempt in range(3):      # OSError 22 = transient lock on the payload by another process
            r = subprocess.run([sys.executable] + cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if not (r.returncode and "OSError: [Errno 22]" in r.stderr):
                break
            open("summary_arrays.json", "wb").write(before)
        res["stages"][name] = r.returncode
        print(name, r.returncode, flush=True)
        if r.returncode:
            print((r.stdout + r.stderr)[-2000:])
            sys.exit(1)
        # the next stage refuses a payload that does not round-trip byte-exact: normalise the form (values unchanged) and record that it was needed
        text = open("summary_arrays.json", "rb").read().decode("utf-8")
        norm = json.dumps(json.loads(text), ensure_ascii=False, indent=1)
        if norm != text:
            i = next((k for k in range(min(len(norm), len(text))) if norm[k] != text[k]), min(len(norm), len(text)))
            res.setdefault("normalised", {})[name] = [text[max(0, i - 40):i + 40], norm[max(0, i - 40):i + 40]]
            open("summary_arrays.json", "wb").write(norm.encode("utf-8"))
    new = json.load(open("summary_arrays.json", encoding="utf-8"))
    skip = ("generatedAt", "computedAt", "Sha256", "sha256")

    def differing(a, b):
        return ["/".join(map(str, p)) for p in diff(a, b) if not any(k in str(p[-1]) for k in skip)]
    res["differences"] = {k: differing(pub[k], new[k]) for k in KEYS}
    res["differences"].update({"seasonalCharts/" + c: differing(pub["seasonalCharts"]["charts"][c]["data"], new["seasonalCharts"]["charts"][c]["data"]) for c in CHARTS})
    res["differenceCounts"] = {k: len(v) for k, v in res["differences"].items()}
    res["differences"] = {k: v[:20] for k, v in res["differences"].items() if v}
    print(res["differenceCounts"])
finally:
    subprocess.check_call(["git", "checkout", "-q", "HEAD", "--", "summary_arrays.json", "analyses/regen_std_state.json", "seasonal_arrays.json", "ambient_samples.json", "analyses/M341_check.json"])
    with open("analyses/M990_control.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
