"""``Reply`` del kernel → texto HTML y botones de Telegram."""

from harness.kernel import Button, Reply
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

from harness_telegram.telegram_markdown import markdown_to_telegram_html


def inline_markup(buttons: list[list[Button]]) -> InlineKeyboardMarkup | None:
    if not buttons:
        return None
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(b.label, callback_data=b.data) for b in row] for row in buttons]
    )


def render(reply: Reply) -> tuple[str, InlineKeyboardMarkup | None]:
    return markdown_to_telegram_html(reply.text), inline_markup(reply.buttons)


def keyboard_markup(rows: list[list[str]]) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, is_persistent=True)
