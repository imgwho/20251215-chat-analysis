from pathlib import Path
from typing import Any, Dict

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_project_config() -> Dict[str, Any]:
    """读取可提交配置，并用被 Git 忽略的本地配置覆盖。"""
    with (PROJECT_ROOT / "config.yaml").open(encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    local_path = PROJECT_ROOT / "config.local.yaml"
    if local_path.exists():
        with local_path.open(encoding="utf-8") as handle:
            local = yaml.safe_load(handle) or {}
        config.setdefault("api", {}).update(local.get("api", {}))
    return config
