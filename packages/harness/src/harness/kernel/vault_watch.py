"""Avisar cuando Claude terminó de escribir la daily: Python solo *lee* el vault (ADR-0008).

Claude Desktop no avisa cuando acaba. En vez de leer su pantalla (eso llega en T12.1), se
mira si ``Daily/<día>.md`` cambió después de enviar el prompt.
"""

import threading
import time
from collections.abc import Callable
from pathlib import Path

WATCH_MINUTES = 15  # cuánto se espera a Claude antes de avisar que revises Claude Desktop


def mtime(path: Path) -> float | None:
    return path.stat().st_mtime if path.exists() else None


def wait_for_change(
    path: Path,
    before: float | None,
    timeout_s: float,
    interval_s: float = 30.0,
    settle_s: float = 30.0,
) -> bool:
    """Espera a que ``path`` aparezca o cambie. Luego espera ``settle_s`` sin cambios más."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        current = mtime(path)
        if current is not None and current != before:
            # Claude puede editar en varios pasos: espera a que se quede quieto.
            while True:
                time.sleep(settle_s)
                latest = mtime(path)
                if latest == current:
                    return True
                current = latest
        time.sleep(interval_s)
    return False


def watch_in_background(
    path: Path,
    before: float | None,
    on_done: Callable[[bool], None],
    timeout_s: float = WATCH_MINUTES * 60,
) -> threading.Thread:
    def run() -> None:
        on_done(wait_for_change(path, before, timeout_s))

    thread = threading.Thread(target=run, name="vault-watch", daemon=True)
    thread.start()
    return thread
