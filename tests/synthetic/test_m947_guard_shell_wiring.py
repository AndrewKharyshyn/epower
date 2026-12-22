"""M947: tools/guard_paths.py is wired to the Bash and PowerShell tools in .claude/settings.json, blocks the obvious shell writes to the integrity-anchored files (Windows backslash paths and cmd.exe built-ins
included) and lets ordinary read-only and repository work through when no run is live. The guard is a tripwire on the command text, not a sandbox: a write done inside a script the command runs is not seen."""
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

# 1. the wiring
st = json.load(open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8"))
entries = st["hooks"]["PreToolUse"]
wired = {m: any("guard_paths.py" in h["command"] for h in e["hooks"]) for e in entries for m in e["matcher"].split("|")}
for tool in ("Edit", "Write", "MultiEdit", "Bash", "PowerShell"):
    assert wired.get(tool), "tool %s is not wired to tools/guard_paths.py in .claude/settings.json" % tool

# 2. end to end through the hook entry point (exit 2 = blocked)
BLOCK = [
    ("Bash", "echo x >> drive_master.csv"), ("Bash", "rm raw_manifest.json"), ("Bash", "sed -i 's/a/b/' drive_master.csv"), ("Bash", "cp x.csv drive_master.csv"),
    ("PowerShell", "Remove-Item drive_master.csv"), ("PowerShell", "Set-Content drive_master.csv 'x'"), ("PowerShell", "'x' | Out-File raw_manifest.json"),
    ("PowerShell", "Add-Content -Path drive_master.csv -Value x"), ("PowerShell", "Move-Item drive_master.csv x.csv"), ("PowerShell", "Copy-Item x.csv drive_master.csv"),
    ("PowerShell", "(Get-Content drive_master.csv) -replace 'a','b' | Set-Content drive_master.csv"),
    ("PowerShell", "Remove-Item raw\\2026-10-17_18-22-49.csv"), ("PowerShell", "Remove-Item C:\\data\\repo\\raw\\20261001_101010.csv"),
    ("PowerShell", "cmd /c del drive_master.csv"), ("PowerShell", "cmd.exe /c \"copy x.csv raw_manifest.json\""), ("Bash", "cmd /c del raw\\20261001_101010.csv"),
]
ALLOW = [
    ("Bash", "cat drive_master.csv | head -2"), ("Bash", "python tools/state.py"), ("Bash", "git status --short"), ("Bash", "grep -n foo xtrail_summary.jsx"),
    ("PowerShell", "Get-Content drive_master.csv -TotalCount 2"), ("PowerShell", "python tools\\state.py"), ("PowerShell", "git status --short"), ("PowerShell", "git log origin/main --oneline -2"),
    ("PowerShell", "Get-ChildItem raw | Select-Object -First 2"), ("PowerShell", "(Get-FileHash drive_master.csv -Algorithm MD5).Hash"), ("PowerShell", "Out-File -FilePath analyses\\x.json -InputObject 'a'"),
    ("PowerShell", "git add -u"), ("PowerShell", "git commit -F C:\\scratch\\msg.txt"), ("PowerShell", "python tests\\synthetic\\test_m635_docs.py"),
    ("PowerShell", "Copy-Item docs\\rules\\README.md C:\\scratch\\README.md"), ("PowerShell", "Remove-Item audit\\tmp\\x.py"),
]


def code(tool, cmd):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "guard_paths.py")], input=json.dumps({"tool_name": tool, "tool_input": {"command": cmd}}),
                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    return r.returncode


if os.path.exists(os.path.join(ROOT, "runs", ".release.lock")):
    print("test_m947_guard_shell_wiring: wiring checked; end-to-end part skipped (a release run is live)")
    sys.exit(0)
bad = [(t, c) for t, c in BLOCK if code(t, c) != 2] + [(t, c) for t, c in ALLOW if code(t, c) != 0]
assert not bad, "guard verdicts differ from the expectation: %r" % bad
print("test_m947_guard_shell_wiring: OK (%d blocked, %d allowed)" % (len(BLOCK), len(ALLOW)))
