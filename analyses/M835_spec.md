# M835 spec (Rev 1, frozen before code): ingestion tooling B, checkpoint side

Tooling change only: no figure, no payload key, no displayed number, no raw/master write. Master MD5 anchor
(796 drives, ce842f32d43aa213a46a3d45bb0b0248) is unchanged before and after. Owner goal: an ingestion passes in one flight
(M827 repeated 1587 of 1820 minutes). Files owned: tools/ingest_checkpoint.py, tools/ingest_core.py, tools/run_ingest.py,
tools/leaf_guard.py collect integration (no change to its rules), analyses/M610_gate_table.json. Not touched: guard_paths.py,
failure_register.py, dry_tail.py, ingest_failure_classes.json, M610_stage_needs.json, ingest_stages.json.

## R8. Sub-checkpoint of ingest_core (the pure arrays build)
Measured (runs/ingest_core_*/phases.json): step4_compute_arrays is 2636-2807 s of 3026-3137 s; everything after it (estimator gate,
carry, write, crosscheck inject, signal_representation) is about 70 s and can fail (Gate), after which the stage rolls back and the whole 47 min repeat.
Design: `csa.build_summary_arrays(...)` is a function of its inputs. Its result is cached in `runs/.checkpoints/core_sub/<key>/`
(new module tools/core_subcheckpoint.py, used by ingest_core.step4_arrays). Everything that mutates or gates afterwards
(estimator_gate_keep, carry_forward, carry_lost_leaves, the writes) runs on every execution, never from the cache.
Key (sha256 of): format version; sha of every non-code-like file in the working tree at the call (the checkpoint "data state": master as just
written, manifest, config, previous arrays, sidecars, ...); the effective stage code hash of ingest_core WITHOUT the stage inputs list (the closure of ingest_core.py; the leaf-guard rules are not read by the build);
env identity (raw listing with size+mtime, XT_* variables except XT_RAW_DIR, STAGE_ENV, XT_ACK_*, XT_RUN_*, XT_RESUME_RESTORED and the collect token variables, python version, platform, tool versions);
the build arguments (recompute_m119v2 flag, recompute_energy_mc, raw staging listing). Any change to any input or any file of the code closure gives a different key = a miss (invalidation by construction; no manual invalidation).
Entry content: the arrays as JSON, plus the delta of non-code-like files the build wrote (written files with content, deleted names) so a hit reproduces the same tree.
Fail closed (no entry saved, a note in the report, the build result is used as before): a code-like file changed during the build; a delta file above MAX_BYTES; a serialisation error; any exception while saving.
Restore integrity: the entry stores sha256 of its arrays JSON and of each delta file; a mismatch, a missing file or a parse error = miss (recompute), never an error.
Byte identity: BOTH paths (computed and restored) return the arrays through the same canonical JSON round trip (`json.loads(json.dumps(x))` with the writer settings used by write_json), so downstream code sees identical objects; test: an uninterrupted run and a run resumed after an injected late failure produce byte-identical outputs on a toy chain.
Retention: at most 2 entries; a green stage removes its entry (a chain that finished needs none); stored under runs/ (journal-excluded, git-ignored).
Known limit stated: the cache covers the build only; steps before it (ML16 restore 130 s, determinism, sidecars ~ 250 s) re-run (about 5-6 min per retry instead of 47+).

