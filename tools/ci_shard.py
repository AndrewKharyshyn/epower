#!/usr/bin/env python3
"""M1001: split a CI command list into shards of about equal duration.
Usage: python tools/ci_shard.py LIST SHARD N  -> prints the commands of shard SHARD (0..N-1), in list order.
Longest-first greedy over tools/ci_weights.json (seconds per command, measured); a command without a weight gets the median.
A new test needs no weight: add its line to the list. Refresh the weights only when the shards drift apart."""
import json, os, statistics, sys

WEIGHTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ci_weights.json")


def split(cmds, weights, n):
    """-> n lists covering every command exactly once; deterministic (ties by list position)."""
    default = statistics.median(weights.values()) if weights else 1.0
    load, part = [0.0] * n, [[] for _ in range(n)]
    for i in sorted(range(len(cmds)), key=lambda i: (-weights.get(cmds[i], default), i)):
        k = load.index(min(load))
        load[k] += weights.get(cmds[i], default)
        part[k].append(i)
    return [[cmds[i] for i in sorted(p)] for p in part]


def main(argv):
    path, shard, n = argv[0], int(argv[1]), int(argv[2])
    if not 0 <= shard < n:
        raise SystemExit("shard %d outside 0..%d" % (shard, n - 1))
    with open(path, encoding="utf-8") as f:
        cmds = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith("#")]
    with open(WEIGHTS, encoding="utf-8") as f:
        weights = json.load(f)
    for c in split(cmds, weights, n)[shard]:
        print(c)


if __name__ == "__main__":
    main(sys.argv[1:])
