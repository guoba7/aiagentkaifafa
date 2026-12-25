"""策略版本管理：读取/切换当前版本，加载策略文件。"""
import os

import yaml

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSIONS_DIR = os.path.join(SKILL_ROOT, "versions")
CURRENT_FILE = os.path.join(VERSIONS_DIR, "current")
STABLE_FILE = os.path.join(VERSIONS_DIR, "stable")


def read_current_version():
    with open(CURRENT_FILE, encoding="utf-8") as f:
        return f.read().strip()


def write_current_version(version):
    with open(CURRENT_FILE, "w", encoding="utf-8") as f:
        f.write(version + "\n")


def read_stable_version():
    if not os.path.exists(STABLE_FILE):
        versions = list_versions()
        return versions[0] if versions else None
    with open(STABLE_FILE, encoding="utf-8") as f:
        return f.read().strip()


def write_stable_version(version):
    with open(STABLE_FILE, "w", encoding="utf-8") as f:
        f.write(version + "\n")


def _version_key(v):
    try:
        return int(v.lstrip("v"))
    except ValueError:
        return v


def list_versions():
    entries = [
        d for d in os.listdir(VERSIONS_DIR)
        if os.path.isdir(os.path.join(VERSIONS_DIR, d)) and d.startswith("v")
    ]
    return sorted(entries, key=_version_key)


def policy_path(version):
    return os.path.join(VERSIONS_DIR, version, "policy.yaml")


def load_policy_doc(version=None):
    v = version or read_current_version()
    with open(policy_path(v), encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_policy(version=None):
    return load_policy_doc(version)["policy"]
