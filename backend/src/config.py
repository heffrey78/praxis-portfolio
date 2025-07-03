import os
from typing import List

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "API")
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    VERSION: str = os.getenv("VERSION", "0.1.0")
    LOG_LEVEL: str = (
        "DEBUG"
        if os.getenv("ENVIRONMENT") == "test"
        else os.getenv("LOG_LEVEL", "INFO")
    )
    API_KEY: str = os.getenv("API_KEY", "your-secret-api-key")
    ALLOWED_ORIGINS: List[str] = os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:3000"
    ).split(",")
    ALLOWED_HOSTS: List[str] = os.getenv(
        "ALLOWED_HOSTS", "localhost,127.0.0.1,host.docker.internal"
    ).split(",")
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    # Evaluation settings
    EVALUATION_MODEL_ID: str = os.getenv("EVALUATION_MODEL_ID", "gpt-4.1-nano")
    EVALUATION_TEMPERATURE: float = float(os.getenv("EVALUATION_TEMPERATURE", 0.3))

    # OpenAI API configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # Slack API configuration
    SLACK_BOT_TOKEN: str = os.getenv("SLACK_BOT_TOKEN", "")
    SLACK_SIGNING_SECRET: str = os.getenv("SLACK_SIGNING_SECRET", "")

    # MCP Configuration (for agent interactions from webhooks)
    MCP_URL: str = os.getenv("PRAXIS_MCP_URL", "http://127.0.0.1:8081/mcp")
    MCP_TRANSPORT: str = os.getenv("PRAXIS_MCP_TRANSPORT", "sse")


settings = Settings()
