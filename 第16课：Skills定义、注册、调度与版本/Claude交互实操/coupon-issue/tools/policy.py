"""策略版本管理：读取/切换当前版本，加载语义化版本策略文件与技能定义。"""
import json
import os
import re

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSIONS_DIR = os.path.join(SKILL_ROOT, "versions")
CURRENT_FILE = os.path.join(VERSIONS_DIR, "current")
STABLE_FILE = os.path.join(VERSIONS_DIR, "stable")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def read_current_version():
    with open(CURRENT_FILE, encoding="utf-8") as f:
        return f.read().strip()


def write_current_version(version):
    if not VERSION_RE.match(version):
        raise ValueError(f"非法策略版本号：{version}")
    if not os.path.isfile(policy_path(version)):
        raise ValueError(f"版本不存在: {version}")
    with open(CURRENT_FILE, "w", encoding="utf-8") as f:
        f.write(version + "\n")


def read_stable_version():
    if not os.path.exists(STABLE_FILE):
        versions = list_versions()
        return versions[0] if versions else None
    with open(STABLE_FILE, encoding="utf-8") as f:
        return f.read().strip()


def write_stable_version(version):
    if not VERSION_RE.match(version):
        raise ValueError(f"非法策略版本号：{version}")
    if not os.path.isfile(policy_path(version)):
        raise ValueError(f"版本不存在: {version}")
    with open(STABLE_FILE, "w", encoding="utf-8") as f:
        f.write(version + "\n")


def _version_key(v):
    if VERSION_RE.match(v):
        return tuple(int(x) for x in v.split("."))
    return (999,)


def list_versions():
    return sorted(
        (
            d for d in os.listdir(VERSIONS_DIR)
            if os.path.isfile(policy_path(d)) and VERSION_RE.match(d)
        ),
        key=_version_key,
    )


def next_version(base=None, level="patch"):
    """返回下一个语义化版本号（默认按当前最大版本递增补丁位）。"""
    if base is None:
        versions = list_versions()
        base = max(versions, key=_version_key) if versions else "1.0.0"
    if not VERSION_RE.match(base):
        raise ValueError(f"非法策略版本号：{base}")
    major, minor, patch = (int(x) for x in base.split("."))
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def policy_path(version):
    return os.path.join(VERSIONS_DIR, version, "policy.json")


def load_policy_doc(version=None):
    v = version or read_current_version()
    if not VERSION_RE.match(v):
        raise ValueError(f"非法策略版本号：{v}")
    path = policy_path(v)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"未找到策略版本 {v}：{path}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_policy(version=None):
    return load_policy_doc(version)["policy"]


def load_skill_spec():
    with open(os.path.join(SKILL_ROOT, "skill.json"), encoding="utf-8") as f:
        return json.load(f)
