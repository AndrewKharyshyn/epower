"""M829 (R5, spec analyses/M829_spec.md): the weak-point register analyses/ingest_failure_classes.json and its coverage matrix (tools/failure_register.py).
The real register must be valid: every failure class has a check, every `caught` class has a check that runs before the real run, every non-caught class states its residual, every check points to an existing script / test /
stage, every stage that ever failed is named, and the classes of the owner's brief exist. Negative controls: each rule is broken on a copy and must be reported; a new failure.json whose stage no class names is an error."""
import copy, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import failure_register as FR

REG = FR.load(os.path.join(REPO, "analyses", "ingest_failure_classes.json"))


def broken(mutate):
    r = copy.deepcopy(REG)
    mutate(r)
    return FR.validate(r, REPO)


def cls(r, cid):
    return next(c for c in r["classes"] if c["id"] == cid)


def has(errs, text):
    return any(text in e for e in errs)


def part_real():
    errs = FR.validate(REG, REPO)
    assert not errs, errs
    assert len(REG["classes"]) >= 20 and set(FR.REQUIRED_CLASSES) <= {c["id"] for c in REG["classes"]}
    assert REG["observedFailedStages"]["release_check"] == 25 and REG["rule"]
    # the brief's classes map to their checks
    assert "prescan" in cls(REG, "channel_rename_unknown_column")["checks"] and "prescan" in cls(REG, "oil_temperature_dropped")["checks"]
    assert "prescan" in cls(REG, "cadence_regime_stop")["checks"] and "stamp_contract" in cls(REG, "stamp_contradiction_m513")["checks"]
    assert "ack_inputs" in cls(REG, "ack_file_loss_on_recover")["checks"] and "collect_pass" in cls(REG, "leaf_guard_loss")["checks"]
    assert "director ruling 1" in cls(REG, "leaf_guard_loss")["collectPolicy"].lower()          # M836: the open question was ruled on 2026-12-05
    m = FR.matrix(REG, {"prescan": "PASS"})
    assert "channel_rename_unknown_column" in m and "prescan:PASS" in m
    assert FR.main(["--register", os.path.join(REPO, "analyses", "ingest_failure_classes.json")]) == 0


def part_negative_controls():
    assert has(broken(lambda r: cls(r, "ci_anchor_mismatch").update(checks=[])), "no check")
    assert has(broken(lambda r: cls(r, "ci_anchor_mismatch").update(checks=["nope"])), "unknown check")
    assert has(broken(lambda r: cls(r, "ci_anchor_mismatch").update(checks=["collect_pass"])), "declared caught but no check runs before")
    assert has(broken(lambda r: cls(r, "gtr_flip_band_ack").pop("residual")), "needs a residual")
    assert has(broken(lambda r: cls(r, "gtr_flip_band_ack").update(checks=["ack_inputs"])), "needs the discovery run")
    assert has(broken(lambda r: cls(r, "ci_anchor_mismatch").update(status="bogus")), "status")
    assert has(broken(lambda r: r["classes"].remove(cls(r, "leaf_guard_loss"))), "required class leaf_guard_loss")
    assert has(broken(lambda r: r["classes"].append(copy.deepcopy(r["classes"][0]))), "duplicate id")
    assert has(broken(lambda r: r["observedFailedStages"].update(brand_new_stage=1)), "named by no class")
    assert has(broken(lambda r: r["checks"]["prescan"].update(cmd=["python3", "tools/not_there.py"])), "does not exist")
    assert has(broken(lambda r: r["checks"]["stamp_contract"].update(tests=["tests/synthetic/not_there.py"])), "does not exist")
    assert has(broken(lambda r: r["checks"]["semantic_gate"].update(stage="no_such_stage")), "not in tools/ingest_stages.json")
    assert has(broken(lambda r: cls(r, "ci_anchor_mismatch").update(stages=["no_such_stage"])), "not in tools/ingest_stages.json")
    assert has(broken(lambda r: r["checks"]["prescan"].update(kind="mystery")), "unknown kind")
    assert has(broken(lambda r: r.update(rule="")), "rule")


def part_runs_rule():
    tmp = tempfile.mkdtemp(prefix="xt_m829f_")
    try:
        for run, stage in (("20261203T000000Z", "release_check"), ("20261203T010000Z", "a_stage_added_later")):
            os.makedirs(os.path.join(tmp, run))
            json.dump({"stage": stage}, open(os.path.join(tmp, run, "failure.json"), "w", encoding="utf-8"))
        errs = FR.check_runs(REG, tmp)
        assert len(errs) == 1 and "a_stage_added_later" in errs[0] and "add a row" in errs[0], errs      # the unregistered failure is the error, the registered one is not
        shutil.rmtree(os.path.join(tmp, "20261203T010000Z"))
        assert not FR.check_runs(REG, tmp)
        assert FR.main(["--register", os.path.join(REPO, "analyses", "ingest_failure_classes.json"), "--runs-dir", tmp]) == 0
        os.makedirs(os.path.join(tmp, "20261203T020000Z"))
        json.dump({"stage": "a_stage_added_later"}, open(os.path.join(tmp, "20261203T020000Z", "failure.json"), "w", encoding="utf-8"))
        assert FR.main(["--register", os.path.join(REPO, "analyses", "ingest_failure_classes.json"), "--runs-dir", tmp]) == 1
        assert FR.main(["--bogus"]) == 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    part_real()
    part_negative_controls()
    part_runs_rule()
    print("OK test_failure_register")


if __name__ == "__main__":
    main()
