"""Regression test (M919 follow-up): checkpoint entries of a chain longer than 100 stages are read in numeric order."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import ingest_checkpoint as ICP

names = ["%02d_stage%d" % (i, i) for i in range(133)]
shuffled = sorted(names)                                   # the old text order
assert shuffled.index("100_stage100") < shuffled.index("10_stage10"), "the text order is the bug this test guards"
assert ICP.entry_order(shuffled) == names, "numeric order restored"
assert ICP.entry_order(["x_tmp", "03_a", "100_b", "10_c"]) == ["03_a", "10_c", "100_b", "x_tmp"]
print("OK resume entry order: 133 entries, text-order trap, numeric order")
