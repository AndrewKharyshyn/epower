"""M994: the corpus pins of the cloud-derived results. analyses/cloud_registered.json is written by tools/cloud_refresh.py at an ingestion; where it is absent or lacks a name, the
registered constant of the calling module stands (the last hand registration, M985)."""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REL = "analyses/cloud_registered.json"


def load(root=ROOT):
    p = os.path.join(root, REL)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def get(name, default, root=ROOT):
    return load(root).get(name, default)
