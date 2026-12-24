"""M955 (analyses/M955_spec.md): recurrence gates for the High-severity wording classes of the 2026-12-22 self-audit. Pure functions; semantic_gate.py calls them."""
import collections
import re

_NUM = r"[+\-−]?\d+(?:\.\d+)?"
_INTERVAL = re.compile(r"(?:\[\s*(%s)\s*,\s*(%s)\s*\]|CI\s*:?\s*(%s)\s*(?:–|to)\s*(%s))" % (_NUM, _NUM, _NUM, _NUM))
# words that follow their interval within one clause: no other number, bracket, semicolon or new sentence in between
_AFTER = re.compile(r"((?:(?![0-9;\[\]]|\.\s+[A-Z]).){0,60}?)\b(spans?|includes?|excludes?|contains?) zero\b", re.I | re.S)


def _f(x):
    return float(x.replace("−", "-"))


def interval_wording(texts):
    """R1. texts {name: text}. Returns (pairs checked, [(name, snippet)] where 'spans / includes / excludes zero' contradicts the printed bounds)."""
    n, bad = 0, []
    for name, t in texts.items():
        for m in _INTERVAL.finditer(t):
            a = _AFTER.match(t, m.end())
            if not a:
                continue
            lo, hi = sorted(_f(x) for x in m.groups() if x is not None)
            word = a.group(2).lower()
            says_in = not word.startswith("exclude")
            if re.search(r"\b(?:not|never)\s*$", a.group(1)):
                says_in = not says_in
            n += 1
            if says_in != (lo <= 0 <= hi):
                bad.append((name, t[max(0, m.start() - 60):a.end()]))
    return n, bad


_WINTER = re.compile(
    r"\b(?:no|without any)\s+(?:winter|cold|sub-zero)[\w\- ]{0,25}?(?:data|drives?|months?|days?|logs?|exposure|observations?)\b"
    r"|\b(?:winter|cold|sub-zero)[\w\- ]{0,40}?(?:not yet|never)\s+(?:been\s+)?(?:logged|observed|seen|captured|recorded)\b"
    r"|\bnot yet (?:logged|observed|captured)[\w\- ,]{0,30}?(?:winter|cold)\b", re.I)


def winter_phrases(texts, n_cold_drives):
    """R2. While Cold drives exist, no text may say cold or winter data are absent. Returns [(name, phrase)]."""
    if not n_cold_drives:
        return []
    return [(name, m.group(0)) for name, t in texts.items() for m in _WINTER.finditer(t)]


_LITERAL = re.compile(r"\b\d{2,5}\s*drives?\b")


def literal_drive_counts(jsx_code):
    """R3. Typed 'N drives' literals in the dashboard code (comments already removed). Returns {literal: count}."""
    return dict(collections.Counter(re.sub(r"\s+", " ", m) for m in _LITERAL.findall(jsx_code)))


def new_literals(now, baseline):
    return sorted(k for k, v in now.items() if v > baseline.get(k, 0))


_HOLE = re.compile(r"between\s*and\b|\[\s*,|,\s*\]|\bfrom\s+to\b|\b(?:and|to|of)\s*°C|\(\s*,|\(\s*;|CI\s*\[\s*\]|CI\s+(?:–|to)\s*[\).,;]|±\s*[%\)]")
# a filter control whose two number inputs carry no text content
_HOLE_ALLOWED = ("Any reading betweenand°C",)


def empty_values(texts):
    """R4. A sentence with a hole where a value belongs. Returns [(name, snippet)]."""
    out = []
    for name, t in texts.items():
        for a in _HOLE_ALLOWED:
            t = t.replace(a, "")
        out += [(name, t[max(0, m.start() - 60):m.end() + 40]) for m in _HOLE.finditer(t)]
    return out


_POINT_KEYS = ("estimate", "value", "slope", "point", "median", "mean", "ratio", "diff", "difference")
_CI_KEYS = {"ci95": None, "CI95": None, "matched2040Ci95": "matched2040Ratio", "ci95MohmPerMo": "slopeMohmPerMoTctrl"}
# path -> reason the point may lie outside its interval
POINT_ALLOWED = {
    "/spreadFitProvenance/latest/slopeI": "OLS slope of the Huber-adjusted series beside a day-bootstrap interval with an OLS first stage (different estimator, labelled so in the payload); not displayed",
}


def point_in_interval(payload, rel_tol=0.005):
    """R5. Payload dicts with one point key and a 95 % interval. Returns (number checked, [(path, point, interval)])."""
    n, bad = 0, []

    def num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool)

    def walk(o, path):
        nonlocal n
        if isinstance(o, dict):
            for ci_key, point_key in _CI_KEYS.items():
                ci = o.get(ci_key)
                if not (isinstance(ci, list) and len(ci) == 2 and all(num(x) for x in ci)):
                    continue
                keys = [point_key] if point_key else [k for k in _POINT_KEYS if num(o.get(k))]
                if len(keys) != 1 or not num(o.get(keys[0])):
                    continue
                n += 1
                x, tol = o[keys[0]], rel_tol * max(abs(ci[0]), abs(ci[1])) + 1e-9
                if (ci[0] > ci[1] or not ci[0] - tol <= x <= ci[1] + tol) and path not in POINT_ALLOWED:
                    bad.append((path, x, ci))
            for k, v in o.items():
                walk(v, "%s/%s" % (path, k))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, "%s/%d" % (path, i))

    walk(payload, "")
    return n, bad
