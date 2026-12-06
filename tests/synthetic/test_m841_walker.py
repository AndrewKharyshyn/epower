"""M841 (spec analyses/M841_spec.md section 1): the closure walker of tools/ingest_checkpoint.py follows filename tokens only at code positions.
Negative: a name in a //, /* */, JSX {/* */} comment, JSX text, a prose string literal, a regex literal or a shell comment creates no edge. Positive: require / fs.readFileSync / spawn argv / command strings / shell
command lines / python imports and open() still do. Then the three M836 waivers are gone and the real-repo lint is clean."""
import os, shutil, sys, tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import ingest_checkpoint as ICP
import stage_order as SO


def refs(files, target):
    tmp = tempfile.mkdtemp()
    try:
        for k, v in files.items():
            os.makedirs(os.path.dirname(os.path.join(tmp, k)) or tmp, exist_ok=True)
            with open(os.path.join(tmp, k), "w", encoding="utf-8", newline="") as f:
                f.write(v)
        return ICP.Checkpoints(tmp, [])._refs_uncached(target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    other = {"a.py": "x=1\n", "b.js": "1\n", "c.sh": "echo\n", "d.py": "y=2\n"}
    def js(src):
        return refs(dict(other, **{"m.js": src}), "m.js")
    # negatives
    assert js("// see a.py for details\nconst x = 1;\n") == set()
    assert js("/* a.py and\n b.js */ const x = 1;\n") == set()
    assert js("const y = 2; // c.sh\n") == set()
    assert js("const t = 'a.py is mentioned in this sentence';\n") == set()
    assert js("const t = `see a.py ${1}`.length > 0 ? 1 : 2; // x\n") == {"a.py"}          # fail closed: a template with ${} is kept
    assert js("const r = /a\\.py|b.js/; const q = 1;\n") == set()
    assert refs(dict(other, **{"m.jsx": "const A = () => (<p>{/* a.py */} see b.js and don't use d.py</p>);\n"}), "m.jsx") == set()
    assert refs(dict(other, **{"m.sh": "# a.py\necho x # b.js\n"}), "m.sh") == set()
    assert js("const s = 1; const u = 'it''s'; // a.py\n") == set()
    # positives
    assert js("const a = require('./a.py');\n") == {"a.py"}
    assert js("const f = fs.readFileSync(\"b.js\", 'utf8');\n") == {"b.js"}
    assert js("spawnSync('python3', ['a.py', '--x']);\n") == {"a.py"}
    assert js("execSync('python d.py --flag');\n") == {"d.py"}
    assert js("const p = path.join(__dirname, 'a.py'); // d.py\n") == {"a.py"}
    assert refs(dict(other, **{"m.sh": "python3 \"$(S a.py)\"   # d.py\nnode b.js\n"}), "m.sh") == {"a.py", "b.js"}
    assert refs(dict(other, **{"m.py": "import a\nopen('d.py')\n"}), "m.py") == {"a.py", "d.py"}
    assert js("execSync('PYTHONUTF8=1 XT=2 python d.py');\n") == {"d.py"}                      # env-prefixed command line
    assert js("execSync('py d.py');\n") == {"d.py"}
    assert refs(dict(other, **{"m.py": '"""a.py"""\ndef f():\n    "d.py"\n    return 1\nx = "a.py"\n'}), "m.py") == {"a.py"}   # docstrings are prose; a real constant stays
    assert refs(dict(other, **{"m.jsx": "const A = () => <p>x</p> + load('b.js');\n"}), "m.jsx") == {"b.js"}        # audit: `/` after a closing tag is not a regex
    assert refs(dict(other, **{"m.jsx": "const A = () => <B x={{a: 1}} /> + load('b.js');\n"}), "m.jsx") == {"b.js"}
    # code_positions is length-preserving
    src = "const a = 1; // z.py\nconst b = 'a.py';\n"
    assert len(ICP._code_positions(src, "m.js")) == len(src)
    # real repo: the three M836 waivers are gone and the lint is clean without them
    st = SO.load_stages(os.path.join(REPO, "tools", "ingest_stages.json"))
    by = {s["id"]: s for s in st}
    assert not by["build_html"].get("reads_prior_state") and not by["jsdom"].get("reads_prior_state")
    assert SO.lint(st, REPO)["ok"]
    for f, names in (("build_html.js", ("tabtext/_precision_leaves.json", "release_identity.json")), ("validate_jsdom.js", ("release_identity.json",))):
        got = ICP.Checkpoints(REPO, [])._refs_uncached(f)
        assert not (got & {"release_identity.py", "semantic_gate.py", "language_gate.py"}), (f, got)
    print("test_m841_walker OK")


if __name__ == "__main__":
    main()
