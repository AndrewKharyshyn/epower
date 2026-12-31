#!/usr/bin/env python3
"""M464 (spec analyses/M464_spec.md): stage checkpoints for tools/run_ingest.py.

After every green stage of a full journaled run the files the stage created or changed are copied to runs/.checkpoints/<base>/<NN>_<id>/ together with a chain key
K_i = H(K_{i-1}, stage id, code hash of the stage). `run_ingest.py --resume` restores the longest prefix of the stored chain whose keys equal the recomputed ones and
executes only the first stage whose code (or any earlier input) changed and everything after it. The data state excludes source files and documentation-like inputs (they
are tracked through the stage code hash, which follows the static import closure and string constants naming repository files), so a code fix invalidates its own stage and
the later stages but not the earlier ones. A change to any data file, the raw listing or the XT_* environment changes the base key and invalidates the whole chain.
The release journal (tools/release_journal.py) is untouched: it snapshots the tree before anything is restored and rolls back on any failure, including a failed restore.
Library use: cp = Checkpoints(root, stages); cp.begin(); k, info = cp.try_restore(); ... cp.save(stage) after each green stage; cp.discard() after a green run."""
import ast, hashlib, json, os, platform, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import release_journal as RJ
import raw_identity as RI      # M929 (D1): the raw listing identity is by content

SRC_EXT = (".py", ".js", ".jsx", ".sh")
STORE = os.path.join("runs", ".checkpoints")
STAGE_ENV = ("XT_INGEST_LABEL", "XT_ALLOW_STALE_CARRY", "XT_RECOMPUTE_M119V2")
STAGE_ENV_ONLY = {"XT_ALLOW_STALE_CARRY": ("build_html",)}          # M575: read by one stage only: it must not change the hash of every stage whose code merely names it                         # M575: env inputs that only some stages read: hashed into those stages' code hash (when set), not into the base key
EXTRA_EXCLUDE_TOP = {"regen_cache"}                      # content-keyed cache: not part of the data state
CODELIKE_PREFIX = ("docs/", "tests/", "snapshots/")
CODELIKE_FILES = ("tools/ingest_stages.json", "CHANGELOG.md", "CLAUDE.md", "STATE.md", "state.json")
NO_CODE_HASH = ("CHANGELOG.md", "STATE.md", "state.json", "CLAUDE.md")          # M621 (P-02a): documentation written every milestone (M828: CLAUDE.md too: standing rules are never executed, and it sat in the closure of the first stage only); still code-like (excluded from the data state) but never part of a stage's code hash
NO_CODE_HASH_PREFIX = ("docs/history/changelog/",)                                                                   # M942: closed change-log months are documentation, never code
def no_code_hash(rel):
    """True for a file the code hash ignores: the exact-match list above or a documentation prefix."""
    return rel in NO_CODE_HASH or rel.startswith(NO_CODE_HASH_PREFIX)

NARROW_VIEWS = {"refresh_cohort_meta": {"xtrail_summary.jsx": r"COHORT_MIN_SUPPORT_DRIVES\s*=\s*\d+"}}   # M621 (P-02a): stage id -> file -> the only lines of it the stage reads (a jsx wording fix must not restart at this stage)
CI_YML = ".github/workflows/ci.yml"
LEAF_RULES = "analyses/leaf_guard_rules.json"      # M827: declared rules of the lost-leaf guard; tracked through the code hash of the leaf_guard stage only (MASKED_INPUTS), so a rule edit reruns that stage and not the whole chain
UNTRACKED = {CI_YML, LEAF_RULES}      # M722: outside the data state and the code-like state: an edit of ci.yml between runs (a new test line) must not discard the whole chain. It is tracked through the code hash of the stage that reads/writes it (MASKED_INPUTS), and that stage is rerun_on_resume so its anchor is rewritten after a restore
MASKED_INPUTS = {"ci_anchor": {CI_YML: r"(?s)\A.*?(--expect-master-md5\s+)[0-9a-f]{32}.*\Z"}, "leaf_guard": {LEAF_RULES: r"([\s\S]*)"}}      # stage id -> file -> regex whose group 1 is kept and the rest of the match masked (the stage rewrites exactly that value, so it differs before and after the stage)
ACCEPTED_PATTERN = "analyses/M713/accepted_failure_pattern.json"
STAGE_INPUTS = {"scenario_refresh": (ACCEPTED_PATTERN, "analyses/M713/pass_flip_ack.json"),"leaf_guard_early": (LEAF_RULES,), "prune_carried": (LEAF_RULES,)}      # M828 (audit): decision files that a stage reads by a path built at run time (not a string constant, so the closure walk misses it) and that are outside the data state (ack inputs): hashed raw into that stage's code term
DECLARED_READS = "analyses/M835_declared_reads.json"      # M835 (R9): referrers whose comment-only file-name mentions are not reads (the declaration is hashed into the code hash of every stage whose closure holds one)
NARROWED_MODULES = ("tools/stamp_common.py", "tools/leaf_guard.py")      # M829 (R4a): modules whose code hash, when IMPORTED by a stage (not the stage's own script), covers only the top-level statements that always run plus the definitions the importers can reach (used-symbol view): a pure-check fix (verify_declared; the leaf guard's own check and report code) no longer restarts the data stages that import the module for another function. Anything not provably an attribute use (a bare name, a star import, getattr/globals, a path string, a non-python referrer) hashes the whole file
_DYNAMIC = {"getattr", "setattr", "globals", "locals", "vars", "eval", "exec", "__import__", "import_module"}
MAX_BYTES = RJ.MAX_COPY_BYTES
_PATH_RE = re.compile(r"^[\w./\\-]+$")


