"""Configuração do cmdfy: client id do Spotify, redirect e dispositivo de áudio."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REDIRECT = "http://127.0.0.1:8888/callback"


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "cmdfy"


@dataclass
class Config:
    client_id: str | None
    redirect_uri: str
    audio_device: str | None

    @property
    def token_path(self) -> Path:
        return config_dir() / "token.json"


def load() -> Config:
    """Lê ~/.config/cmdfy/config.toml. Variáveis de ambiente têm prioridade."""
    data: dict = {}
    path = config_dir() / "config.toml"
    if path.exists():
        data = tomllib.loads(path.read_text(encoding="utf-8"))

    return Config(
        client_id=os.environ.get("CMDFY_CLIENT_ID") or data.get("client_id"),
        redirect_uri=os.environ.get("CMDFY_REDIRECT_URI") or data.get("redirect_uri", DEFAULT_REDIRECT),
        audio_device=os.environ.get("CMDFY_AUDIO_DEVICE") or data.get("audio_device"),
    )
