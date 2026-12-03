"""Configuração do dev-spotify: client id do Spotify, redirect e dispositivo de áudio."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REDIRECT = "http://127.0.0.1:8888/callback"


OLD_DIR_NAME = "cmdfy"  # nome antigo do projeto, só para migrar a configuração


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "dev-spotify"


def migrate_old_config() -> bool:
    """Move a pasta de configuração do nome antigo para o novo, uma vez só.

    Assim o client id, o login salvo e o histórico continuam funcionando depois da troca de nome.
    """
    new = config_dir()
    old = new.parent / OLD_DIR_NAME
    if new.exists() or not old.is_dir():
        return False
    try:
        old.rename(new)
    except OSError:
        return False
    return True


@dataclass
class Config:
    client_id: str | None
    redirect_uri: str
    audio_device: str | None

    @property
    def token_path(self) -> Path:
        return config_dir() / "token.json"


def load() -> Config:
    """Lê ~/.config/dev-spotify/config.toml. Variáveis de ambiente têm prioridade."""
    data: dict = {}
    path = config_dir() / "config.toml"
    if path.exists():
        data = tomllib.loads(path.read_text(encoding="utf-8"))

    return Config(
        client_id=os.environ.get("DEV_SPOTIFY_CLIENT_ID") or data.get("client_id"),
        redirect_uri=os.environ.get("DEV_SPOTIFY_REDIRECT_URI") or data.get("redirect_uri", DEFAULT_REDIRECT),
        audio_device=os.environ.get("DEV_SPOTIFY_AUDIO_DEVICE") or data.get("audio_device"),
    )
