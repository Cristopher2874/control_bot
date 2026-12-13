"""Calibrar cómo copiar la última respuesta de Claude Desktop arrastrando el mouse (T12.1).

No usa el harness: solo pyautogui y pyperclip. Abre un chat de prueba en Claude Desktop,
corre el script y, durante la cuenta regresiva, haz clic en la ventana de Claude.

    # 1. Encontrar coordenadas: mueve el mouse y mira la posición (Ctrl+C para salir)
    uv run python lab/experiments/gui_copy_calibrate.py --where

    # 2. Probar un arrastre (fracciones de la pantalla, 0-1; o píxeles si son > 1)
    uv run python lab/experiments/gui_copy_calibrate.py --start 0.30 0.20 --end 0.90 0.79

El arrastre va de arriba a la izquierda hacia abajo a la derecha: la selección termina al
final de la respuesta, donde va la marca <<END>>. Mover el mouse a una esquina aborta (FAILSAFE).
"""

import argparse
import time

import pyautogui
import pyperclip

MARK = "<<END>>"


def to_pixels(x: float, y: float) -> tuple[int, int]:
    width, height = pyautogui.size()
    px = x * width if x <= 1 else x
    py = y * height if y <= 1 else y
    return round(px), round(py)


def where() -> None:
    width, height = pyautogui.size()
    print(f"Screen: {width}x{height}. Move the mouse; Ctrl+C to stop.")
    try:
        while True:
            x, y = pyautogui.position()
            print(f"\rpixels ({x:5d}, {y:5d})   fraction ({x / width:.2f}, {y / height:.2f})  ",
                  end="", flush=True)
            time.sleep(0.2)
    except KeyboardInterrupt:
        print()


def drag_and_copy(args: argparse.Namespace) -> None:
    start = to_pixels(*args.start)
    end = to_pixels(*args.end)
    for left in range(args.delay, 0, -1):
        print(f"Click on Claude Desktop... {left}", end="\r", flush=True)
        time.sleep(1)
    print(" " * 40, end="\r")

    pyperclip.copy("")  # si después sigue vacío, la copia no funcionó
    if args.scroll:
        width, height = pyautogui.size()
        pyautogui.scroll(-10000, x=width // 2, y=height // 2)
        time.sleep(0.5)
    started = time.perf_counter()
    pyautogui.moveTo(*start)
    pyautogui.mouseDown()
    pyautogui.moveTo(*end, duration=args.duration)
    pyautogui.mouseUp()
    pyautogui.hotkey("ctrl", "c")
    time.sleep(args.copy_wait)
    text = pyperclip.paste() or ""
    took = time.perf_counter() - started

    print(f"Drag {start} -> {end} in {args.duration}s, copied in {took:.1f}s total.")
    if not text:
        print("Clipboard is EMPTY: the drag did not select text (start on text, not on a button?).")
        return
    lines = text.rstrip().splitlines()
    print(f"Copied {len(text)} chars, {len(lines)} lines. Ends with {MARK}: "
          f"{'YES' if text.rstrip().endswith(MARK) else 'no'}")
    print("--- first lines ---")
    print("\n".join(lines[:3]))
    print("--- last lines ---")
    print("\n".join(lines[-3:]))
    print("\nFor config/app.yaml (assistant_gui):")
    print(f"  copy_drag_start: [{args.start[0]}, {args.start[1]}]")
    print(f"  copy_drag_end: [{args.end[0]}, {args.end[1]}]")
    print(f"  copy_drag_duration_s: {args.duration}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--where", action="store_true", help="show the mouse position live")
    parser.add_argument("--start", nargs=2, type=float, default=[0.30, 0.20], metavar=("X", "Y"))
    parser.add_argument("--end", nargs=2, type=float, default=[0.90, 0.79], metavar=("X", "Y"))
    parser.add_argument("--duration", type=float, default=0.6, help="seconds the drag takes")
    parser.add_argument("--delay", type=int, default=4, help="seconds to switch to Claude")
    parser.add_argument("--scroll", action="store_true", help="scroll the chat to the bottom first")
    parser.add_argument("--copy-wait", type=float, default=0.3, help="seconds after ctrl+c")
    args = parser.parse_args()
    pyautogui.FAILSAFE = True
    if args.where:
        where()
    else:
        drag_and_copy(args)


if __name__ == "__main__":
    main()
