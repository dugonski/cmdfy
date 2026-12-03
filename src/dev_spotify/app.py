"""Aplicativo principal do dev-spotify."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from rich.text import Text
from textual import events, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.suggester import SuggestFromList
from textual.widgets import Input, Static

from dev_spotify import __version__, config
from dev_spotify.audio import AudioSource, open_source
from dev_spotify.commands import COMMANDS, matching, parse_time
from dev_spotify.player import DemoPlayer, PlaybackState, SpotifyPlayer, explain
from dev_spotify.cover import palette, pixelate
from dev_spotify.history import History
from dev_spotify.widgets import GRADIENT, GREEN, CommandInput, Cover, NowPlaying, Progress, Visualizer

KEYS = "espaço pausa · n/p faixa · ←/→ 10s · +/- vol · v visual · / comandos · q sair"


class DevSpotifyApp(App):
    TITLE = "dev-spotify"
    AUTO_FOCUS = None
    ENABLE_COMMAND_PALETTE = False

    # breakpoints do layout responsivo
    MEDIUM_WIDTH = 80  # abaixo disso o cartão e a capa encolhem
    NARROW_WIDTH = 56  # abaixo disso a capa some
    SHORT_HEIGHT = 24  # abaixo disso as ondas encolhem
    TINY_HEIGHT = 17  # abaixo disso as ondas somem

    CSS = """
    Screen { background: #0f0f0f; padding: 1 3; }
    #header { height: 1; }
    #brand { width: 1fr; }
    #device { width: auto; color: #6a6a6a; }
    #info { height: 10; margin-top: 1; border: round #2a2a2a; padding: 0 2; }
    #side { padding-left: 3; }
    #now { height: 2; margin-top: 2; }
    #side Progress { margin-top: 2; }
    #vis { height: 1fr; max-height: 10; margin-top: 1; }
    #status { height: 1; margin-top: 1; }
    #cmd { height: 2; border: none; border-top: solid #262626; background: #0f0f0f; padding: 0; }
    #cmd:focus { border-top: solid #4a4a4a; background: #0f0f0f; background-tint: #000000 0%; }
    #hints { height: auto; margin: 0 1; }

    /* janela média ou baixa: cartão compacto, capa pela metade */
    Screen.-compact #info { height: 6; }
    Screen.-compact #side { padding-left: 2; }
    Screen.-compact #now { margin-top: 0; }
    Screen.-compact #side Progress { margin-top: 1; }

    /* janela estreita: sem capa, menos respiro */
    Screen.-narrow { padding: 0 1; }
    Screen.-narrow #cover { display: none; }
    Screen.-narrow #side { padding-left: 0; }
    Screen.-narrow #info { padding: 0 1; }
    Screen.-narrow #device { display: none; }

    /* janela baixa: ondas menores; muito baixa: sem ondas */
    Screen.-short { padding-top: 0; }
    Screen.-short #vis { max-height: 5; }
    Screen.-short #status { margin-top: 0; }
    Screen.-tiny #vis { display: none; }
    """

    BINDINGS = [
        Binding("space", "toggle", "play/pause", show=False),
        Binding("n", "next", show=False),
        Binding("p", "prev", show=False),
        Binding("left", "seek(-10)", show=False),
        Binding("right", "seek(10)", show=False),
        Binding("plus,equals_sign", "vol(5)", show=False),
        Binding("minus", "vol(-5)", show=False),
        Binding("v", "cycle_vis", show=False),
        Binding("slash", "command", show=False),
        Binding("question_mark", "show_keys", show=False),
        Binding("up", "recall", show=False),
        Binding("escape", "leave_input", show=False),
        Binding("q", "quit", show=False),
        Binding("ctrl+c", "quit", show=False, priority=True),
    ]

    def __init__(
        self, player, source: AudioSource, notice: str | None = None, history: History | None = None
    ) -> None:
        super().__init__()
        self.history = history or History()
        self.player = player
        self.source = source
        self.state: PlaybackState | None = None
        self._notice = notice
        self._devices: list[tuple[str, str, bool]] = []

    # ── layout ────────────────────────────────────────────────────────────
    def compose(self) -> ComposeResult:
        with Horizontal(id="header"):
            yield Static(id="brand")
            yield Static(id="device")
        with Horizontal(id="info"):
            yield Cover(id="cover")
            with Vertical(id="side"):
                yield NowPlaying(id="now")
                yield Progress(id="progress")
        yield Visualizer(self.source, id="vis")
        yield Static(id="status")
        yield CommandInput(
            self.history,
            placeholder="›  /comandos   ? atalhos   ↑ histórico",
            id="cmd",
            select_on_focus=False,
            suggester=SuggestFromList([c.name for c in COMMANDS], case_sensitive=False),
        )
        yield Static(id="hints")

    def on_mount(self) -> None:
        brand = Text("♪ ", style=GREEN)
        brand.append("dev-spotify", style="bold")
        brand.append(f" v{__version__}", style="dim")
        self.query_one("#brand", Static).update(brand)
        self._fit(self.size.width, self.size.height)
        self.set_interval(1.0, self.poll)
        self.set_interval(0.25, self._tick)
        self.poll()
        if self._notice:
            self.set_status(self._notice, error=True)

    def on_resize(self, event: events.Resize) -> None:
        self._fit(event.size.width, event.size.height)

    def _fit(self, width: int, height: int) -> None:
        """Liga as classes de tamanho que o CSS usa para adaptar o layout."""
        screen = self.screen
        compact = width < self.MEDIUM_WIDTH or height < self.SHORT_HEIGHT
        screen.set_class(compact, "-compact")
        screen.set_class(width < self.NARROW_WIDTH, "-narrow")
        screen.set_class(height < self.SHORT_HEIGHT, "-short")
        screen.set_class(height < self.TINY_HEIGHT, "-tiny")
        cover = self.query_one(Cover)
        if cover.has_class("-compact") != compact:
            cover.set_class(compact, "-compact")
            cover.refresh(layout=True)

    # ── estado do player ──────────────────────────────────────────────────
    @work(thread=True, exclusive=True, group="poll")
    def poll(self) -> None:
        try:
            st, err = self.player.state(), None
        except Exception as exc:
            st, err = None, explain(exc)
        self.call_from_thread(self._apply, st, err)

    def _apply(self, st: PlaybackState | None, err: str | None) -> None:
        if st and (self.state is None or st.track_id != self.state.track_id):
            set_track = getattr(self.source, "set_track", None)
            if set_track:
                set_track(st.track_id)
            self.load_cover(st)
        elif st is None and self.state is not None:
            self._apply_cover(None, None)
        self.state = st
        self.source.playing = bool(st and st.is_playing)
        self.query_one(NowPlaying).show(st)
        self.query_one(Progress).state = st

        device = Text()
        if st and st.device:
            device.append("● ", style=GREEN)
            device.append(st.device)
            if st.volume is not None:
                device.append(f" · {st.volume}%")
        device.append(f"  ♫ {self.source.name}", style="dim")
        if getattr(self.source, "error", None):
            device.append(" (captura falhou)", style="red")
        self.query_one("#device", Static).update(device)

        if err:
            self.set_status(err, error=True)

    @work(thread=True, exclusive=True, group="cover")
    def load_cover(self, st: PlaybackState) -> None:
        try:
            img = self.player.cover(st)
        except Exception:
            img = None  # sem capa (rede, faixa local): segue com a paleta padrão
        if img is None:
            self.call_from_thread(self._apply_cover, None, None)
            return
        self.call_from_thread(self._apply_cover, pixelate(img), palette(img))

    def _apply_cover(self, art, colors: list[str] | None) -> None:
        self.query_one(Cover).set_image(art)
        self.query_one(Visualizer).palette = colors or list(GRADIENT)

    def _tick(self) -> None:
        self.query_one(Progress).refresh()

    def set_status(self, message: str, error: bool = False) -> None:
        text = Text("✗ " if error else "⎿ ", style="red" if error else GREEN)
        text.append(message, style="red" if error else "")
        self.query_one("#status", Static).update(text)

    @work(thread=True, group="cmd")
    def run_player(self, fn: Callable, *args, done: str | Callable | None = None) -> None:
        try:
            result = fn(*args)
        except Exception as exc:
            self.call_from_thread(self.set_status, explain(exc), True)
            self.call_from_thread(self.poll)
            return
        if done is not None:
            message = done(result) if callable(done) else done
            self.call_from_thread(self.set_status, message)
        self.call_from_thread(self.poll)

    # ── ações dos atalhos ─────────────────────────────────────────────────
    def action_toggle(self) -> None:
        st = self.state
        if st and st.is_playing:
            st.progress_ms, st.is_playing = st.progress_now(), False  # resposta imediata na tela
            self.query_one(NowPlaying).show(st)
            self.run_player(self.player.pause, done="pausado")
        else:
            self.run_player(self.player.play, done="tocando")

    def action_next(self) -> None:
        self.run_player(self.player.next, done="próxima faixa")

    def action_prev(self) -> None:
        self.run_player(self.player.previous, done="faixa anterior")

    def action_seek(self, delta_s: int) -> None:
        if self.state:
            self.run_player(self.player.seek, self.state.progress_now() + delta_s * 1000)

    def action_vol(self, delta: int) -> None:
        if self.state and self.state.volume is not None:
            target = max(0, min(100, self.state.volume + delta))
            self.state.volume = target
            self.run_player(self.player.volume, target, done=f"volume {target}%")

    def action_show_keys(self) -> None:
        self.set_status(KEYS)

    def action_cycle_vis(self) -> None:
        vis = self.query_one(Visualizer)
        vis.mode = Visualizer.MODES[(Visualizer.MODES.index(vis.mode) + 1) % len(Visualizer.MODES)]
        self.set_status(f"visualizador: {vis.mode}")

    def action_command(self) -> None:
        cmd = self.query_one("#cmd", Input)
        cmd.focus()
        cmd.value = "/"
        cmd.cursor_position = 1

    def action_recall(self) -> None:
        """↑ fora da caixa de comandos: abre a caixa já com o último comando."""
        cmd = self.query_one("#cmd", CommandInput)
        cmd.focus()
        cmd.action_history_previous()

    def action_leave_input(self) -> None:
        cmd = self.query_one("#cmd", Input)
        cmd.value = ""
        self.history.reset()
        self.set_focus(None)

    # ── caixa de comandos ─────────────────────────────────────────────────
    def on_input_changed(self, event: Input.Changed) -> None:
        hints = self.query_one("#hints", Static)
        value = event.value
        if not value.startswith("/"):
            hints.update("")
            return
        found = matching(value)
        text = Text()
        shown = found[:1] if " " in value else found[:7]
        args_w = max((len(c.args) for c in shown), default=0) + 2
        for i, c in enumerate(shown):
            if i:
                text.append("\n")
            first = i == 0
            text.append(f"{c.name:<10}", style=f"bold {GREEN}" if first else "")
            text.append(f"{c.args:<{args_w}}", style="dim")
            text.append(c.help, style="" if first else "dim")
        hints.update(text)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        raw = event.value.strip()
        event.input.value = ""
        self.query_one("#hints", Static).update("")
        self.set_focus(None)
        if raw:
            self.history.add(raw)
            self.execute(raw)

    def execute(self, raw: str) -> None:
        name, _, arg = raw.partition(" ")
        name, arg = name.lower(), arg.strip()
        if not name.startswith("/"):
            name, arg = "/search", raw  # texto solto vira busca
        found = matching(name)
        if len(found) == 1 or any(c.name == name for c in found):
            name = name if any(c.name == name for c in found) else found[0].name

        p = self.player
        match name:
            case "/next":
                self.action_next()
            case "/prev":
                self.action_prev()
            case "/play":
                self.run_player(p.play, done="tocando")
            case "/pause":
                self.run_player(p.pause, done="pausado")
            case "/search" if arg:
                self.set_status(f"buscando “{arg}”…")
                self.run_player(p.search_play, arg, done=lambda r: f"tocando {r}")
            case "/vol" if arg.isdigit():
                self.run_player(p.volume, int(arg), done=f"volume {min(100, int(arg))}%")
            case "/seek":
                try:
                    ms = parse_time(arg)
                except ValueError:
                    self.set_status("use /seek m:ss, por exemplo /seek 1:30", error=True)
                    return
                self.run_player(p.seek, ms, done=f"pulando para {arg}")
            case "/shuffle":
                on = not (self.state and self.state.shuffle)
                self.run_player(p.shuffle, on, done=f"aleatório {'ligado' if on else 'desligado'}")
            case "/like":
                if not (self.state and self.state.track_id):
                    self.set_status("nada tocando para curtir", error=True)
                    return
                title = self.state.title
                self.run_player(
                    p.toggle_like, self.state.track_id,
                    done=lambda liked: f"♥ {title} curtida" if liked else f"{title} removida das curtidas",
                )
            case "/device":
                self._device(arg)
            case "/vis" if arg in Visualizer.MODES:
                self.query_one(Visualizer).mode = arg
                self.set_status(f"visualizador: {arg}")
            case "/help":
                self.set_status("comandos: " + " ".join(c.name for c in COMMANDS))
            case "/quit":
                self.exit()
            case _:
                cmd = next((c for c in COMMANDS if c.name == name), None)
                hint = f"use {cmd.name} {cmd.args}" if cmd else f"comando desconhecido: {name}"
                self.set_status(hint, error=True)

    @work(thread=True, group="cmd")
    def _device(self, arg: str) -> None:
        try:
            if not arg or not self._devices:
                self._devices = self.player.devices()
            if not arg:
                if not self._devices:
                    msg = "nenhum aparelho encontrado · abra o spotify em algum lugar"
                else:
                    msg = "  ".join(
                        f"{i}. {name}{' ●' if active else ''}"
                        for i, (_, name, active) in enumerate(self._devices, 1)
                    ) + "  · use /device <número>"
                self.call_from_thread(self.set_status, msg)
                return
            if not arg.isdigit() or not 1 <= int(arg) <= len(self._devices):
                self.call_from_thread(self.set_status, "número de aparelho inválido · rode /device", True)
                return
            device_id, name, _ = self._devices[int(arg) - 1]
            self.player.transfer(device_id)
            self.call_from_thread(self.set_status, f"tocando em {name}")
            self.call_from_thread(self.poll)
        except Exception as exc:
            self.call_from_thread(self.set_status, explain(exc), True)

    def on_unmount(self) -> None:
        self.source.stop()


SETUP_HELP = """\
dev-spotify precisa de um client id do spotify.

  1. crie um app em https://developer.spotify.com/dashboard
  2. em redirect uris, adicione: {redirect}
  3. marque a opção web api e salve
  4. copie o client id e coloque em {path}:

       client_id = "seu-client-id"

     ou exporte a variável DEV_SPOTIFY_CLIENT_ID.

para testar sem spotify: dev-spotify --demo
"""


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="dev-spotify", description="player do spotify no terminal")
    parser.add_argument("--demo", action="store_true", help="roda com um player falso, sem spotify")
    parser.add_argument("--sem-audio", action="store_true", help="não captura o áudio; usa a simulação")
    parser.add_argument("--logout", action="store_true", help="apaga o login salvo")
    parser.add_argument("--version", action="version", version=f"dev-spotify {__version__}")
    args = parser.parse_args(argv)

    if config.migrate_old_config():
        print(f"configuração movida para {config.config_dir()}")
    cfg = config.load()

    if args.logout:
        cfg.token_path.unlink(missing_ok=True)
        print("login apagado")
        return

    if args.demo:
        player = DemoPlayer()
    else:
        if not cfg.client_id:
            print(SETUP_HELP.format(redirect=cfg.redirect_uri, path=config.config_dir() / "config.toml"))
            sys.exit(1)
        player = SpotifyPlayer(cfg.client_id, cfg.redirect_uri, cfg.token_path)
        try:
            player.login()
        except Exception as exc:
            print(f"não foi possível entrar no spotify: {explain(exc)}")
            sys.exit(1)

    source, notice = open_source(cfg.audio_device, force_simulated=args.sem_audio)
    history = History(config.config_dir() / "historico")
    DevSpotifyApp(player, source, notice, history).run()


if __name__ == "__main__":
    main()
