"""M854 payload and display tests (spec Rev 2, Director decision): the leaf is keyed to the live master and the spec; robustness rows carry no magnitude;
the status stays not established; one sentence binds to the leaf with the permitted wording; the carried parent stamp is independent of the leaf."""
import hashlib, json, os, re
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
jsx = open(os.path.join(REPO, "xtrail_summary.jsx"), encoding="utf-8").read()
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
L = A["engineStartHazard"]["speedBandContrast"]
assert L["status"] == "not established" and L["direction"].startswith(("mixed", "observed", "ordering not observed", "not consistent"))
assert L["reproductionGate"]["passed"] is True and L["provenance"]["masterMd5"] == "ce842f32d43aa213a46a3d45bb0b0248"      # M908: the on-demand leaf (open_items) stays at its recorded 796-drive basis (master ce842f32); it is re-run only on a Director or owner request
assert L["provenance"]["specSha256"] == hashlib.sha256(open(os.path.join(REPO, "analyses", "M854_spec.md"), "rb").read()).hexdigest()
assert L["provenance"]["onsetRule"].startswith("RPM onset (> ") and "estimated from logged channels" in L["provenance"]["onsetRule"]
# robustness rows: no magnitude anywhere (strata, variants, tertiles, carry-forward alternative)
rows = list(L["strata"].values()) + list(L["variants"].values()) + [L["noForwardFill"]] + [v for d in L["socTertiles"].values() for k, v in d.items() if k != "cutPoints"]
for r in rows:
    if r.get("status") == "estimated":
        assert r["magnitudeSuppressed"] is True and r["hr"] is None and r["sandwichCi95"] is None and set(r["binSupport"]) == {"20-30", "30-40", "40-50", "50-60"}, r.get("label")
assert any("sparse-support extrapolation" in v.get("magnitudeNote", "") for d in L["socTertiles"].values() for k, v in d.items() if k == "low" and isinstance(v, dict))
assert "directionCaveat" in L and L["audit"]["unchecked"] and L["deviations"] and "never bound to the dashboard" in json.dumps(L["strata"])
# the carried parent block and its stamp are independent of the leaf (the leaf is on demand)
assert A["engineStartHazard"]["provenance"]["masterMd5"] == "77bbe275f8c22eaf62d8636867764af3" and "pedalContrast" in A["engineStartHazard"]
# the sentence binds to the leaf; the permitted wording only; no pooled ratio or tertile number in the component text
i = jsx.index('data-c3-speed-band="1"'); seg = jsx[i - 900:i + 900]
assert '_coh !== "all"' in jsx[i - 1200:i] and "C3.provenance.onsetRule" in seg and "C3.status" in seg and "C3.primary.nDrives" in seg and "C3.primary.hr" not in seg and "socTertiles" not in seg
for w in ("confirms the OEM statement", "engine starts above", "control law", "threshold for"):
    assert w.lower() not in seg.lower(), w
print("OK test_m854_display")
