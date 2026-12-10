from __future__ import annotations

from creator_assistant.config import Settings
from creator_assistant.llm import client


def test_chat_passes_configured_read_timeout_to_http_client(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "{}"}}]}

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            captured.update(kwargs)

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, *args, **kwargs) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr(client.httpx, "Client", FakeClient)

    result = client.chat(
        [{"role": "user", "content": "test"}],
        settings=Settings(llm_api_key="test-key", llm_base_url="https://example.test/v1/chat/completions"),
        timeout=300,
    )

    assert result == "{}"
    assert captured["timeout"] == 300
