import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.infrastructure.lambda_handler import _handle_sqs
from app.telegram.sqs_handler import handle_sqs_records


def _make_record(message_id: str, body: dict[str, object] | str) -> dict[str, str]:
    raw_body = body if isinstance(body, str) else json.dumps(body)
    return {
        "messageId": message_id,
        "eventSource": "aws:sqs",
        "body": raw_body,
    }


class TestHandleSqsRecords:
    @pytest.mark.asyncio
    async def test_all_succeed_returns_empty_failures(self):
        bot = MagicMock()
        bot.send_message = AsyncMock()
        bot_app = MagicMock(bot=bot)

        records = [
            _make_record("msg-1", {"chat_id": 111, "text": "hello"}),
            _make_record("msg-2", {"chat_id": 222, "text": "world", "parse_mode": "Markdown"}),
        ]

        with patch("app.telegram.sqs_handler.get_application", AsyncMock(return_value=bot_app)):
            result = await handle_sqs_records(records)

        assert result == {"batchItemFailures": []}
        assert bot.send_message.await_count == 2

    @pytest.mark.asyncio
    async def test_partial_failure_returns_only_failed_message_id(self):
        bot = MagicMock()
        bot.send_message = AsyncMock(side_effect=[None, RuntimeError("Telegram 500"), None])
        bot_app = MagicMock(bot=bot)

        records = [
            _make_record("msg-1", {"chat_id": 111, "text": "one"}),
            _make_record("msg-2", {"chat_id": 222, "text": "two"}),
            _make_record("msg-3", {"chat_id": 333, "text": "three"}),
        ]

        with patch("app.telegram.sqs_handler.get_application", AsyncMock(return_value=bot_app)):
            result = await handle_sqs_records(records)

        assert result == {"batchItemFailures": [{"itemIdentifier": "msg-2"}]}
        assert bot.send_message.await_count == 3

    @pytest.mark.asyncio
    async def test_invalid_json_reports_item_failure(self):
        bot = MagicMock()
        bot.send_message = AsyncMock()
        bot_app = MagicMock(bot=bot)

        records = [
            _make_record("msg-bad", "not-valid-json"),
            _make_record("msg-ok", {"chat_id": 111, "text": "ok"}),
        ]

        with patch("app.telegram.sqs_handler.get_application", AsyncMock(return_value=bot_app)):
            result = await handle_sqs_records(records)

        assert result == {"batchItemFailures": [{"itemIdentifier": "msg-bad"}]}
        assert bot.send_message.await_count == 1


class TestLambdaHandleSqs:
    def test_returns_batch_item_failures_from_handler(self):
        expected = {"batchItemFailures": [{"itemIdentifier": "msg-2"}]}
        event = {"Records": [_make_record("msg-1", {"chat_id": 1, "text": "hi"})]}

        with patch(
            "app.telegram.sqs_handler.handle_sqs_records",
            AsyncMock(return_value=expected),
        ):
            result = _handle_sqs(event, None)

        assert result == expected

    def test_reraises_on_unhandled_crash(self):
        event = {"Records": [_make_record("msg-1", {"chat_id": 1, "text": "hi"})]}

        with (
            patch(
                "app.telegram.sqs_handler.handle_sqs_records",
                AsyncMock(side_effect=RuntimeError("boom")),
            ),
            pytest.raises(RuntimeError, match="boom"),
        ):
            _handle_sqs(event, None)
