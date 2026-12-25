"""领域配置加载：外壳可切换（咨询 ↔ 销售）的核心。

设计原理（第 8 课「引擎与领域解耦」的落地）：
同一个引擎（检索/编排/评测/权限）服务多个业务外壳，差异全部外置到 domains/*.yaml：
- system_prompt：该领域的系统提示词（语气、边界、知识引用方式）。
- seed_file：该领域的知识库数据文件（换文件即换知识）。
- tools：该领域可用的写工具（咨询只有 schedule/update，销售有 place_order 等）。
- ui：前端标题与引导语（换外壳连 UI 文案一起换）。

运行时（graph）只按 domain 名取配置，不含任何领域字段——换外壳 = 加一个 yaml 文件，
引擎零改动。这就是「配置化切换」，比硬编码 if domain==... 更可扩展。
"""
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_DOMAINS_DIR = Path(__file__).parent.parent / "domains"


def _load(name: str) -> dict[str, Any]:
    """读取并解析 domains/<name>.yaml，文件不存在则抛 FileNotFoundError（显式报错优于静默回退）。"""
    path = _DOMAINS_DIR / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"未知领域配置：{path}（请在 domains/ 下补充 {name}.yaml）")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def get_domain(name: str) -> dict[str, Any]:
    """返回指定领域的完整配置。name 来自请求参数，默认 consulting。"""
    return _load(name)


@lru_cache
def list_domains() -> list[dict[str, str]]:
    """列出所有可用领域（name + title），供前端渲染外壳切换下拉。lru_cache 避免反复扫目录。"""
    out: list[dict[str, str]] = []
    for p in sorted(_DOMAINS_DIR.glob("*.yaml")):
        cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
        out.append({"name": p.stem, "title": cfg.get("ui", {}).get("title", p.stem)})
    return out
