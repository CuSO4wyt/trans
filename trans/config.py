"""Configuration shared by file, recording and desktop modes."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

DEFAULT_ENV = Path(__file__).resolve().parents[1] / ".env"


@dataclass(frozen=True)
class Config:
    api_key: str = field(default="", repr=False)
    model: str = "gpt-4o-mini"
    whisper_model: str = "base"
    base_url: str | None = None

    @classmethod
    def load(cls, path: Path | None = None):
        if path is not None and not path.is_file():
            raise FileNotFoundError(f"找不到配置文件 {path}")
        values = {**dotenv_values(path or DEFAULT_ENV), **os.environ}
        return cls(
            api_key=values.get("OPENAI_API_KEY") or "",
            model=values.get("OPENAI_MODEL") or cls.model,
            whisper_model=values.get("WHISPER_MODEL") or cls.whisper_model,
            base_url=values.get("OPENAI_BASE_URL") or None,
        )

    def validate(self, local_only: bool):
        if not local_only and not self.api_key.strip():
            raise ValueError("请配置 OPENAI_API_KEY，或使用 --transcribe-only 仅转录英文。")
