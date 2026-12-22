"""PF stream: extract function families from the cProfile dump of the cold arrays build. Usage: python prof_extract.py PROF OUT_JSON"""
import json, os, pstats, re, sys
st = pstats.Stats(sys.argv[1]); rows = []
for (f, ln, fn), (cc, nc, tt, ct, callers) in st.stats.items():
    rows.append({"fn": fn, "file": os.path.basename(f), "line": ln, "calls": nc, "selfS": round(tt, 2), "cumS": round(ct, 2)})
tot = max(r["cumS"] for r in rows if r["fn"] == "build_summary_arrays")
fam = lambda pat, files=None: sorted([r for r in rows if re.search(pat, r["fn"], re.I) and (files is None or r["file"] in files)], key=lambda r: -r["cumS"])
out = {"profiledBuildCumS": tot,
       "bootFamily": fam(r"boot")[:25],
       "senSlope": fam(r"^_sen_slope$|^sen$"),
       "csvParse": fam(r"^read_csv$|^read$", {"readers.py", "c_parser_wrapper.py"}),
       "datetimeParse": fam(r"^to_datetime$|_array_strptime_with_fallback"),
       "pickleGzip": fam(r"^load$|decompress", None)[:6],
       "jsonIO": [r for r in rows if r["file"] in ("__init__.py", "encoder.py", "decoder.py") and r["fn"] in ("load", "loads", "dump", "dumps", "decode", "iterencode")][:8],
       "fitting": fam(r"fit|huber|glm|lbfgs|ols", None)[:15]}
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), indent=1)
for k, v in out.items():
    print(k, v if not isinstance(v, list) else [(r["file"], r["fn"], r["calls"], r["cumS"]) for r in v[:8]])
