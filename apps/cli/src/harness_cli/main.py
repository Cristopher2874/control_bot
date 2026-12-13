"""CLI mínima para probar el centro de mando sin Telegram.

    harness today
    harness check gym no --note "stayed with friends"
    harness log meal oatmeal with banana
    harness log mood 4 tired but ok
    harness close --dry-run
    harness assistant-test
"""

import argparse
import io
import sys
import time
from dataclasses import replace
from datetime import date

from harness.adapters import OutboxOnlyAssistant
from harness.kernel import DayClosedError, Intent, Kernel, build_kernel
from harness.kernel.assist import ask_assistant

YES = {"yes", "y"}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="harness", description="Command center CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("today", help="show today's habits and score")
    check = sub.add_parser("check", help="answer a habit with yes or no")
    check.add_argument("key", help="habit key, e.g. gym")
    check.add_argument("answer", choices=["yes", "no", "y", "n"])
    check.add_argument("--note", help="optional note")
    log = sub.add_parser("log", help="add a journal entry: wake, meal, idea, mood, note")
    log.add_argument("key", choices=["wake", "meal", "idea", "mood", "note"])
    log.add_argument("text", nargs="*", help="note text; for mood, a 1-5 number first")
    close = sub.add_parser("close", help="close the day and send it to the assistant")
    close.add_argument("--day", type=date.fromisoformat, help="YYYY-MM-DD (default: oldest open)")
    close.add_argument(
        "--dry-run", action="store_true", help="only save the prompt; do not send or close"
    )
    sub.add_parser(
        "assistant-test", help="send 'Reply with the word ok' to Claude Desktop and read it back"
    )
    return parser


def _assistant_test(kernel: Kernel) -> int:
    """Calibración de ``assistant_gui``: manda un prompt corto e imprime qué volvió y cuándo."""
    assistant = kernel.ctx.assistant
    if assistant is None or assistant.name != "claude_desktop_gui":
        print("Set 'assistant: claude_desktop_gui' in config/app.yaml first.")
        return 1
    print("Sending 'Reply with the word ok'. Don't touch the mouse or keyboard...")
    started = time.monotonic()
    result = ask_assistant(assistant, "Reply with the word ok", kernel.trace)
    seconds = time.monotonic() - started
    print(f"ok={result.ok} sent={result.sent} copy attempts={result.attempts} time={seconds:.1f}s")
    if result.text is not None:
        print(f"reply: {result.text!r}")
    else:
        print(f"error: {result.error}")
    return 0 if result.ok and (result.text or "").strip(" .\n").lower() == "ok" else 1


def _close(kernel: Kernel, day: date | None, dry_run: bool) -> int:
    closer = kernel.closer
    assert closer is not None
    if dry_run:
        closer.assistant = OutboxOnlyAssistant()
        path, questions = closer.preview(day)
        print(f"Prompt saved at {path} (nothing sent, day still open).")
        for q in questions:
            print(f"Pending: {q.text}")
        return 0
    step = closer.step(day)
    print(step.reply.text)
    if not step.closed:
        print("Answer it with 'harness check' or 'harness log', then run 'harness close' again.")
    return 0 if step.closed else 1


def _require(kernel: Kernel, module: str) -> bool:
    if module in kernel.modules:
        return True
    print(f"Module '{module}' is not active. Add it to 'modules:' in config/app.yaml.")
    return False


def main(argv: list[str] | None = None) -> int:
    # Si la salida se redirige a un archivo, Windows usaría cp1252 y fallaría con los íconos.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    kernel = build_kernel()

    if args.command == "assistant-test":
        return _assistant_test(kernel)
    if args.command == "close":
        return _close(kernel, args.day, args.dry_run)
    module = "journal" if args.command == "log" else "tracker"
    if not _require(kernel, module):
        return 1
    if args.command == "today":
        intent = Intent("tracker", "show", source="cli")
    elif args.command == "log":
        # Mismas reglas que un mensaje de Telegram: "meal oatmeal", "mood 4 tired".
        understood = kernel.modules["journal"].parse(" ".join([args.key, *args.text]))
        if understood is None:
            print(f"Could not read that. Example: harness log {args.key} <text>")
            return 1
        intent = replace(understood, source="cli")
    else:
        intent = Intent(
            "tracker", "check", key=args.key, value=args.answer in YES, note=args.note,
            source="cli",
        )
    try:
        reply = kernel.dispatch(intent)
    except DayClosedError:
        print("That day is already closed.")
        return 1
    if reply is not None:
        print(reply.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
