import asyncio

import numpy as np
import pytest

from dev_spotify.app import DevSpotifyApp
from dev_spotify.audio import RATE, WINDOW, SimulatedSource, spectrum_bands
from dev_spotify.commands import matching, parse_time
from dev_spotify.player import DemoPlayer
from dev_spotify.widgets import Visualizer, fmt_ms


def test_seno_de_1khz_cai_na_banda_certa():
    t = np.arange(WINDOW) / RATE
    levels = spectrum_bands(0.5 * np.sin(2 * np.pi * 1000 * t), 32)
    edges = np.geomspace(40, 16_000, 33)
    expected = int(np.searchsorted(edges, 1000)) - 1
    assert abs(int(levels.argmax()) - expected) <= 1
    assert levels.min() >= 0 and levels.max() <= 1


def test_silencio_fica_zerado():
    assert spectrum_bands(np.zeros(WINDOW), 16).max() == 0


def test_formatos():
    assert fmt_ms(0) == "0:00"
    assert fmt_ms(214_000) == "3:34"
    assert parse_time("1:30") == 90_000
    assert parse_time("45") == 45_000
    with pytest.raises(ValueError):
        parse_time("abc")


def test_autocomplete():
    assert [c.name for c in matching("/p")] == ["/prev", "/play", "/pause"]
    assert [c.name for c in matching("/vol 50")] == ["/vol"]


def test_app_demo_responde_aos_atalhos():
    async def run():
        player = DemoPlayer()
        app = DevSpotifyApp(player, SimulatedSource())
        async with app.run_test(size=(90, 30)) as pilot:
            await pilot.pause(0.3)
            assert app.state.title == "Neon Sobre o Asfalto"
            await pilot.press("n")
            await pilot.pause(0.3)
            assert app.state.title == "Café às Três"
            await pilot.press("space")
            await pilot.pause(0.3)
            assert app.state.is_playing is False
            await pilot.press("v")
            assert app.query_one(Visualizer).mode == "onda"
            await pilot.press("slash", *"search", "space", *"chuva", "enter")
            await pilot.pause(0.3)
            assert app.state.title == "Chuva no Terminal"
            assert app.focused is None

    asyncio.run(run())


class FakeLoopback:
    error = None

    def __init__(self):
        self.level = 0.0

    def rms(self):
        return self.level

    def spectrum(self, n):
        return np.full(n, 0.5)

    def waveform(self, n):
        return np.zeros(n)

    def stop(self):
        pass


def test_som_em_outro_aparelho_usa_simulacao():
    from dev_spotify.audio import AutoSource

    lb = FakeLoopback()
    src = AutoSource(lb, SimulatedSource())
    assert src.name == "simulado"  # computador em silêncio: música está no celular
    lb.level = 0.2
    assert src.name == "áudio do sistema"
    assert np.allclose(src.spectrum(8), 0.5)


def test_simulacao_muda_por_faixa():
    a, b = SimulatedSource(), SimulatedSource()
    a.set_track("faixa-1")
    b.set_track("faixa-2")
    assert a._bpm != b._bpm or a._seed != b._seed
    c = SimulatedSource()
    c.set_track("faixa-1")
    assert (c._bpm, c._seed) == (a._bpm, a._seed)


def test_capa_vira_pixel_art_e_paleta():
    from dev_spotify.cover import demo_cover, palette, pixelate, to_text

    img = demo_cover(0)
    art = pixelate(img)
    assert art.size == (16, 16)
    assert len(art.getcolors()) <= 12
    assert len(to_text(art).plain.splitlines()) == 8

    cores = palette(img)
    assert len(cores) == 8 and all(c.startswith("#") and len(c) == 7 for c in cores)
    assert palette(demo_cover(0)) != palette(demo_cover(2))  # cada capa, uma paleta


def test_layout_se_adapta_ao_tamanho_da_janela():
    from dev_spotify.widgets import Cover

    async def run():
        app = DevSpotifyApp(DemoPlayer(), SimulatedSource())
        async with app.run_test(size=(100, 32)) as pilot:
            await pilot.pause(0.2)
            cover = app.query_one(Cover)
            assert cover.display and cover.size.width == 16
            await pilot.resize_terminal(70, 26)
            await pilot.pause(0.2)
            assert cover.size.width == 8  # janela média: capa pela metade
            await pilot.resize_terminal(48, 22)
            await pilot.pause(0.2)
            assert app.screen.has_class("-narrow") and cover.size.width == 0  # estreita: sem capa
            await pilot.resize_terminal(90, 15)
            await pilot.pause(0.2)
            assert app.query_one(Visualizer).size.height == 0  # muito baixa: sem ondas

    asyncio.run(run())


def test_historico_navega_e_salva(tmp_path):
    from dev_spotify.history import History

    arquivo = tmp_path / "historico"
    h = History(arquivo)
    for cmd in ["/vol 40", "/next", "/next", "/search chuva"]:
        h.add(cmd)
    assert h.items == ["/vol 40", "/next", "/search chuva"]  # sem repetição seguida

    assert h.previous("/se") == "/search chuva"
    assert h.previous("") == "/next"
    assert h.previous("") == "/vol 40"
    assert h.previous("") is None  # já está no mais antigo
    assert h.next() == "/next"
    assert h.next() == "/search chuva"
    assert h.next() == "/se"  # volta ao que estava sendo digitado

    assert History(arquivo).items == h.items  # sobrevive entre sessões


def test_seta_para_cima_recupera_comando():
    from dev_spotify.history import History

    async def run():
        app = DevSpotifyApp(DemoPlayer(), SimulatedSource(), history=History())
        async with app.run_test(size=(90, 30)) as pilot:
            await pilot.press("slash", *"vol", "space", "5", "0", "enter")
            await pilot.press("slash", "n", "e", "x", "t", "enter")
            await pilot.pause(0.2)
            await pilot.press("up")  # fora da caixa: abre já com o último
            cmd = app.query_one("#cmd")
            assert cmd.value == "/next" and app.focused is cmd
            await pilot.press("up")
            assert cmd.value == "/vol 50"
            await pilot.press("down", "down")
            assert cmd.value == ""

    asyncio.run(run())


def test_tab_completa_com_o_primeiro_da_lista():
    async def run():
        app = DevSpotifyApp(DemoPlayer(), SimulatedSource())
        async with app.run_test(size=(90, 30)) as pilot:
            cmd = app.query_one("#cmd")
            await pilot.press("slash", "p", "tab")
            assert cmd.value == "/prev"  # primeiro de /prev, /play, /pause
            assert app.focused is cmd  # o tab não pula para outro lugar
            cmd.value = "/se"
            await pilot.press("tab")
            assert cmd.value == "/search "  # tem argumento: já vem com espaço
            await pilot.press(*"chuva", "tab")
            assert cmd.value == "/search chuva"  # nos argumentos o tab não mexe
            cmd.value = "/xyz"
            await pilot.press("tab")
            assert cmd.value == "/xyz"

    asyncio.run(run())


def test_migra_configuracao_do_nome_antigo(tmp_path, monkeypatch):
    from dev_spotify import config

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    antiga = tmp_path / "cmdfy"
    antiga.mkdir()
    (antiga / "config.toml").write_text('client_id = "abc"\n')

    assert config.migrate_old_config() is True
    assert not antiga.exists()
    assert config.load().client_id == "abc"
    assert config.migrate_old_config() is False  # só migra uma vez
