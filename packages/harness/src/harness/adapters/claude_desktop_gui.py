"""Adaptador ``claude_desktop_gui``: abre Claude Desktop, pega el prompt y lee la respuesta.

Basado en ``prompt_claude_desktop`` de ``legacy/`` (ADR-0009). El prompt nunca se teclea: va
por el portapapeles y se pega, así ningún texto del usuario se convierte en teclas o comandos.
Las únicas teclas que se mandan son los atajos fijos de ``assistant_gui`` en la config.

Para leer la respuesta (T12.1) se le pide a Claude que termine con una línea ``<<END>>`` y se
copia la última respuesta cada ``poll_s`` hasta ver esa marca. Hay tres formas de copiar, en
este orden: ``copy_hotkey``, arrastrar el mouse sobre el chat (``copy_drag_*``) o buscar la
imagen del botón "copiar" (``copy_button_image``).
"""

import threading
import time
from collections.abc import Callable
from typing import Any

from harness.kernel.config import AssistantGuiConfig
from harness.ports.assistant import AssistantResult

MARK = "<<END>>"
# No termina en la marca: si lo copiado es mi propio mensaje, no debe parecer una respuesta.
INSTRUCTION_END = f"{MARK} and nothing else."
INSTRUCTION = f"\n\nEnd your reply with a final line containing only the marker {INSTRUCTION_END}"

# La pantalla es una sola: dos pedidos a la vez se pisarían. El segundo espera su turno.
_SCREEN_LOCK = threading.Lock()


def strip_mark(text: str) -> str | None:
    """El texto sin la marca final, o ``None`` si la marca todavía no está."""
    text = text.rstrip()
    if not text.endswith(MARK):
        return None
    body = text[: -len(MARK)]
    cut = body.rfind(INSTRUCTION_END)
    if cut >= 0:  # el arrastre también tomó mi mensaje: queda solo lo que vino después
        body = body[cut + len(INSTRUCTION_END) :]
    return body.strip()


class ClaudeDesktopGuiAssistant:
    name = "claude_desktop_gui"

    def __init__(
        self,
        config: AssistantGuiConfig,
        gui: Any = None,
        clipboard: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """``gui`` y ``clipboard`` son ``pyautogui`` y ``pyperclip``; los tests pasan falsos."""
        self.config = config
        self._gui = gui
        self._clipboard = clipboard
        self._sleep = sleep
        self._clock = clock

    def _tools(self) -> tuple[Any, Any]:
        # Import tardío: pyautogui toca la pantalla al importarse y los tests no lo necesitan.
        if self._gui is None:
            import pyautogui

            self._gui = pyautogui
        if self._clipboard is None:
            import pyperclip

            self._clipboard = pyperclip
        return self._gui, self._clipboard

    def _cannot_read(self) -> str | None:
        cfg = self.config
        if cfg.copy_hotkey or (cfg.copy_drag_start and cfg.copy_drag_end):
            return None
        if cfg.copy_button_image is None:
            return "set copy_hotkey, copy_drag_start/end or copy_button_image in assistant_gui"
        if not cfg.copy_button_image.is_file():
            return f"copy button image not found: {cfg.copy_button_image}"
        return None

    def send(self, prompt: str, expect_reply: bool = False) -> AssistantResult:
        if expect_reply and (problem := self._cannot_read()):
            return AssistantResult(ok=False, error=problem)  # ni se envía: no se podría leer
        sent = False
        with _SCREEN_LOCK:
            try:
                gui, clipboard = self._tools()
                gui.FAILSAFE = True  # mover el mouse a una esquina aborta
                full = prompt + INSTRUCTION if expect_reply else prompt
                self._paste_in_new_chat(gui, clipboard, full)
                sent = True
                if not expect_reply:
                    return AssistantResult(ok=True, sent=True)
                clipboard.copy("")  # que el prompt (con la marca) no pase por respuesta
                return self._read_reply(gui, clipboard)
            except Exception as error:  # FailSafeException, sin pantalla, etc.
                message = f"{type(error).__name__}: {error}"
                return AssistantResult(ok=False, sent=sent, error=message)

    def _paste_in_new_chat(self, gui: Any, clipboard: Any, prompt: str) -> None:
        cfg = self.config
        clipboard.copy(prompt)
        gui.hotkey(*cfg.search_hotkey)
        self._sleep(cfg.search_wait_s)
        gui.write(cfg.app_name, interval=0.02)
        self._sleep(0.5)
        gui.press("enter")
        self._sleep(cfg.startup_wait_s)
        gui.hotkey(*cfg.new_chat_hotkey)
        self._sleep(cfg.new_chat_wait_s)
        gui.hotkey("ctrl", "v")
        self._sleep(cfg.paste_wait_s)
        gui.press("enter")

    def _read_reply(self, gui: Any, clipboard: Any) -> AssistantResult:
        cfg = self.config
        deadline = self._clock() + cfg.reply_timeout_s
        attempts = 0
        while self._clock() < deadline:
            self._sleep(cfg.poll_s)
            self._scroll_to_bottom(gui)
            attempts += 1
            if not self._copy_last_reply(gui):
                continue
            self._sleep(cfg.copy_wait_s)
            reply = strip_mark(clipboard.paste() or "")
            if reply is not None:
                return AssistantResult(ok=True, sent=True, text=reply, attempts=attempts)
        return AssistantResult(ok=False, sent=True, error="timeout", attempts=attempts)

    def _scroll_to_bottom(self, gui: Any) -> None:
        if self.config.scroll_hotkey:
            gui.hotkey(*self.config.scroll_hotkey)
            return
        width, height = gui.size()
        gui.scroll(-10000, x=width // 2, y=height // 2)  # rueda sobre el chat

    def _copy_last_reply(self, gui: Any) -> bool:
        """Pulsa "copiar" en la última respuesta. ``False`` si no encontró el botón."""
        cfg = self.config
        if cfg.copy_hotkey:
            gui.hotkey(*cfg.copy_hotkey)
            return True
        if cfg.copy_drag_start and cfg.copy_drag_end:
            gui.moveTo(*_pixels(gui, cfg.copy_drag_start))
            gui.mouseDown()
            try:
                gui.moveTo(*_pixels(gui, cfg.copy_drag_end), duration=cfg.copy_drag_duration_s)
            finally:
                gui.mouseUp()  # nunca dejar el botón apretado
            gui.hotkey("ctrl", "c")
            return True
        try:
            boxes = list(gui.locateAllOnScreen(str(cfg.copy_button_image)))
        except Exception as error:
            if type(error).__name__ == "ImageNotFoundException":
                return False
            raise
        if not boxes:
            return False
        left, top, width, height = max(boxes, key=lambda b: b[1] + b[3])  # la más baja
        gui.click(left + width // 2, top + height // 2)
        return True


def _pixels(gui: Any, point: tuple[float, float]) -> tuple[int, int]:
    """Fracciones de la pantalla (0-1) o píxeles (> 1), como en el script de calibración."""
    width, height = gui.size()
    x, y = point
    return round(x * width if x <= 1 else x), round(y * height if y <= 1 else y)
