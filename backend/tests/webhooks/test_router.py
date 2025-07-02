import json
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

from src.main import app


@pytest.mark.asyncio()
async def test_webhook_integration(mocker):
    base = Path(__file__).resolve().parent.parent / "fixtures" / "webhooks"
    with (base / "test_echo.json").open() as f:
        payload = json.load(f)
    mock_run = AsyncMock()
    mocker.patch(
        "src.api.webhooks.base.DependencyContainer.get_orchestrator",
        return_value=type("O", (), {"run_pipeline": mock_run})(),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as client:
        response = await client.post("/api/webhooks/test_echo", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["queued"] is True

    mock_run.assert_awaited()
