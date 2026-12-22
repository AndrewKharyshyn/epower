# Archived evidence folders (moved out of the working tree 2026-12-22, M944)

Two analysis evidence folders that tracked specs and audits cite were never committed (git-ignored scratch of earlier sessions). They are large, so they were NOT added to this repository (which already holds 1.9 GB of raw files); they were moved, unchanged, to `../repo_archive_2026-12-22/` next to the repository, each with a sha256 manifest of every file. A citation of `analyses/<folder>/...` in a spec, audit or CHANGELOG entry reads as `../repo_archive_2026-12-22/<folder>/...`.

| folder | files | bytes | manifest sha256 (the manifest file lists every file with its sha256) |
|---|---|---|---|
| `analyses/capacity_study_2026-10-11` | 22 | 177256068 | `3fabd836cdd30a3f5d9b04024083404f284c1042c9e03c7f53ff4392bfc00aa8` |
| `analyses/restart_temperature_2026-11-17` | 31 | 55982323 | `7785377ee8ca20c8a5b303b6603e37bb81948cb41a995ced0d84acc47222bc47` |

The smaller evidence folders (`analyses/M799_audit/`, `capacity_blind_audit_2026-10-11/`, `self_audit_2026-10-11/`, `self_audit_2026-11-11/`, `exposure_scenarios_2026-11-16/`, `audit_package_2026-10-23/`) and the capacity director brief and ruling are committed in `analyses/` as of M944.
