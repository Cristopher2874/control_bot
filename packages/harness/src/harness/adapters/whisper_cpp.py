"""Adaptador whisper.cpp del puerto Transcriber (T10.1).

Misma receta que ``tools/speech/transcribe.py`` de video-edit-tool:

1. ffmpeg convierte el audio (el ``.ogg`` de Telegram) a WAV de 16 kHz mono.
2. ``whisper-cli`` lo transcribe; ``-nt`` = texto sin marcas de tiempo.

Siempre con lista de argumentos y sin shell. El WAV vive en un directorio temporal que se
borra al terminar.
"""

import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from harness.kernel.config import TranscriberConfig
from harness.ports.transcriber import TranscriptionError

TIMEOUT_S = 300
# whisper marca el silencio o el ruido entre corchetes: [BLANK_AUDIO], [Music]...
NOISE = re.compile(r"\[[^\]]*\]|\([^)]*\)")

Runner = Callable[..., subprocess.CompletedProcess[str]]


class WhisperCppTranscriber:
    def __init__(self, config: TranscriberConfig, run: Runner = subprocess.run) -> None:
        self.config = config
        self.name = f"whisper_cpp:{config.model}"
        self._run = run

    def _ffmpeg(self) -> str:
        if self.config.ffmpeg is not None:
            return str(self.config.ffmpeg)
        found = shutil.which("ffmpeg")
        if found is None:
            raise TranscriptionError("FFmpeg not found on PATH.")
        return found

    def _call(self, args: list[str], step: str) -> str:
        kwargs: dict[str, Any] = {
            "capture_output": True,
            "encoding": "utf-8",
            "errors": "replace",
            "check": True,
            "timeout": TIMEOUT_S,
        }
        try:
            return self._run(args, **kwargs).stdout or ""
        except subprocess.TimeoutExpired as error:
            raise TranscriptionError(f"{step} took too long.") from error
        except (subprocess.CalledProcessError, OSError) as error:
            raise TranscriptionError(f"{step} failed.") from error

    def transcribe(self, audio: Path, language: str) -> str:
        cfg = self.config
        if not cfg.exe.is_file():
            raise TranscriptionError("whisper-cli not found (check transcriber.exe).")
        if not cfg.model_path.is_file():
            raise TranscriptionError(f"Model '{cfg.model}' not found (check transcriber).")
        with tempfile.TemporaryDirectory(prefix="harness-voice-") as tmp:
            wav = Path(tmp) / "audio.wav"
            self._call(
                [self._ffmpeg(), "-loglevel", "error", "-i", str(audio),
                 "-ar", "16000", "-ac", "1", str(wav)],
                "Audio conversion",
            )
            out = self._call(
                [str(cfg.exe), "-m", str(cfg.model_path), "-f", str(wav),
                 "-l", language, "-nt", "-t", str(cfg.threads)],
                "Transcription",
            )
        text = " ".join(NOISE.sub(" ", out).split())
        if not text:
            raise TranscriptionError("Heard nothing.")
        return text
