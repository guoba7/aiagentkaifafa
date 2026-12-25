"""Isolated secret store, kept separate from ordinary application config.

Priority: process environment > config/.env.secrets file > default.
config/.env.secrets is gitignored and must never be committed.
"""

import os
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values

_SECRETS_FILE = Path(__file__).resolve().parent.parent.parent / "config" / ".env.secrets"


class SecretStore:
    def __init__(self, env: dict, file_values: dict) -> None:
        self._env = env
        self._file = file_values

    def get(self, name: str, default: Optional[str] = None) -> Optional[str]:
        return self._env.get(name) or self._file.get(name) or default


_file_values = dotenv_values(_SECRETS_FILE) if _SECRETS_FILE.exists() else {}
_secrets = SecretStore(os.environ, _file_values)


def get_secret(name: str, default: Optional[str] = None) -> Optional[str]:
    return _secrets.get(name, default)
