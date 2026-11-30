import json
import logging
from typing import Any

from telegram import InlineKeyboardMarkup

from app.telegram.bot import get_application

logger = logging.getLogger(__name__)


async def handle_sqs_records(records: list[dict[str, Any]]) -> dict[str, list[dict[str, str]]]:
    bot_app = await get_application()
    bot = bot_app.bot
    sent = 0
    batch_item_failures: list[dict[str, str]] = []

    for record in records:
        try:
            body = json.loads(record["body"])
            chat_id = body["chat_id"]
            text = body["text"]
            parse_mode = body.get("parse_mode")
            reply_markup_data = body.get("reply_markup")

            kwargs: dict[str, Any] = {}
            if parse_mode:
                kwargs["parse_mode"] = parse_mode
            if reply_markup_data:
                kwargs["reply_markup"] = InlineKeyboardMarkup.de_json(reply_markup_data, bot)

            await bot.send_message(
                chat_id=chat_id,
                text=text,
                **kwargs,
            )
            sent += 1
        except Exception:
            logger.exception("Failed to send SQS message to Telegram")
            if "messageId" in record:
                batch_item_failures.append({"itemIdentifier": record["messageId"]})

    logger.info(
        "Processed SQS records: sent=%d failed=%d",
        sent,
        len(batch_item_failures),
    )
    return {"batchItemFailures": batch_item_failures}
