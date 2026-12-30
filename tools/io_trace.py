"""M991 (rerun-cost step 2), report-only: what each ingestion stage really reads and writes -> <run dir>/io_trace.json.
Files come from the hook in tools/io_trace_hook (Python processes only; node stages record no files), top-level payload keys written from a before / after comparison of summary_arrays.json."""
import hashlib, json, os

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "io_trace_hook")


class Trace:
    def __init__(self, root, run_dir):
        self.path, self.run_dir = os.path.join(root, "summary_arrays.json"), run_dir
        self.enabled = os.environ.get("XT_IO_TRACE") != "0"
        self.stages, self._sha, self._keys = {}, None, {}

    def _payload_keys(self):
        with open(self.path, "rb") as f:
            raw = f.read()
        sha = hashlib.sha256(raw).hexdigest()
        if sha != self._sha:
            self._sha = sha
            self._keys = {k: hashlib.sha256(json.dumps(v, sort_keys=True).encode("utf-8")).hexdigest() for k, v in json.loads(raw.decode("utf-8")).items()}
        return self._keys

    def before(self, sid, env):
        if not self.enabled:
            return
        try:
            self._before = dict(self._payload_keys())
            env["XT_IO_TRACE_FILE"] = os.path.join(self.run_dir, sid + ".io.jsonl")
            env["PYTHONPATH"] = HOOK + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        except Exception as e:          # report-only: never fails an ingestion
            self.stages[sid] = {"error": repr(e)}

    def after(self, sid):
        if not self.enabled:
            return
        try:
            now, old = self._payload_keys(), getattr(self, "_before", {})
            rec = {"reads": set(), "writes": set(), "keysRead": set()}
            p = os.path.join(self.run_dir, sid + ".io.jsonl")
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    for line in f:
                        for k, v in json.loads(line).items():
                            rec[k].update(v)
            out = {k: sorted(v) for k, v in rec.items()}
            out["keysWritten"] = sorted(k for k in set(old) | set(now) if old.get(k) != now.get(k))
            self.stages[sid] = out
            with open(os.path.join(self.run_dir, "io_trace.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(self.stages, f, indent=1)
        except Exception as e:
            self.stages[sid] = {"error": repr(e)}
