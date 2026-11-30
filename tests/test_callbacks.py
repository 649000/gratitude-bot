import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from app.telegram.handlers.callbacks import delete_callback, star_callback
from app.telegram.messages import EMOJI_STAR, ENTRY_REMOVED, ENTRY_VANISHED, STARRED


def _make_update(data: str, telegram_id: int = 111) -> MagicMock:
    update = MagicMock()
    update.effective_user = SimpleNamespace(id=telegram_id)
    query = MagicMock()
    query.data = data
    query.answer = AsyncMock()
    query.edit_message_text = AsyncMock()
    query.edit_message_reply_markup = AsyncMock()
    query.message = MagicMock()
    query.message.reply_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton(f"{EMOJI_STAR} Star", callback_data=data)]]
    )
    update.callback_query = query
    return update


@asynccontextmanager
async def _fake_session_ctx(session: AsyncMock):
    yield session


class TestStarCallback:
    @pytest.mark.asyncio
    async def test_stars_entry_for_owner(self):
        user_id = uuid.uuid4()
        entry_id = uuid.uuid4()
        db_user = SimpleNamespace(id=user_id, telegram_id=111)
        entry = SimpleNamespace(id=entry_id, user_id=user_id, starred=False)
        update = _make_update(f"star:{entry_id}", telegram_id=111)

        with (
            patch(
                "app.telegram.handlers.callbacks.get_session",
                return_value=_fake_session_ctx(AsyncMock()),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_user_by_telegram_id",
                new=AsyncMock(return_value=db_user),
            ) as mock_get_user,
            patch(
                "app.telegram.handlers.callbacks.get_entry_by_id",
                new=AsyncMock(return_value=entry),
            ) as mock_get_entry,
            patch(
                "app.telegram.handlers.callbacks.star_entry",
                new=AsyncMock(return_value=True),
            ) as mock_star_entry,
        ):
            await star_callback(update, MagicMock())

        mock_get_user.assert_awaited_once()
        mock_get_entry.assert_awaited_once_with(mock_get_entry.call_args.args[0], entry_id, user_id)
        mock_star_entry.assert_awaited_once_with(
            mock_star_entry.call_args.args[0], entry_id, user_id, starred=True
        )
        update.callback_query.edit_message_reply_markup.assert_awaited_once()
        update.callback_query.answer.assert_awaited_once_with(STARRED)

    @pytest.mark.asyncio
    async def test_rejects_non_owner(self):
        other_user_id = uuid.uuid4()
        entry_id = uuid.uuid4()
        other_user = SimpleNamespace(id=other_user_id, telegram_id=222)
        update = _make_update(f"star:{entry_id}", telegram_id=222)

        with (
            patch(
                "app.telegram.handlers.callbacks.get_session",
                return_value=_fake_session_ctx(AsyncMock()),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_user_by_telegram_id",
                new=AsyncMock(return_value=other_user),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_entry_by_id",
                new=AsyncMock(return_value=None),
            ) as mock_get_entry,
            patch(
                "app.telegram.handlers.callbacks.star_entry",
                new=AsyncMock(),
            ) as mock_star_entry,
        ):
            await star_callback(update, MagicMock())

        mock_get_entry.assert_awaited_once_with(
            mock_get_entry.call_args.args[0], entry_id, other_user_id
        )
        mock_star_entry.assert_not_awaited()
        update.callback_query.edit_message_reply_markup.assert_not_awaited()
        update.callback_query.answer.assert_awaited_once_with(ENTRY_VANISHED)

    @pytest.mark.asyncio
    async def test_rejects_unknown_user(self):
        entry_id = uuid.uuid4()
        update = _make_update(f"star:{entry_id}", telegram_id=999)

        with (
            patch(
                "app.telegram.handlers.callbacks.get_session",
                return_value=_fake_session_ctx(AsyncMock()),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_user_by_telegram_id",
                new=AsyncMock(return_value=None),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_entry_by_id",
                new=AsyncMock(),
            ) as mock_get_entry,
        ):
            await star_callback(update, MagicMock())

        mock_get_entry.assert_not_awaited()
        update.callback_query.answer.assert_awaited_once_with(ENTRY_VANISHED)


class TestDeleteCallback:
    @pytest.mark.asyncio
    async def test_deletes_entry_for_owner(self):
        user_id = uuid.uuid4()
        entry_id = uuid.uuid4()
        db_user = SimpleNamespace(id=user_id, telegram_id=111)
        entry = SimpleNamespace(id=entry_id, user_id=user_id)
        update = _make_update(f"del:{entry_id}", telegram_id=111)

        with (
            patch(
                "app.telegram.handlers.callbacks.get_session",
                return_value=_fake_session_ctx(AsyncMock()),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_user_by_telegram_id",
                new=AsyncMock(return_value=db_user),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_entry_by_id",
                new=AsyncMock(return_value=entry),
            ) as mock_get_entry,
            patch(
                "app.telegram.handlers.callbacks.delete_entry",
                new=AsyncMock(return_value=True),
            ) as mock_delete_entry,
        ):
            await delete_callback(update, MagicMock())

        mock_get_entry.assert_awaited_once_with(mock_get_entry.call_args.args[0], entry_id, user_id)
        mock_delete_entry.assert_awaited_once_with(
            mock_delete_entry.call_args.args[0], entry_id, user_id
        )
        update.callback_query.edit_message_text.assert_awaited_once_with(ENTRY_REMOVED)

    @pytest.mark.asyncio
    async def test_rejects_non_owner(self):
        other_user_id = uuid.uuid4()
        entry_id = uuid.uuid4()
        other_user = SimpleNamespace(id=other_user_id, telegram_id=222)
        update = _make_update(f"del:{entry_id}", telegram_id=222)

        with (
            patch(
                "app.telegram.handlers.callbacks.get_session",
                return_value=_fake_session_ctx(AsyncMock()),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_user_by_telegram_id",
                new=AsyncMock(return_value=other_user),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_entry_by_id",
                new=AsyncMock(return_value=None),
            ) as mock_get_entry,
            patch(
                "app.telegram.handlers.callbacks.delete_entry",
                new=AsyncMock(),
            ) as mock_delete_entry,
        ):
            await delete_callback(update, MagicMock())

        mock_get_entry.assert_awaited_once_with(
            mock_get_entry.call_args.args[0], entry_id, other_user_id
        )
        mock_delete_entry.assert_not_awaited()
        update.callback_query.edit_message_text.assert_awaited_once_with(ENTRY_VANISHED)

    @pytest.mark.asyncio
    async def test_rejects_unknown_user(self):
        entry_id = uuid.uuid4()
        update = _make_update(f"del:{entry_id}", telegram_id=999)

        with (
            patch(
                "app.telegram.handlers.callbacks.get_session",
                return_value=_fake_session_ctx(AsyncMock()),
            ),
            patch(
                "app.telegram.handlers.callbacks.get_user_by_telegram_id",
                new=AsyncMock(return_value=None),
            ),
            patch(
                "app.telegram.handlers.callbacks.delete_entry",
                new=AsyncMock(),
            ) as mock_delete_entry,
        ):
            await delete_callback(update, MagicMock())

        mock_delete_entry.assert_not_awaited()
        update.callback_query.edit_message_text.assert_awaited_once_with(ENTRY_VANISHED)
