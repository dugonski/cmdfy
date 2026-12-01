"""Fontes de áudio para o visualizador: captura do sistema ou simulação."""

from __future__ import annotations

import math
import threading
import time

import numpy as np

RATE = 44_100
BLOCK = 1024
WINDOW = 2048
FMIN, FMAX = 40.0, 16_000.0
DB_FLOOR, DB_CEIL = -80.0, -12.0
TILT_DB_PER_OCTAVE = 3.0  # música tem menos energia nos agudos; compensa um pouco


def spectrum_bands(samples: np.ndarray, n: int, rate: int = RATE) -> np.ndarray:
    """Divide o espectro em n bandas logarítmicas e devolve níveis entre 0 e 1."""
    if n <= 0:
        return np.zeros(0)
    windowed = samples * np.hanning(len(samples))
    mag = np.abs(np.fft.rfft(windowed)) / len(samples)
    freqs = np.fft.rfftfreq(len(samples), 1 / rate)

    edges = np.geomspace(FMIN, FMAX, n + 1)
    idx = np.searchsorted(freqs, edges)
    out = np.zeros(n)
    for i in range(n):
        a, b = idx[i], max(idx[i + 1], idx[i] + 1)
        if a < len(mag):
            out[i] = mag[a:b].max()

    centers = np.sqrt(edges[:-1] * edges[1:])
    db = 20 * np.log10(out + 1e-12) + TILT_DB_PER_OCTAVE * np.log2(centers / FMIN)
    return np.clip((db - DB_FLOOR) / (DB_CEIL - DB_FLOOR), 0.0, 1.0)


def resample(samples: np.ndarray, n: int) -> np.ndarray:
    """Reduz a forma de onda para n pontos, normalizada entre -1 e 1."""
    if n <= 0 or len(samples) == 0:
        return np.zeros(max(n, 0))
    x = np.linspace(0, len(samples) - 1, n)
    wave = np.interp(x, np.arange(len(samples)), samples)
    peak = max(float(np.abs(samples).max()), 0.05)
    return np.clip(wave / peak, -1.0, 1.0)


class AudioSource:
    name = "base"
    playing = True

    def spectrum(self, n: int) -> np.ndarray:
        raise NotImplementedError

    def waveform(self, n: int) -> np.ndarray:
        raise NotImplementedError

    def stop(self) -> None:
        pass


class LoopbackSource(AudioSource):
    """Captura o que está saindo nos alto-falantes (loopback/monitor)."""

    name = "áudio do sistema"

    def __init__(self, device: str | None = None) -> None:
        import soundcard as sc  # importa aqui: falha cedo se não houver servidor de áudio

        if device:
            self._mic = sc.get_microphone(device, include_loopback=True)
        else:
            self._mic = sc.get_microphone(str(sc.default_speaker().name), include_loopback=True)
        self._buf = np.zeros(WINDOW, dtype=np.float32)
        self._lock = threading.Lock()
        self._running = True
        self.error: Exception | None = None
        self._thread = threading.Thread(target=self._run, name="cmdfy-audio", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            with self._mic.recorder(samplerate=RATE, channels=1, blocksize=BLOCK) as rec:
                while self._running:
                    data = rec.record(numframes=BLOCK)
                    mono = data.mean(axis=1) if data.ndim > 1 else data
                    with self._lock:
                        self._buf = np.concatenate([self._buf[len(mono):], mono])[-WINDOW:]
        except Exception as exc:  # o visualizador cai para a simulação
            self.error = exc

    def _snapshot(self) -> np.ndarray:
        with self._lock:
            return self._buf.copy()

    def spectrum(self, n: int) -> np.ndarray:
        return spectrum_bands(self._snapshot(), n)

    def waveform(self, n: int) -> np.ndarray:
        return resample(self._snapshot()[-WINDOW // 2 :], n)

    def stop(self) -> None:
        self._running = False


class SimulatedSource(AudioSource):
    """Animação procedural que imita música, usada quando não dá para capturar áudio."""

    name = "simulado"

    def __init__(self, bpm: float = 118) -> None:
        self._bpm = bpm
        self._start = time.monotonic()
        self._energy = 1.0
        self._last = self._start
        self.error = None

    def _step(self) -> float:
        now = time.monotonic()
        dt, self._last = now - self._last, now
        target = 1.0 if self.playing else 0.0
        self._energy += (target - self._energy) * min(1.0, dt * 4)
        return now - self._start

    def spectrum(self, n: int) -> np.ndarray:
        t = self._step()
        x = np.linspace(0, 1, n)
        beat = abs(math.sin(math.pi * t * self._bpm / 60)) ** 6
        shape = 0.75 - 0.35 * x
        motion = (
            0.18 * np.sin(x * 23 + t * 3.1)
            + 0.12 * np.sin(x * 57 - t * 5.3)
            + 0.08 * np.sin(x * 131 + t * 8.7)
        )
        kick = beat * 0.35 * np.exp(-x * 6)
        return np.clip((shape + motion + kick) * self._energy, 0, 1)

    def waveform(self, n: int) -> np.ndarray:
        t = self._step()
        x = np.linspace(0, 4 * math.pi, n)
        wave = (
            0.55 * np.sin(x * 2 + t * 9)
            + 0.25 * np.sin(x * 5.3 - t * 13)
            + 0.15 * np.sin(x * 11.7 + t * 21)
        )
        return np.clip(wave * self._energy, -1, 1)


def open_source(device: str | None, force_simulated: bool = False) -> tuple[AudioSource, str | None]:
    """Tenta capturar o áudio do sistema. Se não conseguir, devolve a simulação e o motivo."""
    if force_simulated:
        return SimulatedSource(), None
    try:
        return LoopbackSource(device), None
    except Exception as exc:
        return SimulatedSource(), f"sem captura de áudio ({exc.__class__.__name__}) · usando simulação"