def entry_order(names):
    """M919 follow-up: checkpoint entry folders are named '%02d_<stage id>'. A plain text sort puts '100_x' before '10_y', so any chain of more than 100 stages was read out of order and a resume restored only
    the first 10 stages (found when the M919 release run failed at stage 133). Sort by the integer prefix (a name without one goes last)."""
    def k(n):
        h = n.split("_", 1)[0]
        return (int(h) if h.isdigit() else 10 ** 9, n)
    return sorted(names, key=k)


class CheckpointError(RuntimeError):
    pass


is_ack_input = RJ.is_ack_input          # M609: single definition shared with the release journal (a rollback must not delete a late-written ack)


def is_codelike(rel):
    return is_ack_input(rel) or rel.endswith(SRC_EXT) or rel in CODELIKE_FILES or rel.startswith(CODELIKE_PREFIX) or (rel.startswith("analyses/") and rel.endswith(".md"))


def _on_comment_line(text, pos, rel=""):
    """M835 (R9): True when the line holding offset `pos` is a full-line comment (`//`, `/*`, `*`, `#`). An inline trailing comment or any code on the line is NOT a comment line (fail closed)."""
    a = text.rfind(chr(10), 0, pos) + 1
    b = text.find(chr(10), pos)
    line = text[a:b if b >= 0 else len(text)].strip()
    if "*/" in line and line.rsplit("*/", 1)[1].strip():
        return False                                         # code after a closing */ on the same line
    if line.startswith("*") and not line.startswith("*/"):   # a continuation line counts only inside a block comment that was opened at the start of an earlier line (a `*` line in a template literal is code)
        opened = max((m.start() for m in re.finditer(r"(?m)^[ 	]*/\*", text[:a])), default=-1)
        closed = text.rfind("*/", 0, a)
        if opened < 0 or closed > opened:
            return False
    return line.startswith(("//", "/*", "*") + (("#",) if rel.endswith(".sh") else ()))      # `#` is a comment only in shell (a JS #private field or shebang is code)


_REF_TOKEN = re.compile(r"[\w./\\-]+\.(?:py|jsx|js|sh|md)\b")
_PATHLIKE = re.compile(r"^[\w./\\-]+$")
_CMD_PREFIX = re.compile(r"^\s*(?:\w+=\S*\s+)*(?:python3?|py|node|bash|sh|npx|npm|cd)\b")      # optional leading VAR=value assignments
_REGEX_PREV = set("(,=:[!&|?{;+-*%~^") | {""}
_REGEX_KW = ("return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do")


def docstring_ids(tree):
    """M841: ids of the string Constant nodes that are docstrings (first statement of a module, class or function): prose, never a read target."""
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant) and isinstance(b.value.value, str):
                ids.add(id(b.value))
    return ids


def _code_positions(text, rel):
    """M841: -> `text` with every non-code position blanked to spaces (same length, newlines kept). Blanked: comments (JS `//` and `/* */`; shell `#` comments only: shell text is otherwise kept), everything outside string literals (JS/JSX prose,
    identifiers: a repository file can only be referenced through a string), and the content of string literals that are neither one path-like token (`x.json`, `./lib/y.js`) nor a command line
    starting with python / node / bash / sh / npx (`python semantic_gate.py`). Template literals containing `${` are kept whole (fail closed). The lexer handles quotes, templates, regex literals and
    comments; an unterminated quote ends at the line end (JSX text with an apostrophe)."""
    n = len(text)
    sh = rel.endswith(".sh")
    if sh:                                                        # shell: everything except `#` comments is command text (`python3 "$(S x.py)"`) and is kept
        out, i = list(text), 0
        while i < n:
            if text[i] in "\"'":                                  # quoted text: a `#` inside is not a comment
                j = text.find(text[i], i + 1)
                i = n if j < 0 else j + 1
            elif text[i] == "#" and (i == 0 or text[i - 1] in " \t\n;"):
                j = text.find("\n", i)
                j = n if j < 0 else j
                out[i:j] = " " * (j - i)
                i = j
            else:
                i += 1
        return "".join(out)
    out = [c if c == "\n" else " " for c in text]
    i = 0
    prev, prev_word = "", ""                                      # last significant char / word outside literals and comments
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == "/" and (prev in _REGEX_PREV or prev_word in _REGEX_KW):
            j, incls = i + 1, False                               # regex literal: skipped, never a reference
            while j < n and text[j] != "\n":
                if text[j] == "\\":
                    j += 1
                elif text[j] == "[":
                    incls = True
                elif text[j] == "]":
                    incls = False
                elif text[j] == "/" and not incls:
                    break
                j += 1
            i, prev, prev_word = j + 1, ")", ""
            continue
        if c in "\"'`":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                elif text[j] == "\n" and c != "`":
                    break
                j += 1
            body = text[i + 1:j]
            if (c == "`" and "${" in body) or _PATHLIKE.match(body.strip() or " ") or _CMD_PREFIX.match(body):
                out[i + 1:j] = text[i + 1:j]
            i, prev, prev_word = j + 1, '"', ""
            continue
        if c.isalnum() or c in "_$":
            k = i
            while k < n and (text[k].isalnum() or text[k] in "_$"):
                k += 1
            prev_word, prev = text[i:k], text[k - 1]
            i = k
            continue
        if not c.isspace():
            prev, prev_word = c, ""
        i += 1
    return "".join(out)


