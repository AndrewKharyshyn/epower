# M907 spec: owner-signed acknowledgement of M308 R1 flags (tooling)

Status: Director review `analyses/M907_director_ruling.json` (2026-12-14); owner sign-off "Yes, sign off" (chat, 2026-12-14).

Problem. The Dec 1-14 2026 batch (82 drives) stopped at the M308 input-plausibility gate: `raw/2026-12-01 19-55-00.csv` (2 samples) and
`raw/2026-12-11 20-57-47.csv` (8 samples) carry isolated cell-voltage values of 52.996-52.998 V (range 2.5-4.3 V). The Director ruled them an
isolated logger/PID sample artefact of unknown cause (not the F03 mechanism; the same value is already in a verified original of the master),
option A: ingest all files unchanged after a tooling milestone, because `ingest_core.py` fails closed with no ack.

Rule. `XT_ACK_PLAUSIBILITY` names a JSON file (`analyses/M907_plausibility_ack.json`, listed in `tools/ack_inputs.json`) with a cited ruling,
the verbatim sign-off and `acks[]`. A flag is lifted only when exactly one ack matches the file's sha256, the rule (R1 only), `nOutOfRange`
and the exact `outOfRangeValues`. R2 is never ackable. Any other flag, any mismatch, any ambiguity stays quarantined (fail closed). The gate
still runs; acked flags are listed in `ingest_core_report.json` `plausibility_acked`. Nothing is repaired or edited; raw files stay read-only.

Tests: `tests/synthetic/test_plausibility_ack.py` (matched passes; hash, count, value, rule mismatch, R2, duplicate ack and missing ruling fail).

Follow-ups required by the ruling: (1) audit of every raw reader of Max/Min Cell Voltage before ingesting (`tools/cell_observability.py` does not
range-filter); (2) after ingestion the two drives' master cell columns are < 4.3 V and their cell spread lies in the corpus range; (3) informational
R1/R2 rescan of the `raw/` originals and an amended M308 known-answer note (53.0 V = rounded artefact) are NOT part of this milestone.
Language: "isolated out-of-range cell-voltage samples (logger/PID artefact, cause not established)"; never corrupted / repaired / cleaned; F03 stays open.
