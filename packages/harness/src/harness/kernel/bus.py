"""Bus de eventos: reparte cada evento a todos los que lo escuchan, en el mismo proceso."""

from collections.abc import Callable

from harness.kernel.events import Event

Handler = Callable[[Event], None]
ErrorHandler = Callable[[str, Exception], None]


class EventBus:
    """Síncrono y simple. Si un suscriptor falla, los demás reciben el evento igual."""

    def __init__(self, on_error: ErrorHandler | None = None) -> None:
        self._handlers: list[tuple[str, Handler]] = []
        self._on_error = on_error

    def subscribe(self, name: str, handler: Handler) -> None:
        self._handlers.append((name, handler))

    def publish(self, event: Event) -> None:
        for name, handler in self._handlers:
            try:
                handler(event)
            except Exception as error:  # un módulo roto no detiene a los demás
                if self._on_error:
                    self._on_error(name, error)
