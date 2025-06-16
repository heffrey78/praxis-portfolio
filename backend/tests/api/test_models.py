"""Tests for the models API endpoint."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.models.chat import Model
from src.services.chat_model_service import ChatModelService
from src.services.model_service import ModelService


@pytest.mark.asyncio()
async def test_model_service_get_all_models():
    """Test ModelService.get_all_models() method (LLMs only, no agents)."""
    service = ModelService()

    # Mock the service registry to avoid real API calls
    with patch.object(service.container, "get_service_registry") as mock_registry:
        mock_registry.side_effect = Exception(
            "No registry"
        )  # Force fallback to direct creation

        # Mock the providers
        with (
            patch("src.services.model_service.OpenAIChatProvider") as mock_openai,
            patch("src.services.model_service.AnthropicChatProvider") as mock_anthropic,
            patch("src.services.model_service.OllamaChatProvider") as mock_ollama,
        ):
            # Setup mock providers
            mock_openai_instance = AsyncMock()
            mock_openai_instance.get_available_models = AsyncMock(
                return_value=["gpt-4", "gpt-3.5-turbo"]
            )
            mock_openai.return_value = mock_openai_instance

            mock_anthropic_instance = AsyncMock()
            mock_anthropic_instance.get_available_models = AsyncMock(
                return_value=["claude-3-opus-20240229"]
            )
            mock_anthropic.return_value = mock_anthropic_instance

            mock_ollama_instance = AsyncMock()
            mock_ollama_instance.get_available_models = AsyncMock(
                return_value=["llama2"]
            )
            mock_ollama.return_value = mock_ollama_instance

            # Clear cache to force fresh fetch
            service.clear_cache()

            # Get models
            models = await service.get_all_models()

            # Verify results - should only have LLM models, no agents
            assert len(models) == 4  # 2 OpenAI + 1 Anthropic + 1 Ollama (no agents)

            # Check model IDs
            model_ids = [m.id for m in models]
            assert "openai:gpt-4" in model_ids
            assert "openai:gpt-3.5-turbo" in model_ids
            assert "anthropic:claude-3-opus-20240229" in model_ids
            assert "ollama:llama2" in model_ids

            # Verify no agent models are included
            agent_models = [m for m in models if m.id.startswith("agent:")]
            assert len(agent_models) == 0


@pytest.mark.asyncio()
async def test_model_service_get_model_by_id():
    """Test ModelService.get_model_by_id() method."""
    service = ModelService()

    # Mock get_all_models to return test data
    test_models = [
        Model(id="openai:gpt-4", object="model", created=1234567890, owned_by="OpenAI"),
        Model(
            id="anthropic:claude-3",
            object="model",
            created=1234567890,
            owned_by="Anthropic",
        ),
    ]

    with patch.object(service, "get_all_models", return_value=test_models):
        # Test finding existing model
        model = await service.get_model_by_id("openai:gpt-4")
        assert model is not None
        assert model.id == "openai:gpt-4"
        assert model.owned_by == "OpenAI"

        # Test non-existent model
        model = await service.get_model_by_id("nonexistent:model")
        assert model is None


@pytest.mark.asyncio()
async def test_model_service_get_models_by_provider():
    """Test ModelService.get_models_by_provider() method."""
    service = ModelService()

    # Mock get_all_models to return test data
    test_models = [
        Model(id="openai:gpt-4", object="model", created=1234567890, owned_by="OpenAI"),
        Model(
            id="openai:gpt-3.5-turbo",
            object="model",
            created=1234567890,
            owned_by="OpenAI",
        ),
        Model(
            id="anthropic:claude-3",
            object="model",
            created=1234567890,
            owned_by="Anthropic",
        ),
        Model(
            id="ollama:llama2", object="model", created=1234567890, owned_by="Ollama"
        ),
    ]

    with patch.object(service, "get_all_models", return_value=test_models):
        # Test OpenAI models
        openai_models = await service.get_models_by_provider("openai")
        assert len(openai_models) == 2
        assert all(m.id.startswith("openai:") for m in openai_models)

        # Test Anthropic models
        anthropic_models = await service.get_models_by_provider("anthropic")
        assert len(anthropic_models) == 1
        assert anthropic_models[0].id == "anthropic:claude-3"

        # Test empty provider
        unknown_models = await service.get_models_by_provider("unknown")
        assert len(unknown_models) == 0


@pytest.mark.asyncio()
async def test_model_service_caching():
    """Test that ModelService properly caches results."""
    service = ModelService()

    # Mock the service registry to avoid real API calls
    with patch.object(service.container, "get_service_registry") as mock_registry:
        mock_registry.side_effect = Exception("No registry")  # Force fallback

        # Mock the providers
        with (
            patch("src.services.model_service.OpenAIChatProvider") as mock_openai,
            patch("src.services.model_service.AnthropicChatProvider") as mock_anthropic,
            patch("src.services.model_service.OllamaChatProvider") as mock_ollama,
        ):
            mock_openai_instance = AsyncMock()
            mock_openai_instance.get_available_models = AsyncMock(
                return_value=["gpt-4"]
            )
            mock_openai.return_value = mock_openai_instance

            mock_anthropic_instance = AsyncMock()
            mock_anthropic_instance.get_available_models = AsyncMock(return_value=[])
            mock_anthropic.return_value = mock_anthropic_instance

            mock_ollama_instance = AsyncMock()
            mock_ollama_instance.get_available_models = AsyncMock(return_value=[])
            mock_ollama.return_value = mock_ollama_instance

            # Mock agent service
            with patch.object(
                service.container, "get_agent_info_service"
            ) as mock_agent_service:
                mock_agent_service.return_value.get_all_agents.return_value = []

                # Clear cache
                service.clear_cache()

                # First call should hit the API
                models1 = await service.get_all_models()
                assert mock_openai_instance.get_available_models.call_count == 1

                # Second call should use cache
                models2 = await service.get_all_models()
                assert (
                    mock_openai_instance.get_available_models.call_count == 1
                )  # Still 1

                # Results should be the same
                assert len(models1) == len(models2)


@pytest.mark.asyncio()
async def test_chat_model_service_get_all_models():
    """Test ChatModelService.get_all_chat_models() method (LLMs + agents)."""
    service = ChatModelService()

    # Mock the underlying model service
    with patch.object(service.model_service, "get_all_models") as mock_llm_models:
        mock_llm_models.return_value = [
            Model(
                id="openai:gpt-4", object="model", created=1234567890, owned_by="OpenAI"
            ),
            Model(
                id="ollama:llama2",
                object="model",
                created=1234567890,
                owned_by="Ollama",
            ),
        ]

        # Mock agent service
        with patch.object(
            service.container, "get_agent_info_service"
        ) as mock_agent_service:
            mock_agent_info = MagicMock()
            mock_agent_info.id = "test-agent"
            mock_agent_service.return_value.get_all_agents.return_value = [
                mock_agent_info
            ]

            # Clear cache to force fresh fetch
            service.clear_cache()

            # Get chat models
            models = await service.get_all_chat_models()

            # Verify results - should have both LLMs and agents
            assert len(models) == 3  # 2 LLMs + 1 Agent

            # Check model IDs
            model_ids = [m.id for m in models]
            assert "openai:gpt-4" in model_ids
            assert "ollama:llama2" in model_ids
            assert "agent:test-agent" in model_ids


@pytest.mark.asyncio()
async def test_models_api_endpoint(test_client):
    """Test the /api/v1/models API endpoint (LLMs only)."""
    # Mock the model service
    with patch("src.api.models.model_service") as mock_service:
        test_models = [
            Model(
                id="openai:gpt-4", object="model", created=1234567890, owned_by="OpenAI"
            ),
            Model(
                id="anthropic:claude-3",
                object="model",
                created=1234567890,
                owned_by="Anthropic",
            ),
        ]
        mock_service.get_all_models = AsyncMock(return_value=test_models)

        response = await test_client.get(
            "/api/v1/models", headers={"Authorization": "Bearer test-key"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["object"] == "list"
        assert len(data["data"]) == 2
        assert data["data"][0]["id"] == "openai:gpt-4"
        assert data["data"][1]["id"] == "anthropic:claude-3"


@pytest.mark.asyncio()
async def test_chat_models_api_endpoint(test_client):
    """Test the /api/v1/chat/models API endpoint (LLMs + agents)."""
    # Mock the chat model service
    with patch("src.api.chat_models.chat_model_service") as mock_service:
        test_models = [
            Model(
                id="openai:gpt-4", object="model", created=1234567890, owned_by="OpenAI"
            ),
            Model(
                id="anthropic:claude-3",
                object="model",
                created=1234567890,
                owned_by="Anthropic",
            ),
            Model(
                id="agent:test-agent",
                object="model",
                created=1234567890,
                owned_by="praxis-agent-test-agent",
            ),
        ]
        mock_service.get_all_chat_models = AsyncMock(return_value=test_models)

        response = await test_client.get(
            "/api/v1/chat/models", headers={"Authorization": "Bearer test-key"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["object"] == "list"
        assert len(data["data"]) == 3
        assert data["data"][0]["id"] == "openai:gpt-4"
        assert data["data"][1]["id"] == "anthropic:claude-3"
        assert data["data"][2]["id"] == "agent:test-agent"


@pytest.mark.asyncio()
async def test_model_detail_api_endpoint(test_client):
    """Test the /api/v1/models/{model_id} API endpoint."""
    # Mock the model service
    with patch("src.api.models.model_service") as mock_service:
        test_model = Model(
            id="openai:gpt-4", object="model", created=1234567890, owned_by="OpenAI"
        )
        mock_service.get_model_by_id = AsyncMock(return_value=test_model)

        response = await test_client.get(
            "/api/v1/models/openai:gpt-4", headers={"Authorization": "Bearer test-key"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "openai:gpt-4"
        assert data["owned_by"] == "OpenAI"

        # Test non-existent model
        mock_service.get_model_by_id = AsyncMock(return_value=None)
        response = await test_client.get(
            "/api/v1/models/nonexistent", headers={"Authorization": "Bearer test-key"}
        )
        assert response.status_code == 404
