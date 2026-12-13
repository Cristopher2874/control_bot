"""CLI mínima para probar el centro de mando sin Telegram.

    harness today
    harness check gym no --note "stayed with friends"
"""

import argparse
import io
import sys

from harness.kernel import DayClosedError, Intent, Kernel, build_kernel

YES = {"yes", "y"}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="harness", description="Command center CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("today", help="show today's habits and score")
    check = sub.add_parser("check", help="answer a habit with yes or no")
    check.add_argument("key", help="habit key, e.g. gym")
    check.add_argument("answer", choices=["yes", "no", "y", "n"])
    check.add_argument("--note", help="optional note")
    return parser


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

    if not _require(kernel, "tracker"):
        return 1
    if args.command == "today":
        intent = Intent("tracker", "show", source="cli")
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
