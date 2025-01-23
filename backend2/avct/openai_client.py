class OpenAIClient:
    def __init__(self, api_key: str):
        self.api_key = api_key

    def chat(self, messages: list[dict]) -> dict:
        pass
