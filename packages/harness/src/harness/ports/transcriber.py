"""Puerto Transcriber: audio a texto, en local (T10.1).

El canal no sabe si detrás hay whisper.cpp u otra cosa: solo entrega un archivo y recibe texto.
"""

from pathlib import Path
from typing import Protocol


class TranscriptionError(Exception):
    """La transcripción falló. El mensaje es corto y apto para mostrarse al usuario."""


class Transcriber(Protocol):
    name: str  # para la telemetría (por ejemplo "whisper_cpp:small")

    def transcribe(self, audio: Path, language: str) -> str:
        """Devuelve el texto. Lanza ``TranscriptionError`` si falla o no se oyó nada."""
        ...
