from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    data_connector: str = "sample"
    commercial_provider_name: str = ""
    commercial_provider_api_key: str = field(default="", repr=False)
    commercial_provider_base_url: str = ""
    market_data_cache_dir: str = "data/market_cache"
    sample_data_dir: str = "data/samples"
    custom_model_adapters: str = ""


def load_settings(settings_path: str | Path = "appsettings.json") -> AppSettings:
    values = {
        "data_connector": "sample",
        "commercial_provider_name": "",
        "commercial_provider_api_key": "",
        "commercial_provider_base_url": "",
        "market_data_cache_dir": "data/market_cache",
        "sample_data_dir": "data/samples",
        "custom_model_adapters": "",
    }
    path = Path(settings_path)
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                values.update({k: str(v) for k, v in loaded.items() if k in values})
        except Exception:
            pass
    file_environment: dict[str, str] = {}
    env_file = path.with_name(".env")
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, raw_value = stripped.split("=", 1)
            if key.strip():
                file_environment.setdefault(key.strip(), raw_value.strip().strip('"').strip("'"))
    env_map = {
        "DATA_CONNECTOR": "data_connector",
        "COMMERCIAL_PROVIDER_NAME": "commercial_provider_name",
        "COMMERCIAL_PROVIDER_API_KEY": "commercial_provider_api_key",
        "COMMERCIAL_PROVIDER_BASE_URL": "commercial_provider_base_url",
        "MARKET_DATA_CACHE_DIR": "market_data_cache_dir",
        "SAMPLE_DATA_DIR": "sample_data_dir",
        "CUSTOM_MODEL_ADAPTERS": "custom_model_adapters",
    }
    for env_key, field_name in env_map.items():
        env_value = os.environ.get(env_key, file_environment.get(env_key))
        if env_value is not None:
            values[field_name] = env_value
    return AppSettings(**values)
