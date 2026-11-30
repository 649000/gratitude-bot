from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_webhook_rejects_missing_secret_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.telegram.webhook.settings.telegram_webhook_secret", "super-secret")
    get_app = AsyncMock()
    monkeypatch.setattr("app.telegram.webhook.get_application", get_app)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/v1/telegram/webhook", json={"update_id": 1})

    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid secret token"
    get_app.assert_not_awaited()


@pytest.mark.asyncio
async def test_webhook_rejects_invalid_secret_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.telegram.webhook.settings.telegram_webhook_secret", "super-secret")
    get_app = AsyncMock()
    monkeypatch.setattr("app.telegram.webhook.get_application", get_app)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post(
            "/api/v1/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
            json={"update_id": 1},
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid secret token"
    get_app.assert_not_awaited()


@pytest.mark.asyncio
async def test_webhook_accepts_valid_secret_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.telegram.webhook.settings.telegram_webhook_secret", "super-secret")

    mock_bot_app = MagicMock()
    mock_bot_app.bot = MagicMock()
    mock_bot_app.process_update = AsyncMock()
    monkeypatch.setattr(
        "app.telegram.webhook.get_application", AsyncMock(return_value=mock_bot_app)
    )

    fake_update = MagicMock()
    with patch("app.telegram.webhook.Update.de_json", return_value=fake_update):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/v1/telegram/webhook",
                headers={"X-Telegram-Bot-Api-Secret-Token": "super-secret"},
                json={"update_id": 1},
            )

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    mock_bot_app.process_update.assert_awaited_once_with(fake_update)


@pytest.mark.asyncio
async def test_webhook_fails_closed_in_prod_without_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.telegram.webhook.settings.telegram_webhook_secret", "")
    monkeypatch.setattr("app.telegram.webhook.settings.env", "prod")
    get_app = AsyncMock()
    monkeypatch.setattr("app.telegram.webhook.get_application", get_app)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/v1/telegram/webhook", json={"update_id": 1})

    assert response.status_code == 500
    assert response.json()["detail"] == "Webhook secret not configured"
    get_app.assert_not_awaited()


@pytest.mark.asyncio
async def test_webhook_allows_unconfigured_secret_in_non_prod(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.telegram.webhook.settings.telegram_webhook_secret", "")
    monkeypatch.setattr("app.telegram.webhook.settings.env", "test")

    mock_bot_app = MagicMock()
    mock_bot_app.bot = MagicMock()
    mock_bot_app.process_update = AsyncMock()
    monkeypatch.setattr(
        "app.telegram.webhook.get_application", AsyncMock(return_value=mock_bot_app)
    )

    fake_update = MagicMock()
    with patch("app.telegram.webhook.Update.de_json", return_value=fake_update):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/v1/telegram/webhook", json={"update_id": 1})

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    mock_bot_app.process_update.assert_awaited_once_with(fake_update)
