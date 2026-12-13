"""Adaptador ``claude_desktop_gui``: abre Claude Desktop y pega el prompt (ADR-0009).

Basado en ``prompt_claude_desktop`` de ``legacy/``. El prompt nunca se teclea: va por el
portapapeles y se pega, así ningún texto del usuario se convierte en teclas o comandos.
Las únicas teclas que se mandan son los atajos fijos de ``assistant_gui`` en la config.
"""

import threading
import time

from harness.kernel.config import AssistantGuiConfig
from harness.ports.assistant import AssistantResult

# La pantalla es una sola: dos envíos a la vez se pisarían.
_SCREEN_LOCK = threading.Lock()


class ClaudeDesktopGuiAssistant:
    name = "claude_desktop_gui"

    def __init__(self, config: AssistantGuiConfig) -> None:
        self.config = config

    def send(self, prompt: str, expect_reply: bool = False) -> AssistantResult:
        if expect_reply:
            return AssistantResult(ok=False, error="reading replies arrives in T12.1")
        # Import tardío: pyautogui toca la pantalla al importarse y los tests no lo necesitan.
        import pyautogui
        import pyperclip

        cfg = self.config
        with _SCREEN_LOCK:
            try:
                pyautogui.FAILSAFE = True  # mover el mouse a una esquina aborta
                pyperclip.copy(prompt)
                pyautogui.hotkey(*cfg.search_hotkey)
                time.sleep(cfg.search_wait_s)
                pyautogui.write(cfg.app_name, interval=0.02)
                time.sleep(0.5)
                pyautogui.press("enter")
                time.sleep(cfg.startup_wait_s)
                pyautogui.hotkey(*cfg.new_chat_hotkey)
                time.sleep(cfg.new_chat_wait_s)
                pyautogui.hotkey("ctrl", "v")
                time.sleep(cfg.paste_wait_s)
                pyautogui.press("enter")
            except Exception as error:  # FailSafeException, sin pantalla, etc.
                return AssistantResult(ok=False, error=f"{type(error).__name__}: {error}")
        return AssistantResult(ok=True)