## R9. Checkpoint reads: comment-only file mentions are not reads
Measured (tools/ingest_checkpoint.py closure walk, 122 stages): the closures of static_preflight (258 files), build_html, semantic_gate, jsdom, release_identity and release_check (232) include 485 (stage, file) pairs reached ONLY through a file-name token inside a full-line comment of a .js/.jsx/.sh referrer
(e.g. xtrail_summary.jsx comments naming analyses/M###_spec.md; every milestone writes a new spec, so every spec edit invalidates six stages).
Design: new declaration file analyses/M835_declared_reads.json: `commentOnlyReferrers` = {referrer file: reason}. For a DECLARED referrer, a token edge to a target is dropped from the closure only when EVERY occurrence of the target's basename/path
token in the referrer is on a line whose stripped text starts with `//`, `*`, `/*` or `#` (a conservative line test; a block-comment continuation line must start with `*`). Any other occurrence (code, string, require, an inline trailing comment) keeps the edge: fail closed.
The python walker is unchanged (ast constants, imports, docstrings stay edges). The rule lives in `_refs_uncached` so the checkpoint hash, `tools/stage_order.py` (shared cp.closure) and any other user agree.
A stage whose real read changes (a code mention, an import, an edited target that is still referenced outside comments) re-runs. The declaration file itself is hashed into the code hash of every stage whose closure contains a declared referrer (editing the declaration restarts exactly those).
Declared referrers (initial): xtrail_summary.jsx, build_html.js, validate_jsdom.js, test_starts_view.js (the four JS files that carry the 485 pairs); adding one needs a one-line reason and the Director rule below.
Needs audit: undeclared reads stay caught by `tools/stage_order.py` (file-level: a string constant naming another stage's output in a stage's closure must have that stage earlier or a `reads_prior_state` waiver). Tests: (a) a stage whose script reads a later stage's output is flagged (still true after R9); (b) a comment-only mention in a declared referrer does not create the finding or the hash edge; (c) the same mention in code does; (d) changing a target mentioned only in a comment does not change the stage key, changing an imported file does.
Not done here (needs C or a later milestone): per-stage declared exact read lists (analyses/M610_stage_needs.json is owned by sibling C); the Director's long-term note (no token following in prose of any file type).

## Leaf-guard collect in a discovery pass (Director ruling 1 of group A, recorded in analyses/M835_director_ruling_leaf_guard_collect.json; conditions C1-C8)
- C1: `COLLECT_HARD_STOPS` stays the real-run list; a collect run (token held) uses `hard_stops(True)` = the list minus `leaf_guard` and `leaf_guard_early`. Real run: unchanged position and hardness, nothing collected stands in for it.
- C2: a failing `leaf_guard` is collected only if rc == 1 AND the `--out` report was written in this stage execution under runs/<ts>/ AND parses AND `nUnexpected` is an int > 0 AND `unexpected` is a non-empty list. Traceback, rc != 1, missing/unreadable report, nUnexpected 0 = hard stop (the run fails as before).
- C3: in a collect pass the stage command's `--out` value is replaced by runs/<ts>/leaf_guard_collect_report.json (the stale file is removed before the launch); no skip flag; same leaf_guard.py and rules; the runner never writes analyses/leaf_guard_rules.json or an ack file (tree rolled back anyway).
- C4: acks drafted from a discovery report need their own Director ruling and are validated only by the real-run leaf_guard (masterMd5 bound); nothing in the runner turns a report into an ack. The collect record says so.
- C5: ingest_core's code hash includes the raw bytes of analyses/leaf_guard_rules.json (`STAGE_INPUTS["ingest_core"]`), because `carry_lost_leaves` reads the rules. A rules change between discovery and the real run therefore never restores ingest_core from a checkpoint; with R8 the re-run costs minutes, not 47.
- C6: every plain gate failure recorded after a collected leaf_guard (build_html, semantic_gate, jsdom, ...) carries `possibleConsequenceOf: ["leaf_guard"]` (the ids of earlier collected failures); release_check remains a hard stop.
- C7: `leaf_guard_early` leaves the hard list only for a collect run; it is an observer with --report-only (rc 0 on findings), so any non-zero rc of it is a crash and is NOT collected (hard stop).
- C8 (first half, mine): analyses/M610_gate_table.json gets `leaf_guard` collectable:true, `collectMode: "runner"`, collect pass only, citing the ruling; tests/synthetic/test_stop_protocol.py asserts hooked tools == collectable tools that are not runner-collected. The `leaf guard` row of ingest_failure_classes.json is sibling C's.
Negative tests (tests/synthetic/test_collect_leaf_guard.py, toy chain): crash not collected; real run with failing leaf_guard exits 1 and rolls back; no ack/rules file write; rc 1 with an empty/zero report not collected; collected finding gives rc 7 with record and possibleConsequenceOf on a later failure; rules change forces ingest_core re-run (code-hash test).

## Gates
tests/synthetic/test_core_subcheckpoint.py, test_collect_leaf_guard.py, test_declared_reads.py (CI list, one line each), updated test_stop_protocol.py and test_ingest_checkpoint.py; encoding guard; tools/ci_local.py; release_check.py; blind audit (analytical-auditor) of the runner diff; Director review of this spec before code (research-director) recorded below.
Stop condition for the audit: reproduce byte identity and the invalidation claims on the toy chain; no review of unrelated stages.

## Rev 2 (addendum after the Director review, before the blind audit; Rev 1 above is unchanged)
Director (research-director, 2026-12-05): approve with conditions R8-1..R8-6, R9-1, R9-2, C-1..C-4, all adopted:
- R8-1 volatile stamp leaves: the key hashes raw_manifest.json without `generatedUtc` and summary_config.json without `auditMetadata.determinism.generatedAt` (the latter is overwritten after the build); `snapshotId` stays in the key (the build reads it).
- R8-2 the build's previous-arrays input is hashed before and after; a mutation means no entry is saved. R8-3 the sub-entry is removed by run_ingest only after a green REAL run (a collect pass leaves it for the real run after a rules change).
- R8-4 the computed path returns the build's own object (no round trip, no behaviour change); an entry is saved only if the result is stable under the JSON round trip. The control on the live corpus (arrays bytes, EST_CHANGES, CARRIED, CARRIED_LEAVES hit vs computed) can only be made by the first real ingestion after the merge and is an OPEN item for it (`coreSubCheckpoint` in tools/ingest_core_report.json records hit, key and builtAt).
- R8-5 full env_components (with the git HEAD blobs) minus run-specific XT_RUN_* / XT_RESUME_RESTORED; the new files enter the key by sha256 (GATED_SHA); `--fresh` / `--no-checkpoints` bypass the cache; a key error is a miss; the report carries hit, key and the entry's creation time.
- R8-6 test: the ingest_core closure holds tools/engine_on_blocks.py and tools/exposure_frame.py. Added finding: ingest_core imports the cache module by a built name so the closure (39 files) does not absorb ingest_checkpoint.py, release_journal.py and the leaf-guard rules; the cache is output-transparent.
- R9-1/R9-2: only `.md` targets are dropped; `#` counts as a comment only in `.sh`; a line with code after `*/` keeps the edge; the dropped (referrer, target) pairs are listed (`Checkpoints.dropped`, test).
- C-1: a Traceback in the leaf_guard log, or nUnexpected != len(unexpected), is not collected. C-2: a collect pass never checkpoints leaf_guard or any later stage. C-3: C7 is not used: `leaf_guard_early` stays in hard_stops(True) (its non-zero rc ends the pass). C-4: the CHANGELOG states that the `leaf guard` row of ingest_failure_classes.json (second half of C8) is sibling C's.
Measured effect of R9 (this tree): closure of build_html / semantic_gate / jsdom / release_identity / release_check 232 -> 173 files, static_preflight 258 -> 199.

## Rev 3 (blind audit, analytical-auditor, verdict revise; all findings addressed)
- Volatile stamp files were part of the saved delta, so a hit restored the earlier stamps over the current run's: the key now uses a masked COPY of the state, the delta excludes the two volatile files (test: a hit keeps the current stamps).
- Raw directory: the effective `a.raw_dir` listing (name, size, mtime) is a key argument (XT_RAW_DIR may point outside the checkout); the cache module's own bytes are part of the key (it is outside the stage code hash).
- R9 comment test: a `*` line counts only inside a block comment opened at the start of an earlier line and not yet closed; code after any `*/` on the line keeps the edge (tests: `*/ require(...)`, template-literal `*` line).
- Known limit, unchanged: the build embeds one `datetime.now` (`_artifactStamps.generatedAt`, compute_summary_arrays.py); a hit returns the earlier run's value. restamp_ingest / stamp_dependencies re-issue the stamps later in the chain and the stage-level checkpoint restore has the same property (M611); the report records `builtAt`. No gate compares the two found.
- Claim 3 (leaf_guard collect): no break found by the audit.
