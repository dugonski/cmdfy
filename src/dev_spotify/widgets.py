"""Widgets da interface: faixa atual, visualizador, barra de progresso e dicas."""

from __future__ import annotations

import numpy as np
from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget
from textual.binding import Binding
from textual.widgets import Input, Static

from dev_spotify.audio import AudioSource
from dev_spotify.cover import shrink, to_text
from dev_spotify.commands import matching
from dev_spotify.history import History
from dev_spotify.player import PlaybackState

GREEN = "#1db954"
EIGHTHS = " ▁▂▃▄▅▆▇█"
GRADIENT = ["#1db954", "#1ed760", "#3ee08f", "#5fe6b3", "#7fe9d0", "#9be7ff", "#b9dcff", "#d6ccff"]
BRAILLE_BITS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))


def fmt_ms(ms: int) -> str:
    s = max(0, ms) // 1000
    return f"{s // 60}:{s % 60:02d}"


class NowPlaying(Static):
    def show(self, st: PlaybackState | None) -> None:
        text = Text()
        if st is None or not st.title:
            text.append("nada tocando\n", style="bold")
            text.append("abra o spotify em algum aparelho e dê play", style="dim")
        else:
            icon = "▶" if st.is_playing else "⏸"
            text.append(f"{icon} ", style=GREEN)
            text.append(st.title, style="bold")
            if st.shuffle:
                text.append("  ⇄", style=GREEN)
            text.append("\n  ")
            text.append(st.artist, style="")
            if st.album:
                text.append(f" · {st.album}", style="dim")
        text.no_wrap = True
        text.overflow = "ellipsis"  # nome longo vira "…" em vez de quebrar a linha
        self.update(text)


class Cover(Widget):
    """Capa do álbum em pixel art. Com a classe -compact, encolhe para a metade."""

    DEFAULT_CSS = """
    Cover { width: 16; height: 8; }
    Cover.-compact { width: 8; height: 4; }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.image = None  # PIL.Image 16x16 já em pixel art

    def set_image(self, image) -> None:
        self.image = image
        self.refresh()

    def render(self) -> Text:
        size = 8 if self.has_class("-compact") else 16
        if self.image is None:
            empty = Text()
            for row in range(size // 2):
                if row:
                    empty.append("\n")
                mark = "♪".center(size) if row == size // 4 - (1 if size == 16 else 0) else " " * size
                empty.append(mark, style="on #1a1a1a grey35")
            return empty
        img = self.image if size == 16 else shrink(self.image, size)
        return to_text(img)


class Progress(Widget):
    DEFAULT_CSS = "Progress { height: 1; }"

    state: reactive[PlaybackState | None] = reactive(None, always_update=True)

    def render(self) -> Text:
        st = self.state
        pos, total = (st.progress_now(), st.duration_ms) if st else (0, 0)
        left, right = fmt_ms(pos), fmt_ms(total)
        width = max(10, self.size.width - len(left) - len(right) - 2)
        ratio = pos / total if total else 0
        head = min(width - 1, int(ratio * width))
        text = Text(left + " ", style="dim")
        text.append("━" * head, style=GREEN)
        text.append("●", style="bold white" if st else "dim")
        text.append("─" * (width - head - 1), style="grey30")
        text.append(" " + right, style="dim")
        return text


class Visualizer(Widget):
    """Espectro em barras ou forma de onda em braille, redesenhado a 30 fps."""

    MODES = ("barras", "onda", "off")
    mode: reactive[str] = reactive("barras")

    def __init__(self, source: AudioSource, **kwargs) -> None:
        super().__init__(**kwargs)
        self.source = source
        self.palette: list[str] = list(GRADIENT)  # trocada pela paleta da capa
        self._levels = np.zeros(0)

    def on_mount(self) -> None:
        self.set_interval(1 / 30, self.refresh)

    def render(self) -> Text:
        w, h = self.size.width, self.size.height
        if w <= 0 or h <= 0 or self.mode == "off":
            return Text("")
        if self.mode == "onda":
            return self._render_wave(w, h)
        return self._render_bars(w, h)

    def _render_bars(self, w: int, h: int) -> Text:
        n = (w + 1) // 2  # uma barra a cada duas colunas
        new = self.source.spectrum(n)
        if len(self._levels) != n:
            self._levels = new
        else:  # sobe na hora, desce devagar
            self._levels = np.maximum(new, self._levels * 0.82)
        eighths = (self._levels * h * 8).astype(int)

        text = Text()
        for row in range(h):
            base = (h - 1 - row) * 8
            color = self._row_color(row, h)
            line = "".join(EIGHTHS[min(8, max(0, e - base))] + " " for e in eighths)[:w]
            text.append(line, style=color)
            if row < h - 1:
                text.append("\n")
        return text

    def _row_color(self, row: int, h: int) -> str:
        pal = self.palette
        return pal[min(len(pal) - 1, (h - 1 - row) * len(pal) // h)]

    def _render_wave(self, w: int, h: int) -> Text:
        xs, ys = w * 2, h * 4
        wave = self.source.waveform(xs)
        y = np.round((1 - (wave * 0.9 + 1) / 2) * (ys - 1)).astype(int)
        cells = np.zeros((h, w), dtype=np.int32)
        prev = y[0]
        for x in range(xs):
            lo, hi = sorted((prev, y[x]))
            for yy in range(lo, hi + 1):  # liga um ponto ao outro para a linha não falhar
                cells[yy // 4, x // 2] |= BRAILLE_BITS[yy % 4][x % 2]
            prev = y[x]
        text = Text()
        for row in range(h):
            # mais claro no centro (perto do zero da onda), mais escuro nas pontas
            dist = abs(row - (h - 1) / 2) / max(1, h / 2)
            color = self.palette[int((1 - dist) * (len(self.palette) - 1))]
            text.append("".join(chr(0x2800 + c) for c in cells[row]), style=color)
            if row < h - 1:
                text.append("\n")
        return text


class CommandInput(Input):
    """Caixa de comandos: ↑ e ↓ percorrem o histórico, Tab completa com o primeiro da lista."""

    BINDINGS = [
        Binding("up", "history_previous", show=False),
        Binding("down", "history_next", show=False),
        Binding("tab", "complete", show=False),
    ]

    def __init__(self, history: History, **kwargs) -> None:
        super().__init__(**kwargs)
        self.history = history

    def _show(self, value: str | None) -> None:
        if value is None:
            return
        self.value = value
        self.cursor_position = len(value)

    def action_history_previous(self) -> None:
        self._show(self.history.previous(self.value))

    def action_history_next(self) -> None:
        self._show(self.history.next())

    def action_complete(self) -> None:
        """Troca o que foi digitado pelo primeiro comando da lista de sugestões."""
        value = self.value
        if not value.startswith("/") or " " in value:
            return  # fora de um comando ou já digitando os argumentos
        found = matching(value)
        if not found:
            return
        first = found[0]
        # comando com argumento já ganha o espaço, para seguir digitando
        self._show(first.name + (" " if first.args else ""))
