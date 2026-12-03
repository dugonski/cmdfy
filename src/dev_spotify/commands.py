"""Lista dos /comandos, usada pelo autocomplete e pelo /ajuda."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    name: str
    args: str
    help: str


COMMANDS = [
    Command("/next", "", "próxima faixa"),
    Command("/prev", "", "faixa anterior"),
    Command("/play", "", "continua tocando"),
    Command("/pause", "", "pausa"),
    Command("/search", "<termo>", "busca e toca a primeira faixa"),
    Command("/vol", "<0-100>", "ajusta o volume"),
    Command("/seek", "<m:ss>", "pula para um ponto da faixa"),
    Command("/shuffle", "", "liga ou desliga o modo aleatório"),
    Command("/like", "", "curte ou descurte a faixa atual"),
    Command("/device", "[número]", "lista os aparelhos ou troca de aparelho"),
    Command("/vis", "barras|onda|off", "muda o visualizador"),
    Command("/help", "", "mostra os comandos e atalhos"),
    Command("/quit", "", "sai do dev-spotify"),
]


def matching(prefix: str) -> list[Command]:
    word = prefix.split(" ", 1)[0].lower()
    return [c for c in COMMANDS if c.name.startswith(word)]


def parse_time(value: str) -> int:
    """Converte "1:30" ou "90" em milissegundos."""
    parts = value.strip().split(":")
    if not all(p.isdigit() for p in parts) or len(parts) > 2:
        raise ValueError(value)
    seconds = int(parts[0]) * 60 + int(parts[1]) if len(parts) == 2 else int(parts[0])
    return seconds * 1000