def _h(*parts):
    h = hashlib.sha256()
    for p in parts:
        h.update(str(p).encode("utf-8") + b"\0")
    return h.hexdigest()


class Checkpoints:
    def __init__(self, root, stages, store=None):
        self.root = os.path.abspath(root)
        self.stages = stages
        self.store = store or os.path.join(self.root, STORE)
        self._closure = {}
        self._shacache = {}
        self._refscache = {}
        self.chain_dir = None
        self.key = None
        self.prev = None          # {rel: sha} data state after the last restored / saved stage
        self.prev_aux = None      # {rel: sha} of the code-like files at the same point
        self.n = 0                # number of stages in the stored chain so far
        self.dead = False         # the chain ended (a stage could not be checkpointed)
        self.notes = []
        self.dropped = set()      # M835 (R9): (referrer, target) pairs whose comment-only edge was dropped (listed for the audit)

    # ------------------------------------------------------------------ state
    def _sha(self, p):
        st = os.stat(p)
        k = (st.st_size, st.st_mtime_ns)
        c = self._shacache.get(p)
        if c and c[0] == k and (c[2] - st.st_mtime_ns / 1e9) > 3:
            return c[1]
        import time
        sha = RJ._sha(p)
        self._shacache[p] = (k, sha, time.time())
        return sha

    def scan(self):
        """-> (data, aux, sizes): data = non-code-like files (path -> sha), aux = code-like files (path -> sha)."""
        data, aux, sizes = {}, {}, {}
        for d, dirs, files in os.walk(self.root):
            rel_d = os.path.relpath(d, self.root)
            if rel_d == ".":
                dirs[:] = [x for x in dirs if x not in RJ.EXCLUDE_TOP and x not in RJ.EXCLUDE_ANY and x not in EXTRA_EXCLUDE_TOP]
            else:
                dirs[:] = [x for x in dirs if x not in RJ.EXCLUDE_ANY]
            for f in files:
                if f.endswith(RJ.EXCLUDE_SUFFIX) or RJ.skip_root_file(rel_d, f):
                    continue
                p = os.path.join(d, f)
                if os.path.islink(p) or not os.path.isfile(p):
                    continue
                rel = os.path.relpath(p, self.root).replace(os.sep, "/")
                if rel in UNTRACKED:
                    continue
                (aux if is_codelike(rel) else data)[rel] = self._sha(p)
                sizes[rel] = os.path.getsize(p)
        for rel in self.record_only(data, aux):                  # M913: milestone record files that no code names are not part of the data state
            data.pop(rel, None)
        return data, aux, sizes

    def record_only(self, data, aux):
        """M913 (resume robustness): a top-level analyses/*.json file that NO stage can read or write is a record (evidence, audit, state diff, map written once by a person or a one-off
        tool), not a pipeline input: editing it between runs must not change the base key and discard the whole chain (cost about 4 h twice in M908). A file is a record only when
        (a) neither its file name nor its stem occurs in any stage-reachable source text (tools/ and root *.py/*.js/*.jsx/*.sh, tools/ingest_stages.json; tests/ and docs/ do not count),
        (b) it is not a declared output of any stage, (c) it is not a STAGE_INPUTS entry. Residual risk, documented: a stage that builds such a path at run time from pieces is not seen
        (declare it in STAGE_INPUTS, as for the ack inputs). Set XT_CHECKPOINT_TRACK_ALL_DATA=1 to restore the old behaviour (every non-code data file is part of the base key)."""
        if os.environ.get("XT_CHECKPOINT_TRACK_ALL_DATA") == "1":
            return set()
        cands = [r for r in data if r.startswith("analyses/") and r.count("/") == 1 and r.endswith(".json")]
        if not cands:
            return set()
        corpus = self._ref_corpus(aux)
        declared = {o for s in self.stages for o in (s.get("outputs") or [])} | {x for v in STAGE_INPUTS.values() for x in v}
        out = set()
        for r in cands:
            base = os.path.basename(r)
            if r in declared or base in corpus or base[:-5] in corpus:
                continue
            out.add(r)
        return out

    def _ref_corpus(self, aux):
        """Concatenated text of every stage-reachable source file (memoised on the code-like state)."""
        key = _h(json.dumps(sorted(aux.items())))
        c = getattr(self, "_corpus", None)
        if c and c[0] == key:
            return c[1]
        parts = []
        for rel in aux:
            if rel.startswith(("tests/", "docs/", "snapshots/")) or not (rel.endswith(SRC_EXT) or rel == "tools/ingest_stages.json"):
                continue
            try:
                parts.append(open(os.path.join(self.root, rel), encoding="utf-8", errors="replace").read())
            except OSError:
                pass
        text = "\n".join(parts)
        self._corpus = (key, text)
        return text

    def env_identity(self):
        return _h(*self.env_components().values())

    def env_components(self):
        """M610a: the parts of the environment identity, by name (their values joined in this order are the identity)."""
        raw = os.path.join(self.root, "raw")
        listing = RI.raw_listing_identity(raw)               # M929 (D1): (name, size, sha256 of the content); a same-size, preserved-timestamp replacement changes the key
        xt = {k: v for k, v in sorted(os.environ.items()) if k.startswith("XT_") and k != "XT_RAW_DIR" and not k.startswith("XT_ACK_") and not k.startswith("XT_RUN_") and k != "XT_RESUME_RESTORED" and k not in STAGE_ENV}      # M575: acks are consulted only by the stage that stops on them
        import subprocess
        try:                                                   # blobs of the files that stages read from git (leaf_guard git:HEAD, m321 update): a code-only commit does not change them
            head = subprocess.run(["git", "rev-parse", "HEAD:summary_arrays.json", "HEAD:summary_config.json", "HEAD:drive_master.csv"], cwd=self.root, capture_output=True, text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            head = "nogit"
        import run_fingerprint as RF
        return {"raw listing": json.dumps(listing), "XT_* variables": json.dumps(xt), "python version": "%d.%d" % sys.version_info[:2], "platform": platform.system(),
                "cloud inputs": json.dumps(RF.cloud_inputs_identity(self.root)),       # M998 audit (issue 04): the content of the export archives (or of the store), not only its path
                "tool versions": json.dumps(RF._versions(), sort_keys=True, default=str), "git blobs of summary_arrays/summary_config/drive_master at HEAD": head}

    # ------------------------------------------------------------------ code hash
    def declared_referrers(self):
        """M835 (R9): {referrer: reason} from analyses/M835_declared_reads.json (memoised by size and mtime; a missing or unreadable file declares nothing = the old, broader closure)."""
        p = os.path.join(self.root, DECLARED_READS)
        try:
            st = os.stat(p)
            k = (st.st_size, st.st_mtime_ns)
            if getattr(self, "_decl", (None,))[0] != k:
                with open(p, encoding="utf-8") as f:
                    self._decl = (k, dict(json.load(f).get("commentOnlyReferrers") or {}))
                self._refscache.clear()
                self._closure.clear()
            return self._decl[1]
        except (OSError, ValueError, AttributeError, TypeError):
            if getattr(self, "_decl", (None,))[0] is not None:
                self._decl = (None, {})
                self._refscache.clear()
                self._closure.clear()
            return {}

    def _resolve(self, name, rel_to=None):
        for base in ([os.path.dirname(rel_to)] if rel_to else []) + ["", "tools"]:
            p = os.path.normpath(os.path.join(self.root, base, name))
            if os.path.isfile(p) and os.path.abspath(p).startswith(self.root):
                return os.path.relpath(p, self.root).replace(os.sep, "/")
        return None

    def _refs(self, rel):
        """M828: memoised per (file, size, mtime): the closure walk used to re-parse every shared module once per stage root (about 240 s for the 122 stages)."""
        try:
            st = os.stat(os.path.join(self.root, rel))
            k = (rel, st.st_size, st.st_mtime_ns)
        except OSError:
            return self._refs_uncached(rel)
        v = self._refscache.get(k)
        if v is None:
            v = self._refscache[k] = self._refs_uncached(rel)
        return set(v)

    def _refs_uncached(self, rel):
        """Repository files referenced by one source file: local imports and string constants naming existing files."""
        p = os.path.join(self.root, rel)
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            return set()
        out = set()
        if rel.endswith(".py"):
            try:
                tree = ast.parse(text)
            except SyntaxError:
                tree = None
            if tree is not None:
                docs = docstring_ids(tree)
                for n in ast.walk(tree):
                    if id(n) in docs:
                        continue
                    mods = []
                    if isinstance(n, ast.Import):
                        mods = [a.name for a in n.names]
                    elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                        mods = [n.module] + [n.module + "." + a.name for a in n.names]
                    for m in mods:
                        r = self._resolve(m.replace(".", "/") + ".py", rel)
                        if r:
                            out.add(r)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.match(r"^[A-Za-z_]\w*$", n.value):     # __import__('mod') / import_module('mod')
                        r = self._resolve(n.value + ".py", rel)
                        if r:
                            out.add(r)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 200 and _PATH_RE.match(n.value):
                        r = self._resolve(n.value.replace("\\", "/"), rel)
                        if r and not r.startswith("raw/"):
                            out.add(r)
        else:
            declared = rel in self.declared_referrers()
            in_code = {}
            code = _code_positions(text, rel)                  # M841: tokens in comments, JSX/prose text and prose string literals create no edge
            for m in _REF_TOKEN.finditer(code):
                r = self._resolve(m.group(0).replace("\\", "/"), rel)
                if r:
                    out.add(r)
                    if not declared or not r.endswith(".md") or not _on_comment_line(text, m.start(), rel):
                        in_code[r] = True             # M835 (R9, review R9-2): only .md targets can be dropped; any occurrence outside a full-line comment keeps the edge
            if declared:
                dropped = {r for r in out if not in_code.get(r)}
                self.dropped.update((rel, r) for r in dropped)
                out = out - dropped
        out.discard(rel)
        return {r for r in out if is_codelike(r) and not no_code_hash(r)}      # data files are covered by the data state, not by the code hash

    def closure(self, rel, narrow=()):
        """Static closure: source files are followed for imports and named files; any other referenced file (documentation, CHANGELOG) is a leaf."""
        return self.closure_views(rel, narrow)[0]

    def closure_views(self, rel, narrow=()):
        """-> (sorted files, {narrowed module: None (whole file) | frozenset of the attribute names its importers use}). M829 (R4a): the second part drives the used-symbol hash of NARROWED_MODULES."""
        key = (rel, tuple(sorted(narrow)))
        if key in self._closure:
            return self._closure[key]
        seen, todo, uses = set(), [rel], {}
        if rel in NARROWED_MODULES:
            uses[rel] = None                                  # the stage's own script: always the whole file
        while todo:
            r = todo.pop()
            if r in seen:
                continue
            seen.add(r)
            if r.endswith(SRC_EXT) and r not in narrow:       # a narrowed file is hashed by its read lines only and not followed
                refs = self._refs(r)
                um = self._use_map(r) if r.endswith(".py") else {}
                for t in refs:
                    if t in NARROWED_MODULES:
                        u = um.get(t)                          # missing (a string / non-python reference) = whole file
                        uses[t] = None if (u is None or (t in uses and uses[t] is None)) else (uses.get(t, frozenset()) | u)
                todo.extend(refs - seen)
        self._closure[key] = (sorted(seen), uses)
        return self._closure[key]

    def _use_map(self, rel):
        """{narrowed module: frozenset of attribute names the file uses, or None for 'whole module'} for the imports of NARROWED_MODULES in one python file (memoised)."""
        try:
            st = os.stat(os.path.join(self.root, rel))
            k = ("uses", rel, st.st_size, st.st_mtime_ns)
        except OSError:
            return {}
        v = self._refscache.get(k)
        if v is None:
            v = self._refscache[k] = self._use_map_uncached(rel)
        return v

    def _use_map_uncached(self, rel):
        """M829 (audit C1): conservative. Whole file (None) unless every reference to the module in this file is a provable attribute use of an import alias."""
        try:
            tree = ast.parse(open(os.path.join(self.root, rel), encoding="utf-8", errors="replace").read())
        except (OSError, SyntaxError):
            return {}
        targets = {t: os.path.basename(t)[:-3] for t in NARROWED_MODULES}
        out, aliases, names = {}, {t: set() for t in NARROWED_MODULES}, {t: set() for t in NARROWED_MODULES}
        whole = set()
        nodes = list(ast.walk(tree))
        dynamic = any(isinstance(n, ast.Name) and n.id in _DYNAMIC or isinstance(n, ast.Attribute) and n.attr in _DYNAMIC for n in nodes)
        dynamic = dynamic or any(isinstance(n, ast.Attribute) and n.attr in ("modules", "__dict__") or isinstance(n, ast.Name) and n.id in ("inspect", "runpy", "importlib") for n in nodes)
        for n in nodes:
            if isinstance(n, ast.Import):
                for a in n.names:
                    for t, mod in targets.items():
                        dotted = t[:-3].replace("/", ".")
                        if a.name == mod or a.name == dotted:
                            if a.asname or "." not in a.name:
                                aliases[t].add(a.asname or a.name)
                            else:
                                whole.add(t)                     # `import tools.stamp_common` without `as`: the use is `tools.stamp_common.x`
            elif isinstance(n, ast.ImportFrom):
                for t, mod in targets.items():
                    pkg = os.path.dirname(t).replace("/", ".")
                    if n.level and (n.module == mod or any(a.name == mod for a in n.names)):
                        whole.add(t)                             # relative import of the module
                    elif n.level == 0 and n.module in (mod, pkg + "." + mod):
                        for a in n.names:
                            if a.name == "*":
                                whole.add(t)
                            else:
                                names[t].add(a.name)
                    elif n.level == 0 and any(a.name == mod for a in n.names):
                        if n.module == pkg:                      # from tools import stamp_common [as X]
                            for a in n.names:
                                if a.name == mod:
                                    aliases[t].add(a.asname or a.name)
                        else:
                            whole.add(t)                         # the module reached through another package / module
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                v = n.value.replace(chr(92), "/")
                for t, mod in targets.items():
                    if v == mod or v.endswith(mod + ".py") or v.endswith("/" + mod):
                        whole.add(t)                             # a file path to the module as a string: not a provable import use (a bare module name is covered by the sys.modules / importlib / __import__ rule)
            elif isinstance(n, ast.Attribute):
                for t, mod in targets.items():
                    if n.attr == mod:
                        whole.add(t)                             # `pkg.stamp_common` / `a.stamp_common.x`: reached through another object
        attr_values = {id(n.value) for n in nodes if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
        for t in NARROWED_MODULES:
            al = aliases[t]
            if t in whole or dynamic or (not al and not names[t]):          # an imported but never used alias is whole, never empty
                out[t] = None
                continue
            used, ok = set(names[t]), True
            for n in nodes:
                if isinstance(n, ast.Name) and n.id in al and id(n) not in attr_values:
                    ok = False
                elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in al:
                    used.add(n.attr)
            if al and not any(isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in al for n in nodes) and not names[t]:
                ok = False
            out[t] = frozenset(used) if ok else None
        return out

    def _symbol_sha(self, rel, used):
        """Hash of a module's used-symbol view: every top-level statement that is not a plain def (imports, constants, dispatch tables, the docstring) plus the plain definitions reachable from `used` through names,
        in SOURCE ORDER with an excluded definition replaced by a placeholder of its name (byte-exact source text of what is kept). The `if __name__ == "__main__":` block never runs on import and is excluded.
        M829 (audit C1): the module hashes WHOLE when it uses a decorator, a class, a call in a def's defaults or annotations, an `if __name__` test that is not a plain `==`, sys.modules / __dict__ / inspect,
        a dynamic-name facility, or binds a name by both a def and an assignment (constructs whose import-time effects a name walk does not see), or cannot be parsed."""
        p = os.path.join(self.root, rel)
        text = open(p, encoding="utf-8", errors="replace", newline="").read()
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return RJ._sha(p)
        walk = list(ast.walk(tree))
        if any(isinstance(n, ast.Name) and n.id in _DYNAMIC or isinstance(n, ast.Attribute) and n.attr in _DYNAMIC for n in walk):
            return RJ._sha(p)
        if any(isinstance(n, ast.Attribute) and n.attr in ("modules", "__dict__") or isinstance(n, ast.Name) and n.id in ("inspect", "runpy", "importlib") for n in walk):
            return RJ._sha(p)
        for n in walk:
            if isinstance(n, ast.ClassDef) or isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.decorator_list:
                return RJ._sha(p)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                dflt = list(n.args.defaults) + [d for d in n.args.kw_defaults if d is not None]
                ann = [x for x in ([n.returns] if getattr(n, "returns", None) else []) + [a.annotation for a in n.args.args + n.args.kwonlyargs if a.annotation]]
                if any(isinstance(x, ast.Call) for d in dflt + ann for x in ast.walk(d)):
                    return RJ._sha(p)
        defs = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        bound = [t.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)) for t in ((n.targets if isinstance(n, ast.Assign) else [n.target])) if isinstance(t, ast.Name)]
        if any(b in defs for b in bound):
            return RJ._sha(p)

        def is_name_test(n):
            return isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name) and n.test.left.id == "__name__"
        for n in tree.body:
            if is_name_test(n) and not (len(n.test.ops) == 1 and isinstance(n.test.ops[0], ast.Eq) and isinstance(n.test.comparators[0], ast.Constant) and n.test.comparators[0].value == "__main__" and not n.orelse):
                return RJ._sha(p)
        lines = text.splitlines(keepends=True)
        main_blocks = [n for n in tree.body if is_name_test(n)]
        fixed = [n for n in tree.body if n not in defs.values() and n not in main_blocks]

        def refs(node):
            return {x.id for x in ast.walk(node) if isinstance(x, ast.Name)} | {x.attr for x in ast.walk(node) if isinstance(x, ast.Attribute)}
        todo = [d for d in defs if d in used]
        for n in fixed:
            todo.extend(r for r in refs(n) if r in defs)
        keep = set()
        while todo:
            d = todo.pop()
            if d in keep:
                continue
            keep.add(d)
            todo.extend(r for r in refs(defs[d]) if r in defs and r not in keep)

        def seg(n):
            return "".join(lines[n.lineno - 1:n.end_lineno])
        parts = []
        for n in tree.body:
            if n in main_blocks:
                parts.append(("main", ""))
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                parts.append(("def", seg(n)) if n.name in keep else ("skip", n.name))
            else:
                parts.append(("stmt", seg(n)))
        return _h("symbols", json.dumps(parts))

    def narrow_for(self, stage):
        """M621: files the stage reads only in part (see NARROW_VIEWS); shared with tools/stage_order.py so the lint and the hash agree."""
        return tuple(NARROW_VIEWS.get(stage["id"], {}))

    def _narrow_sha(self, rel, pattern):
        lines = [ln.strip() for ln in open(os.path.join(self.root, rel), encoding="utf-8", errors="replace").read().splitlines() if re.search(pattern, ln)]
        return _h(pattern, json.dumps(lines))

    def _masked_sha(self, rel, pattern):
        text = open(os.path.join(self.root, rel), encoding="utf-8", errors="replace", newline="").read()
        return _h(pattern, re.sub(pattern, r"\g<1><masked>", text))

    def code_hash(self, stage, inputs=True):
        narrow = NARROW_VIEWS.get(stage["id"], {})
        files, uses = set(), {}
        for a in stage["cmd"]:
            r = self._resolve(a.replace("\\", "/")) if _PATH_RE.match(a) else None
            if r and is_codelike(r) and not no_code_hash(r):           # M722: a data file named on the command line (`--out analyses/x.json`, an input) is covered by the data state; hashing its content made the key of a stage that writes its own named output differ before and after the stage ran, so the chain broke at that stage
                fl, us = self.closure_views(r, tuple(narrow))
                files |= set(fl)
                for t, u in us.items():                                   # M829 (R4a): None (whole file) dominates over any used-symbol set
                    uses[t] = None if (u is None or (t in uses and uses[t] is None)) else (uses.get(t, frozenset()) | u)
        body = [(f, self._narrow_sha(f, narrow[f]) if f in narrow else self._symbol_sha(f, uses[f]) if uses.get(f) is not None else RJ._sha(os.path.join(self.root, f))) for f in sorted(files) if os.path.isfile(os.path.join(self.root, f))]
        masked = [(f, self._masked_sha(f, pat)) for f, pat in sorted(MASKED_INPUTS.get(stage["id"], {}).items()) if os.path.isfile(os.path.join(self.root, f))]
        if masked:
            body = body + masked
        extra = [(f, RJ._sha(os.path.join(self.root, f))) for f in sorted(STAGE_INPUTS.get(stage["id"], ())) if inputs and os.path.isfile(os.path.join(self.root, f))]
        decl = self.declared_referrers()
        if decl and any(f in decl for f in files) and os.path.isfile(os.path.join(self.root, DECLARED_READS)):
            extra.append((DECLARED_READS, RJ._sha(os.path.join(self.root, DECLARED_READS))))            # M835 (R9): editing the declaration restarts exactly the stages whose closure holds a declared referrer
        if extra:
            body = body + extra
        definition = {k: stage.get(k) for k in ("id", "cmd", "env", "outputs")}
        envs = []
        for v in STAGE_ENV:
            if v in STAGE_ENV_ONLY and stage["id"] not in STAGE_ENV_ONLY[v]:
                continue
            if v in os.environ and any(v in open(os.path.join(self.root, f), encoding="utf-8", errors="replace").read() for f, _ in body if f.endswith(SRC_EXT)):
                envs.append((v, os.environ[v]))
        if envs:                                                # unchanged hash for stages that do not read a set variable (checkpoints stay valid)
            return _h(json.dumps(definition, sort_keys=True), json.dumps(body), json.dumps(envs))
        return _h(json.dumps(definition, sort_keys=True), json.dumps(body))

    def chain_code(self, stage):
        """M828 (R1a): the code term of a stage's chain key. A gate stage (`"gate": true` in tools/ingest_stages.json) writes no data, so downstream data cannot depend on its code: it contributes a constant and its own
        code hash is recorded in the entry (gateCode) and compared on restore. Fail closed: a gate stage that does write a file ends the chain (see save)."""
        return "gate" if stage.get("gate") else "observer" if stage.get("observer") else self.code_hash(stage)

    # ------------------------------------------------------------------ chain
    def begin(self):
        data, aux, _ = self.scan()
        self.prev, self.prev_aux = data, aux
        comps = self.env_components()
        self.base_parts = {"data": data, "env": {k: _h(v) for k, v in comps.items()}}
        self.base = _h(json.dumps(sorted(data.items())), _h(*comps.values()))
        self.key = self.base
        self.chain_dir = os.path.join(self.store, self.base[:16])
        return self.base

    def _entry_dir(self, i, sid):
        return os.path.join(self.chain_dir, "%02d_%s" % (i, sid))

    def _load_entries(self):
        out = []
        if os.path.isdir(self.chain_dir):
            for n in entry_order(os.listdir(self.chain_dir)):
                ep = os.path.join(self.chain_dir, n, "entry.json")
                if os.path.isfile(ep):
                    out.append((n, json.load(open(ep, encoding="utf-8"))))
        return out

    def try_restore(self):
        """Restore the longest valid prefix. -> (k, info). Raises CheckpointError when the restored tree does not match the recorded state (caller rolls back)."""
        entries = self._load_entries()
        k, key, applied, stale_observers = 0, self.base, [], []
        for i, s in enumerate(self.stages):
            if i >= len(entries):
                break
            name, e = entries[i]
            key = _h(key, s["id"], self.chain_code(s))
            if e.get("id") != s["id"] or e.get("key") != key or not e.get("restorable") or s.get("resumable") is False:
                break
            if s.get("gate") and not s.get("rerun_on_resume") and e.get("gateCode") != self.code_hash(s):         # M828 (audit): the gate's own code changed (or the entry predates gate keys): restore stops before it, so it is decided on the state at its own position; a gate that always re-runs on resume (static_preflight) needs no check
                break
            if s.get("observer") and e.get("observerCode") != self.code_hash(s):              # M829 (R4b): an observer's code changed (or the entry predates the flag): its stored report is stale, the chain is not broken (nothing downstream reads it); listed in the info
                stale_observers.append(s["id"])
            applied.append((name, e))
            k = i + 1
        if not k:
            info = {"reason": "no valid checkpoint chain for this base state" if not entries else "first stage changed or chain not restorable"}
            if not entries:
                mr = self.miss_reason()
                if mr:
                    info["missReason"] = mr
            self.discard()
            self.n = 0
            return 0, info
        for name, e in applied:
            for rel in e["deleted"]:
                p = os.path.join(self.root, rel)
                if os.path.exists(p):
                    os.remove(p)
            for rel in e["written"]:
                RJ._atomic_copy(os.path.join(self.chain_dir, name, "files", rel), os.path.join(self.root, rel))
        data, aux, _ = self.scan()
        if _h(json.dumps(sorted(data.items()))) != applied[-1][1]["post"]:
            raise CheckpointError("restored tree does not match the recorded state after stage %s" % applied[-1][1]["id"])
        self.prev, self.prev_aux, self.key, self.n = data, aux, applied[-1][1]["key"], k
        self._stale_tail = [name for name, _e in entries[k:]]              # M575: the stale tail is removed lazily, at the first save of this run: a run killed before any new stage finished keeps the stored chain
        info = {"restoredStages": k, "lastRestored": applied[-1][1]["id"], "firstExecuted": self.stages[k]["id"] if k < len(self.stages) else None}
        stale_observers = [x for x in stale_observers if x in [a[1]["id"] for a in applied]]
        if stale_observers:
            info["staleObserverReports"] = stale_observers
        if k < len(entries) or k < len(self.stages):
            info["reason"] = "stage %s: code or earlier inputs changed, or no checkpoint" % (self.stages[k]["id"] if k < len(self.stages) else "-")
        return k, info

    def miss_reason(self, limit=8):
        """M610a (spec R2): why no stored chain matches the current base key: compare the current parts with the most recently written other chain (base.json). None if there is none."""
        try:
            others = [os.path.join(self.store, d) for d in os.listdir(self.store) if os.path.join(self.store, d) != self.chain_dir]
            others = [d for d in others if os.path.isfile(os.path.join(d, "base.json"))]
            if not others or not getattr(self, "base_parts", None):
                return None
            prev = json.load(open(os.path.join(max(others, key=lambda d: os.path.getmtime(os.path.join(d, "base.json"))), "base.json"), encoding="utf-8"))
        except (OSError, ValueError):
            return None
        cur = self.base_parts
        parts = []
        for label, names in (("data file changed", sorted(r for r in cur["data"] if r in prev["data"] and cur["data"][r] != prev["data"][r])),
                             ("data file added", sorted(r for r in cur["data"] if r not in prev["data"])),
                             ("data file removed", sorted(r for r in prev["data"] if r not in cur["data"]))):
            if names:
                parts.append("%s: %s%s" % (label, ", ".join(names[:limit]), " (+%d more)" % (len(names) - limit) if len(names) > limit else ""))
        env = sorted(k for k in cur["env"] if cur["env"][k] != prev["env"].get(k))
        if env:
            parts.append("environment differs: " + ", ".join(env))
        return "; ".join(parts) or "base key differs from the stored chain in a way the stored parts do not show"

    def save(self, stage):
        """Record the files the (green) stage created / changed / deleted. Never raises: a stage that cannot be checkpointed ends the chain."""
        if self.dead:
            return
        try:
            i = self.n
            for name in getattr(self, "_stale_tail", []):
                shutil.rmtree(os.path.join(self.chain_dir, name), ignore_errors=True)
            self._stale_tail = []
            if i == 0 and os.path.isdir(self.chain_dir):                      # a fresh (non-resumed) chain replaces the stored one
                shutil.rmtree(self.chain_dir, ignore_errors=True)
            data, aux, sizes = self.scan()
            written = {r: s for r, s in data.items() if self.prev.get(r) != s}
            deleted = sorted(r for r in self.prev if r not in data)
            restorable = aux == self.prev_aux and all(sizes[r] <= MAX_BYTES for r in written)
            if stage.get("gate") and (written or deleted):                       # M828: fail closed: a gate stage must write nothing, otherwise its code would matter downstream
                self.notes.append("gate stage %s wrote %d file(s): chain ends here (a gate stage must write no data)" % (stage["id"], len(written) + len(deleted)))
                self.dead = True
                return
            if stage.get("observer"):                                            # M829 (R4b): fail closed: an observer may write only its declared outputs (nothing downstream may depend on its code)
                stray = sorted((set(written) | set(deleted)) - set(stage.get("outputs") or []))
                if stray:
                    self.notes.append("observer stage %s wrote undeclared file(s) %s: chain ends here" % (stage["id"], ", ".join(stray[:3])))
                    self.dead = True
                    return
            self.key = _h(self.key, stage["id"], self.chain_code(stage))
            ed = self._entry_dir(i, stage["id"])
            os.makedirs(ed, exist_ok=True)
            if i == 0 and getattr(self, "base_parts", None):                     # M610a: the parts of the base key, so a later miss can say what differed
                json.dump(self.base_parts, open(os.path.join(self.chain_dir, "base.json"), "w", encoding="utf-8", newline="\n"))
            if restorable:
                for r in written:
                    RJ._atomic_copy(os.path.join(self.root, r), os.path.join(ed, "files", r))
            else:
                self.notes.append("stage %s not checkpointed (writes a source/doc file or a file above %d bytes)" % (stage["id"], MAX_BYTES))
            tmp = os.path.join(ed, "entry.json.tmp")
            json.dump({"id": stage["id"], "key": self.key, "post": _h(json.dumps(sorted(data.items()))), "written": written, "deleted": deleted, "restorable": restorable,
                       **({"gateCode": self.code_hash(stage)} if stage.get("gate") else {}), **({"observerCode": self.code_hash(stage)} if stage.get("observer") else {})},
                      open(tmp, "w", encoding="utf-8", newline="\n"))
            os.replace(tmp, os.path.join(ed, "entry.json"))
            if i == 0 and getattr(self, "run_started_at", None):                  # M611: the start of the run that began this chain; a resumed run adopts it (one coherent stamp instant)
                json.dump({"runStartedAt": self.run_started_at}, open(os.path.join(self.chain_dir, "chain_start.json"), "w", encoding="utf-8", newline="\n"))
            self.prev, self.prev_aux, self.n = data, aux, i + 1
            if not restorable:
                self.dead = True
        except Exception as ex:                                              # checkpoints are an optimisation; never fail the ingestion because of them
            self.notes.append("checkpoint of %s failed: %r" % (stage["id"], ex))
            self.dead = True

    def chain_start(self):
        """M611: ISO start of the run that began the stored chain, or None (no record)."""
        try:
            return json.load(open(os.path.join(self.chain_dir, "chain_start.json"), encoding="utf-8")).get("runStartedAt")
        except (OSError, ValueError, AttributeError, TypeError):
            return None

    def discard(self):
        if self.chain_dir:
            shutil.rmtree(self.chain_dir, ignore_errors=True)
