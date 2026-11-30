from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackContext

from app.telegram.handlers.db import (
    get_or_create_user,
    get_random_entry,
    get_session,
)
from app.telegram.messages import (
    EMOJI_DELETE,
    EMOJI_STAR,
    JAR_EMPTY,
    SURPRISE_PREFIX,
    _escape_md,
    format_entry_date_local,
)


async def surprise_command(update: Update, context: CallbackContext) -> None:
    user = update.effective_user
    async with get_session() as session:
        db_user = await get_or_create_user(
            session,
            telegram_id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
        )
        entry = await get_random_entry(session, db_user.id)

    if not entry:
        await update.effective_message.reply_text(JAR_EMPTY)
        return

    tz = db_user.timezone or "UTC+8"
    date_str = format_entry_date_local(entry.created_at, tz)
    text = f'{SURPRISE_PREFIX}"{_escape_md(entry.content)}"\n\n_{_escape_md(date_str)}_'

    star_label = f"{EMOJI_STAR} Unstar" if entry.starred else f"{EMOJI_STAR} Star"
    reply_markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(star_label, callback_data=f"star:{entry.id}"),
                InlineKeyboardButton(f"{EMOJI_DELETE} Delete", callback_data=f"del:{entry.id}"),
            ]
        ]
    )

    await update.effective_message.reply_text(
        text,
        reply_markup=reply_markup,
        parse_mode="Markdown",
    )
