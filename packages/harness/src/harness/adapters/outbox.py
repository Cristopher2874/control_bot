"""Adaptador ``outbox_only``: no manda nada. El prompt ya quedó en ``.harness/outbox/``."""

from harness.ports.assistant import AssistantResult


class OutboxOnlyAssistant:
    name = "outbox_only"

    def send(self, prompt: str, expect_reply: bool = False) -> AssistantResult:
        if expect_reply:
            # "Enviado" (quedó en el outbox), pero nadie va a responder.
            return AssistantResult(ok=False, sent=True, error="outbox_only cannot read replies")
        return AssistantResult(ok=True, sent=True)
