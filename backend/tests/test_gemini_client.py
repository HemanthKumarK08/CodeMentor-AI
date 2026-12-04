import pytest
from unittest.mock import MagicMock, patch
from google.genai.errors import APIError
from app.ai.gemini_client import (
    GeminiClient,
    GeminiAuthError,
    GeminiRateLimitError,
    GeminiTimeoutError,
    redact_sensitive,
)


def test_redact_sensitive_keys():
    text_with_key = "Error connecting with AIzaSyD1234567890abcdefghijklmnopqrstuvwxyz key"
    redacted = redact_sensitive(text_with_key)
    assert "AIzaSy" not in redacted
    assert "[REDACTED_API_KEY]" in redacted

    text_with_auth = "Headers: Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.test"
    redacted_auth = redact_sensitive(text_with_auth)
    assert "eyJhbGci" not in redacted_auth
    assert "Bearer [REDACTED]" in redacted_auth


def test_gemini_missing_api_key_raises_auth_error():
    client = GeminiClient(api_key="")
    with pytest.raises(GeminiAuthError, match="not configured"):
        client.generate_response(prompt="Hello")


def test_gemini_client_successful_response():
    client = GeminiClient(api_key="valid-test-key")

    mock_resp = MagicMock()
    mock_resp.text = "In [Source 1], the auth flow is implemented."
    mock_resp.usage_metadata.prompt_token_count = 150
    mock_resp.usage_metadata.candidates_token_count = 80
    mock_resp.candidates = [MagicMock(finish_reason="STOP")]

    with patch("google.genai.Client") as mock_genai_client_cls:
        mock_instance = MagicMock()
        mock_instance.models.generate_content.return_value = mock_resp
        mock_genai_client_cls.return_value = mock_instance

        llm_resp = client.generate_response(prompt="Explain auth", system_instruction="Sys")

        assert "In [Source 1]" in llm_resp.content
        assert llm_resp.prompt_tokens == 150
        assert llm_resp.completion_tokens == 80
        assert llm_resp.finish_reason == "STOP"


def test_gemini_client_handles_rate_limits():
    client = GeminiClient(api_key="valid-test-key", max_retries=2)

    with patch("google.genai.Client") as mock_genai_client_cls:
        mock_instance = MagicMock()
        error = APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED quota exceeded"}})
        mock_instance.models.generate_content.side_effect = error
        mock_genai_client_cls.return_value = mock_instance

        with pytest.raises(GeminiRateLimitError, match="rate limit or quota"):
            client.generate_response(prompt="Test")
