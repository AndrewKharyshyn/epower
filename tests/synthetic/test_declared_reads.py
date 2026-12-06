"""M835 (R9): comment-only file-name mentions of a DECLARED referrer (analyses/M835_declared_reads.json) are not reads of a stage; every other mention is. Fail closed:
only .md targets, only full-line comments (`#` only in shell), declaration edits restart the stage, and the needs audit (tools/stage_order.py) still flags an undeclared read of a later stage's output."""
import json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import ingest_checkpoint as ICP
import stage_order as SO


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


STAGE = {"id": "web", "title": "t", "cmd": ["node", "web.js"]}


def hashes(root, declared=True):
    if declared:
        write(os.path.join(root, ICP.DECLARED_READS), json.dumps({"commentOnlyReferrers": {"web.js": "toy"}}))
    elif os.path.exists(os.path.join(root, ICP.DECLARED_READS)):
        os.remove(os.path.join(root, ICP.DECLARED_READS))
    cp = ICP.Checkpoints(root, [STAGE])
    return cp.code_hash(STAGE), cp


def main():
    tmp = tempfile.mkdtemp(prefix="xt_dr_")
    try:
        root = os.path.join(tmp, "r")
        write(os.path.join(root, "analyses", "spec.md"), "v1")
        write(os.path.join(root, "lib.js"), "module.exports = 1;\n")
        # (a) declared referrer, comment-only .md mention: editing the spec does not change the stage key; the edge is listed as dropped
        write(os.path.join(root, "web.js"), "// see analyses/spec.md\n/* analyses/spec.md */\n/*\n * analyses/spec.md\n */\nconst l = require('./lib.js');\n")
        h1, cp = hashes(root)
        assert "analyses/spec.md" not in cp.closure("web.js"), cp.closure("web.js")      # M841: comment tokens are never edges (the M835 declaration is now redundant, kept as a record)
        write(os.path.join(root, "analyses", "spec.md"), "v2")
        assert hashes(root)[0] == h1, "a comment-only mention is not a read"
        # a real dependency still restarts the stage
        write(os.path.join(root, "lib.js"), "module.exports = 2;\n")
        assert hashes(root)[0] != h1
        write(os.path.join(root, "lib.js"), "module.exports = 1;\n")
        # (b) same mention in code (string literal, or a trailing comment after code) keeps the edge: editing the spec restarts the stage
        for body in ("const s = 'analyses/spec.md';\n", "/* c */ f('analyses/spec.md');\n"):
            write(os.path.join(root, "web.js"), "// analyses/spec.md\n" + body)
            write(os.path.join(root, "analyses", "spec.md"), "v1"); ha, cpa = hashes(root)
            write(os.path.join(root, "analyses", "spec.md"), "v2"); hb, _ = hashes(root)
            assert ha != hb and "analyses/spec.md" in cpa.closure("web.js"), body
        # (b2) review findings: code after a closing */ on a `*` line, and a `*` line inside a template literal, keep the edge
        for body in ("/* c\n */ const t = require('analyses/spec.md');\n", "const t = `${1}\n * analyses/spec.md\n`;\n"):
            write(os.path.join(root, "web.js"), body)
            write(os.path.join(root, "analyses", "spec.md"), "v1"); ha, cpa = hashes(root)
            assert "analyses/spec.md" in cpa.closure("web.js"), body
        write(os.path.join(root, "web.js"), "/*\n * analyses/spec.md\n */\nconst a = 1;\n")
        assert "analyses/spec.md" not in hashes(root)[1].closure("web.js"), "a continuation line inside a real block comment is dropped"
        # (c) not declared: M841 applies the comment rule to every referrer (a comment mention is not an edge)
        write(os.path.join(root, "web.js"), "// analyses/spec.md\n")
        write(os.path.join(root, "analyses", "spec.md"), "v1"); ha, _ = hashes(root, declared=False)
        write(os.path.join(root, "analyses", "spec.md"), "v2"); hb, _ = hashes(root, declared=False)
        assert ha == hb
        # (d) only .md targets: a comment mention of a .js file stays an edge; `#` is a comment only in a .sh referrer
        write(os.path.join(root, "web.js"), "// lib.js\n")
        h_l1, _ = hashes(root); write(os.path.join(root, "lib.js"), "module.exports = 3;\n"); h_l2, _ = hashes(root)
        assert h_l1 == h_l2, "M841: a comment mention of a .js file is not an edge either"
        write(os.path.join(root, "web.js"), "const l = require('./lib.js');\n")
        h_l1, _ = hashes(root); write(os.path.join(root, "lib.js"), "module.exports = 4;\n"); h_l2, _ = hashes(root)
        assert h_l1 != h_l2, "a real require stays an edge"
        write(os.path.join(root, "web.js"), "# analyses/spec.md\n")
        write(os.path.join(root, "analyses", "spec.md"), "v1"); ha, _ = hashes(root)
        write(os.path.join(root, "analyses", "spec.md"), "v2"); hb, _ = hashes(root)
        assert ha == hb, "bare text outside a string is not a reference in a .js file"
        # (e) editing the declaration restarts the stage
        write(os.path.join(root, "web.js"), "// analyses/spec.md\n")
        ha, _ = hashes(root)
        write(os.path.join(root, ICP.DECLARED_READS), json.dumps({"commentOnlyReferrers": {"web.js": "toy", "other.js": "x"}}))
        assert ICP.Checkpoints(root, [STAGE]).code_hash(STAGE) != ha
        # a missing / unreadable declaration declares nothing
        write(os.path.join(root, ICP.DECLARED_READS), "{not json")
        assert ICP.Checkpoints(root, [STAGE]).declared_referrers() == {}
        # (f) the needs audit still catches an UNDECLARED read of a later stage's output (R9 does not touch python string constants)
        r2 = os.path.join(tmp, "r2")
        write(os.path.join(r2, "tools", "early.py"), "OUT = 'data/late.txt'\n")
        write(os.path.join(r2, "tools", "late.py"), "pass\n")
        stages = [{"id": "early", "title": "e", "cmd": ["python3", "tools/early.py"], "outputs": ["data/early.txt"]},
                  {"id": "late", "title": "l", "cmd": ["python3", "tools/late.py"], "outputs": ["data/late.txt"]}]
        res = SO.lint(stages, r2, baseline=set())
        assert not res["ok"] and res["violations"][0]["kind"] == "reads_before_writer" and res["violations"][0]["file"] == "data/late.txt", res
        stages[0]["reads_prior_state"] = ["data/late.txt"]
        assert SO.lint(stages, r2, baseline=set())["ok"]
        # (g) real repo: the declared referrers exist, the declaration parses and only lists existing files
        with open(os.path.join(REPO, ICP.DECLARED_READS), encoding="utf-8") as f:
            decl = json.load(f)["commentOnlyReferrers"]
        for k, v in decl.items():
            assert os.path.isfile(os.path.join(REPO, k)) and v and k.endswith((".js", ".jsx", ".sh")), k
        print("test_declared_reads OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
