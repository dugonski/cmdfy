"""Histórico dos comandos digitados, navegável com ↑ e ↓ e salvo entre sessões."""

from __future__ import annotations

from pathlib import Path

LIMIT = 200


class History:
    def __init__(self, path: Path | None = None, limit: int = LIMIT) -> None:
        self.path = path
        self.limit = limit
        self.items: list[str] = []
        self._pos: int | None = None  # None: fora da navegação
        self._draft = ""  # o que estava sendo digitado antes de apertar ↑
        if path and path.exists():
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except OSError:
                lines = []
            self.items = [line for line in lines if line.strip()][-limit:]

    def add(self, command: str) -> None:
        command = command.strip()
        self.reset()
        if not command:
            return
        if self.items and self.items[-1] == command:
            return  # não repete o mesmo comando seguido
        self.items.append(command)
        self.items = self.items[-self.limit :]
        self._save()

    def previous(self, current: str) -> str | None:
        """Comando anterior ao que está na tela, ou None se já está no mais antigo."""
        if not self.items:
            return None
        if self._pos is None:
            self._draft = current
            self._pos = len(self.items)
        if self._pos == 0:
            return None
        self._pos -= 1
        return self.items[self._pos]

    def next(self) -> str | None:
        """Comando seguinte. Depois do mais recente, volta ao que estava sendo digitado."""
        if self._pos is None:
            return None
        self._pos += 1
        if self._pos >= len(self.items):
            self._pos = None
            return self._draft
        return self.items[self._pos]

    def reset(self) -> None:
        self._pos = None
        self._draft = ""

    def _save(self) -> None:
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text("\n".join(self.items) + "\n", encoding="utf-8")
        except OSError:
            pass  # sem permissão para gravar: o histórico vale só nesta sessão
