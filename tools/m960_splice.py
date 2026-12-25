"""M960 (analyses/M960_spec.md): text-only rewording of payload leaves that name the energy-balance closure term. No numeric leaf changes."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCEN = {
    "D1": "energy-balance closure term at its point estimate, treated as a sensor offset and subtracted from every sample before the discharge / charge split",
    "D2": "the same term at the lower end of its day-cluster 95 % interval (a deterministic row at an interval end)",
    "D3": "the same term at the upper end of its day-cluster 95 % interval (a deterministic row at an interval end)",
}
REG = [("BMS current offset (one corpus-wide constant, re-solved per corpus build)",
        "Energy-balance closure term on the BMS current (one corpus-wide constant, re-solved per corpus build; not separated from resistive loss)"),
       ("Net-draw and residual correction only: not applied", "The two-pass value is subtracted from the corr2p net-draw columns, the net-draw Monte Carlo and the energy residual: not applied"),
       ("feeds the retired net_draw_*_corr columns", "feeds the net_draw_*_corr columns (lowest-net-draw record, net-share KPIs) and the fuel and generator reconstruction"),
       ("The corrected energy residual is the SoC-anchored residual minus the offset energy", "The corrected energy residual is the SoC-anchored residual minus the energy of this term"),
       ("Applying the offset before the discharge/charge split", "Treating it as a sensor offset and applying it before the discharge/charge split")]
NOTE = ("flattered by simply landing lower in the buffer. A battery-draw figure, not fuel economy.",
        "flattered by simply landing lower in the buffer. A battery-draw figure, not fuel economy. The energy-balance closure term (single-pass value) is subtracted.")


def main():
    path = os.path.join(ROOT, "summary_arrays.json")
    text = open(path, encoding="utf-8").read()
    A = json.loads(text)
    changed = []
    for r in A["integrationScenarios"]["scenarios"]:
        if r["id"] in SCEN:
            r["definition"] = SCEN[r["id"]]
            changed.append(r["id"])
    inc = A["integrationScenarios"]["monteCarlo"]["included"]
    k = inc.index("current offset (day-cluster interval)")
    inc[k] = "energy-balance closure term treated as a current offset (day-cluster interval)"
    e = [x for x in A["assumptionsRegistry"]["entries"] if x.get("id") == "i_offset"][0]
    for old, new in REG:
        f = next((k for k in ("label", "sensitivity", "source") if old in e[k]), "sensitivity")
        assert old in e[f], old
        e[f] = e[f].replace(old, new)
    n = 0

    def walk(o):
        nonlocal n
        if isinstance(o, dict):
            for key, v in o.items():
                if isinstance(v, str) and NOTE[0] in v and NOTE[1] not in v:
                    o[key] = v.replace(NOTE[0], NOTE[1])
                    n += 1
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(A)
    assert changed == ["D1", "D2", "D3"] and n >= 1, (changed, n)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
    print("record notes", n)


if __name__ == "__main__":
    main()
