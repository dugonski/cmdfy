"""Acesso ao player: Spotify de verdade ou um player de demonstração."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

SCOPES = " ".join(
    [
        "user-read-playback-state",
        "user-modify-playback-state",
        "user-read-currently-playing",
        "user-library-read",
        "user-library-modify",
    ]
)


@dataclass
class PlaybackState:
    title: str
    artist: str
    album: str
    duration_ms: int
    progress_ms: int
    is_playing: bool
    device: str | None
    volume: int | None
    shuffle: bool
    track_id: str | None = None
    image_url: str | None = None
    fetched_at: float = field(default_factory=time.monotonic)

    def progress_now(self) -> int:
        """Progresso estimado agora, avançando o relógio entre uma consulta e outra."""
        if not self.is_playing:
            return self.progress_ms
        elapsed = (time.monotonic() - self.fetched_at) * 1000
        return min(self.duration_ms, int(self.progress_ms + elapsed))


class PlayerError(Exception):
    """Erro já traduzido para uma mensagem que dá para mostrar na tela."""


def explain(exc: Exception) -> str:
    if isinstance(exc, PlayerError):
        return str(exc)
    try:
        from requests.exceptions import ConnectionError, Timeout
        from spotipy.exceptions import SpotifyException
    except ImportError:  # pragma: no cover
        return str(exc)
    if isinstance(exc, SpotifyException):
        if exc.http_status == 404:
            return "nenhum dispositivo ativo · abra o spotify em algum aparelho e dê play"
        if exc.http_status == 403:
            return "o spotify recusou o comando · os controles exigem conta premium"
        if exc.http_status == 429:
            return "muitas requisições · aguarde alguns segundos"
        if exc.http_status == 401:
            return "sessão expirada · rode dev-spotify --logout e entre de novo"
        return f"erro do spotify ({exc.http_status})"
    if isinstance(exc, (ConnectionError, Timeout)):
        return "sem conexão com o spotify"
    return str(exc) or exc.__class__.__name__


class SpotifyPlayer:
    def __init__(self, client_id: str, redirect_uri: str, token_path: Path) -> None:
        import spotipy
        from spotipy.cache_handler import CacheFileHandler
        from spotipy.oauth2 import SpotifyPKCE

        token_path.parent.mkdir(parents=True, exist_ok=True)
        self._auth = SpotifyPKCE(
            client_id=client_id,
            redirect_uri=redirect_uri,
            scope=SCOPES,
            cache_handler=CacheFileHandler(cache_path=str(token_path)),
            open_browser=True,
        )
        self.sp = spotipy.Spotify(auth_manager=self._auth, requests_timeout=5, retries=0)

    def login(self) -> None:
        """Abre o navegador na primeira vez. Depois usa o token salvo."""
        self._auth.get_access_token(check_cache=True)

    def state(self) -> PlaybackState | None:
        pb = self.sp.current_playback(additional_types="episode")
        if not pb:
            return None
        item = pb.get("item") or {}
        device = pb.get("device") or {}
        if item.get("type") == "episode":
            artist = (item.get("show") or {}).get("name", "")
            album = "podcast"
            images = item.get("images") or []
        else:
            artist = ", ".join(a["name"] for a in item.get("artists", []))
            album = (item.get("album") or {}).get("name", "")
            images = (item.get("album") or {}).get("images") or []
        # a spotify manda da maior para a menor; a menor (64px) já basta para a pixel art
        image_url = images[-1]["url"] if images else None
        return PlaybackState(
            title=item.get("name", ""),
            artist=artist,
            album=album,
            duration_ms=item.get("duration_ms") or 0,
            progress_ms=pb.get("progress_ms") or 0,
            is_playing=bool(pb.get("is_playing")),
            device=device.get("name"),
            volume=device.get("volume_percent"),
            shuffle=bool(pb.get("shuffle_state")),
            track_id=item.get("id"),
            image_url=image_url,
        )

    def cover(self, st: PlaybackState):
        from dev_spotify.cover import fetch

        return fetch(st.image_url) if st.image_url else None

    def play(self) -> None:
        self.sp.start_playback()

    def pause(self) -> None:
        self.sp.pause_playback()

    def next(self) -> None:
        self.sp.next_track()

    def previous(self) -> None:
        self.sp.previous_track()

    def seek(self, ms: int) -> None:
        self.sp.seek_track(max(0, ms))

    def volume(self, pct: int) -> None:
        self.sp.volume(max(0, min(100, pct)))

    def shuffle(self, on: bool) -> None:
        self.sp.shuffle(on)

    def toggle_like(self, track_id: str) -> bool:
        liked = self.sp.current_user_saved_tracks_contains([track_id])[0]
        if liked:
            self.sp.current_user_saved_tracks_delete([track_id])
        else:
            self.sp.current_user_saved_tracks_add([track_id])
        return not liked

    def search_play(self, query: str) -> str:
        found = self.sp.search(q=query, type="track", limit=1)["tracks"]["items"]
        if not found:
            raise PlayerError(f"nada encontrado para “{query}”")
        track = found[0]
        self.sp.start_playback(uris=[track["uri"]])
        return f"{track['name']} · {track['artists'][0]['name']}"

    def devices(self) -> list[tuple[str, str, bool]]:
        return [(d["id"], d["name"], d["is_active"]) for d in self.sp.devices()["devices"]]

    def transfer(self, device_id: str) -> None:
        self.sp.transfer_playback(device_id, force_play=True)


DEMO_TRACKS = [
    ("Neon Sobre o Asfalto", "Os Pixels Elétricos", "Madrugada em 8 Bits", 214_000),
    ("Café às Três", "Lua de Garagem", "Sessões de Quintal", 187_000),
    ("Rota Sintética", "Ventania Digital", "Horizonte Analógico", 256_000),
    ("Chuva no Terminal", "Cursor Piscante", "stdout", 198_000),
]


class DemoPlayer:
    """Player falso, para testar a interface sem conta do Spotify."""

    def __init__(self) -> None:
        self._index = 0
        self._playing = True
        self._volume = 72
        self._shuffle = False
        self._liked: set[int] = set()
        self._pos_ms = 64_000
        self._since = time.monotonic()

    def _pos(self) -> int:
        if self._playing:
            return self._pos_ms + int((time.monotonic() - self._since) * 1000)
        return self._pos_ms

    def _set_pos(self, ms: int) -> None:
        self._pos_ms, self._since = ms, time.monotonic()

    def state(self) -> PlaybackState:
        title, artist, album, duration = DEMO_TRACKS[self._index]
        if self._pos() >= duration:
            self.next()
            title, artist, album, duration = DEMO_TRACKS[self._index]
        return PlaybackState(
            title, artist, album, duration, self._pos(), self._playing,
            "Demonstração", self._volume, self._shuffle, str(self._index),
        )

    def cover(self, st: PlaybackState):
        from dev_spotify.cover import demo_cover

        return demo_cover(int(st.track_id or 0))

    def play(self) -> None:
        self._set_pos(self._pos())
        self._playing = True

    def pause(self) -> None:
        self._set_pos(self._pos())
        self._playing = False

    def next(self) -> None:
        self._index = (self._index + 1) % len(DEMO_TRACKS)
        self._set_pos(0)

    def previous(self) -> None:
        if self._pos() > 3000:
            self._set_pos(0)
        else:
            self._index = (self._index - 1) % len(DEMO_TRACKS)
            self._set_pos(0)

    def seek(self, ms: int) -> None:
        self._set_pos(max(0, ms))

    def volume(self, pct: int) -> None:
        self._volume = max(0, min(100, pct))

    def shuffle(self, on: bool) -> None:
        self._shuffle = on

    def toggle_like(self, track_id: str) -> bool:
        i = int(track_id)
        self._liked ^= {i}
        return i in self._liked

    def search_play(self, query: str) -> str:
        q = query.lower()
        for i, (title, artist, *_rest) in enumerate(DEMO_TRACKS):
            if q in title.lower() or q in artist.lower():
                self._index, self._playing = i, True
                self._set_pos(0)
                return f"{title} · {artist}"
        raise PlayerError(f"nada encontrado para “{query}”")

    def devices(self) -> list[tuple[str, str, bool]]:
        return [("demo", "Demonstração", True)]

    def transfer(self, device_id: str) -> None:
        pass
