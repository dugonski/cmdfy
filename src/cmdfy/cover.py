"""Capa do álbum em pixel art e paleta de cores tirada dela."""

from __future__ import annotations

import colorsys
import io
import math
from functools import lru_cache

from PIL import Image, ImageDraw
from rich.style import Style
from rich.text import Text

ART_SIZE = 16  # pixels; no terminal vira 16 colunas x 8 linhas (dois pixels por caractere)
ART_COLORS = 12  # poucas cores deixam o visual de pixel art
PALETTE_STEPS = 8

RGB = tuple[int, int, int]


def pixelate(img: Image.Image, size: int = ART_SIZE, colors: int = ART_COLORS) -> Image.Image:
    """Reduz a capa para size x size com poucas cores."""
    small = img.convert("RGB").resize((size, size), Image.Resampling.BOX)
    return small.quantize(colors=colors, method=Image.Quantize.MEDIANCUT).convert("RGB")


def shrink(img: Image.Image, size: int) -> Image.Image:
    """Versão menor da pixel art, para janelas estreitas."""
    return img.resize((size, size), Image.Resampling.BOX)


def to_text(img: Image.Image) -> Text:
    """Desenha a imagem com meio-blocos: cada caractere mostra dois pixels, um em cima do outro."""
    w, h = img.size
    px = img.load()
    text = Text()
    for y in range(0, h, 2):
        if y:
            text.append("\n")
        for x in range(w):
            top = px[x, y]
            bottom = px[x, y + 1] if y + 1 < h else top
            text.append("▀", style=Style(color=_hex(top), bgcolor=_hex(bottom)))
    return text


def palette(img: Image.Image, steps: int = PALETTE_STEPS) -> list[str]:
    """Escolhe as cores marcantes da capa e monta um degradê do escuro para o claro.

    As cores são clareadas o bastante para aparecer sobre o fundo escuro do terminal.
    """
    q = img.convert("RGB").resize((32, 32)).quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    raw = q.getpalette() or []
    counted = sorted(q.getcolors() or [], reverse=True)

    candidates: list[tuple[float, RGB]] = []
    for count, idx in counted:
        rgb = tuple(raw[idx * 3 : idx * 3 + 3])
        _h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
        vivid = s * (1 - abs(l - 0.5) * 1.2)  # cores muito escuras ou muito claras pesam menos
        candidates.append((count * (0.15 + vivid), rgb))
    candidates.sort(reverse=True)

    stops: list[RGB] = []
    for _score, rgb in candidates:
        if all(_distance(rgb, other) > 60 for other in stops):
            stops.append(rgb)
        if len(stops) == 3:
            break
    if not stops:
        stops = [(29, 185, 84)]

    # ordena pela luminosidade e fixa cada parada numa faixa visível no fundo escuro
    stops.sort(key=lambda c: colorsys.rgb_to_hls(*(v / 255 for v in c))[1])
    targets = [0.42, 0.58, 0.76] if len(stops) == 3 else [0.45, 0.72] if len(stops) == 2 else [0.6]
    adjusted = [_with_lightness(c, l) for c, l in zip(stops, targets)]
    if len(adjusted) == 1:
        adjusted = [_with_lightness(adjusted[0], 0.42), _with_lightness(adjusted[0], 0.78)]

    return [_hex(_sample(adjusted, i / (steps - 1))) for i in range(steps)]


def fetch(url: str) -> Image.Image:
    return Image.open(io.BytesIO(_download(url))).convert("RGB")


@lru_cache(maxsize=64)
def _download(url: str) -> bytes:
    import requests

    resp = requests.get(url, timeout=5)
    resp.raise_for_status()
    return resp.content


def demo_cover(index: int) -> Image.Image:
    """Capas desenhadas para o modo de demonstração."""
    themes = [
        ((40, 10, 70), (255, 70, 150), (255, 190, 60)),  # pôr do sol neon
        ((60, 35, 20), (190, 120, 70), (245, 225, 190)),  # café
        ((5, 30, 60), (20, 150, 200), (150, 240, 230)),  # mar sintético
        ((5, 15, 10), (30, 160, 80), (170, 255, 120)),  # terminal na chuva
    ]
    dark, mid, light = themes[index % len(themes)]
    size = 64
    img = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(img)
    for y in range(size):  # céu em degradê
        draw.line([(0, y), (size, y)], fill=_lerp(dark, mid, y / size))
    draw.ellipse([18, 10, 46, 38], fill=light)  # sol ou lua
    for i in range(0, size, 8):  # faixas no chão
        y = 40 + i // 3
        draw.rectangle([0, y, size, y + 1], fill=_lerp(mid, dark, i / size))
    draw.rectangle([0, 52, size, size], fill=dark)
    return img


def _sample(stops: list[RGB], t: float) -> RGB:
    pos = t * (len(stops) - 1)
    i = min(int(math.floor(pos)), len(stops) - 2)
    return _lerp(stops[i], stops[i + 1], pos - i)


def _lerp(a: RGB, b: RGB, t: float) -> RGB:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))  # type: ignore[return-value]


def _with_lightness(rgb: RGB, lightness: float) -> RGB:
    h, _l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if s > 0.08:
        s = max(s, 0.45)  # cores apagadas ficam sem graça nas barras
    r, g, b = colorsys.hls_to_rgb(h, lightness, s)
    return round(r * 255), round(g * 255), round(b * 255)


def _distance(a: RGB, b: RGB) -> float:
    return math.dist(a, b)


def _hex(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb[:3])
