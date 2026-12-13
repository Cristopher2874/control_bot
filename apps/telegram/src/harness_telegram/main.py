"""Composition root del bot: arma kernel, canal y notifier, y conecta los handlers de PTB.

    uv run harness-telegram
"""

import asyncio
import logging
import tempfile
from datetime import timedelta
from pathlib import Path

from harness.adapters import build_transcriber
from harness.config import Settings
from harness.kernel import Button, Reply, build_kernel
from harness.ports import TranscriptionError
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from harness_telegram.channel import SKIP, Channel
from harness_telegram.render import keyboard_markup, render

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Implementa el puerto ``Notifier``. Se puede llamar desde el loop o desde otro hilo."""

    def __init__(self, chat_id: int) -> None:
        self._chat_id = chat_id
        self._app: Application | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def attach(self, app: Application, loop: asyncio.AbstractEventLoop) -> None:
        self._app, self._loop = app, loop

    def send(self, text: str, buttons: list[list[Button]] | None = None) -> None:
        if self._app is None or self._loop is None:
            logger.warning("Notifier sin conectar: mensaje descartado")
            return
        html, markup = render(Reply(text, buttons=buttons or []))
        coro = self._app.bot.send_message(
            self._chat_id, html, parse_mode=ParseMode.HTML, reply_markup=markup
        )
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self._loop:
            self._loop.create_task(coro)  # ya estamos en el loop del bot: no bloquear
        else:
            asyncio.run_coroutine_threadsafe(coro, self._loop)


def build_app(settings: Settings) -> Application:
    assert settings.telegram_token is not None and settings.telegram_chat_id is not None
    kernel = build_kernel(settings)
    channel = Channel(kernel, settings.telegram_chat_id, build_transcriber(kernel.config))
    notifier = TelegramNotifier(settings.telegram_chat_id)
    kernel.ctx.notifier = notifier
    # Un mensaje y el scheduler nunca tocan el kernel al mismo tiempo.
    busy = asyncio.Lock()
    tasks: list[asyncio.Task[None]] = []

    async def scheduler_loop() -> None:
        assert kernel.scheduler is not None
        while True:
            try:
                async with busy:
                    await asyncio.to_thread(kernel.scheduler.tick)
            except Exception:  # un fallo del scheduler no tumba el bot
                logger.exception("scheduler tick failed")
            await asyncio.sleep(kernel.config.check_every_minutes * 60)

    async def post_init(app: Application) -> None:
        notifier.attach(app, asyncio.get_running_loop())
        tasks.append(asyncio.create_task(scheduler_loop()))

    async def post_shutdown(app: Application) -> None:
        for task in tasks:
            task.cancel()

    async def on_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        chat = update.effective_chat
        if update.message is None or not channel.is_allowed(chat.id if chat else None):
            return
        await update.message.reply_text(
            "Command center online.", reply_markup=keyboard_markup(channel.keyboard())
        )

    async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        if message is None or message.text is None:
            return
        text = SKIP if message.text.startswith(SKIP) else message.text
        # En un hilo: cerrar el día maneja Claude Desktop (~15 s) y no debe congelar el bot.
        async with busy:
            reply = await asyncio.to_thread(
                channel.handle_text, message.chat_id, text, message.date
            )
        if reply is not None:
            html, markup = render(reply)
            await message.reply_text(html, parse_mode=ParseMode.HTML, reply_markup=markup)

    async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        if message is None or message.voice is None:
            return
        if not channel.is_allowed(message.chat_id):
            return  # chat no autorizado: ni se descarga el audio
        duration = message.voice.duration  # PTB 22: int o timedelta según la versión
        seconds = duration.total_seconds() if isinstance(duration, timedelta) else duration
        status = await message.reply_text("Transcribing…")
        try:
            # El audio vive solo dentro de este bloque: al salir, la carpeta se borra.
            with tempfile.TemporaryDirectory(prefix="harness-voice-") as tmp:
                audio = Path(tmp) / "voice.ogg"
                file = await message.voice.get_file()
                await file.download_to_drive(audio)
                # Bloqueante (~11 s por 30 s de audio): en un hilo y sin el lock del kernel.
                text = await asyncio.to_thread(
                    channel.transcribe, message.chat_id, audio, seconds
                )
        except TranscriptionError as error:
            await status.edit_text(f"Couldn't transcribe: {error}")
            return
        await status.edit_text(f"Heard: {text}")
        async with busy:
            reply = await asyncio.to_thread(
                channel.handle_text, message.chat_id, text, message.date
            )
        if reply is not None:
            html, markup = render(reply)
            await message.reply_text(html, parse_mode=ParseMode.HTML, reply_markup=markup)

    async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        chat = update.effective_chat
        if query is None or query.data is None or not channel.is_allowed(chat.id if chat else None):
            return  # chat no autorizado: ni siquiera se responde al botón
        await query.answer()
        async with busy:
            reply = await asyncio.to_thread(
                channel.handle_callback, chat.id if chat else None, query.data
            )
        if reply is not None and query.message is not None:
            html, markup = render(reply)
            await context.bot.send_message(
                query.message.chat.id, html, parse_mode=ParseMode.HTML, reply_markup=markup
            )

    app = (
        ApplicationBuilder()
        .token(settings.telegram_token.get_secret_value())
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.add_handler(CommandHandler("start", on_start))
    app.add_handler(CommandHandler("skip", on_text))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))
    app.add_handler(CallbackQueryHandler(on_callback))
    return app


def main() -> int:
    settings = Settings()
    if settings.telegram_token is None or settings.telegram_chat_id is None:
        print("Missing HARNESS_TELEGRAM_TOKEN or HARNESS_TELEGRAM_CHAT_ID in .env")
        return 1
    logging.basicConfig(level=logging.WARNING)
    print("Command center bot running. Ctrl+C to stop.")
    build_app(settings).run_polling()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
