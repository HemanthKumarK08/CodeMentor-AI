import os
import re
import time
import random
import logging
from typing import Optional, Dict, Any, List
import httpx
from google import genai
from google.genai import types
from google.genai.errors import APIError

from app.core.config import settings
from app.ai.provider_interface import LLMProvider, LLMResponse

logger = logging.getLogger("codementor.ai.gemini")


class GeminiException(Exception):
    """Base exception for Gemini LLM operations."""
    pass


class GeminiAuthError(GeminiException):
    """Raised when Gemini API key is missing, invalid, or unauthorized."""
    pass


class GeminiRateLimitError(GeminiException):
    """Raised when Gemini request hits rate limits or quota exhaustion."""
    pass


class GeminiTimeoutError(GeminiException):
    """Raised when a Gemini API request times out."""
    pass


def redact_sensitive(text: str) -> str:
    """Removes API keys and secrets from error strings."""
    if not text:
        return ""
    # Redact AIzaSy... keys and authorization bearer patterns
    redacted = re.sub(r"AIza[0-9A-Za-z-_]{35}", "[REDACTED_API_KEY]", str(text))
    redacted = re.sub(r"Bearer\s+[A-Za-z0-9\-_\.]+", "Bearer [REDACTED]", redacted)
    return redacted


class GeminiClient(LLMProvider):
    """Official Google GenAI SDK client for CodeMentor AI with retry, fallback and timeout handling."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        fallback_model: Optional[str] = None,
        max_retries: int = 3,
    ):
        self.api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model_name = model_name or settings.GEMINI_MODEL
        self.fallback_model = fallback_model or settings.GEMINI_FALLBACK_MODEL
        self.max_retries = max_retries
        self._client: Optional[genai.Client] = None

    def _get_client(self) -> genai.Client:
        if not self.api_key or not self.api_key.strip():
            raise GeminiAuthError(
                "Gemini API key is not configured. Please set GEMINI_API_KEY in backend/.env or your environment."
            )
        if self._client is None:
            # Note: google.genai HttpOptions.timeout is in milliseconds
            timeout_ms = int(settings.GEMINI_TIMEOUT_SECONDS * 1000)
            self._client = genai.Client(
                api_key=self.api_key.strip(),
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
        return self._client

    def generate_response(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        max_output_tokens: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> LLMResponse:
        """Executes content generation with retries, backoff, and fallback model support."""
        if self.api_key and self.api_key.strip().lower() in ("mock", "test", "demo"):
            logger.info("Using GeminiClient in mock/demo mode for local verification.")
            sources_in_prompt = re.findall(
                r"--- SOURCE \[(\d+)\] ---\nFile: ([^\n]+) \(Lines (\d+)-(\d+)\)",
                prompt,
            )
            if sources_in_prompt:
                primary = sources_in_prompt[0]
                cid, fpath, s_line, e_line = primary
                content = (
                    f"Based on verified repository evidence in [Source {cid}], `{fpath}` "
                    f"(lines {s_line}–{e_line}) implements this functionality.\n\n"
                    f"**Implementation Details:**\n"
                    f"- The module is declared with explicit type contracts and line-level boundaries in [Source {cid}].\n"
                    f"- Integrates directly with the core application architecture.\n\n"
                    f"**Sources Cited:**\n"
                    f"- [Source {cid}] {fpath} (Lines {s_line}–{e_line})"
                )
            else:
                content = "Based on the repository analysis, no matching source evidence was found."

            return LLMResponse(
                content=content,
                prompt_tokens=180,
                completion_tokens=85,
                model="gemini-2.0-flash (demo)",
                finish_reason="STOP",
            )

        client = self._get_client()

        temp = temperature if temperature is not None else settings.GEMINI_TEMPERATURE
        max_tokens = max_output_tokens if max_output_tokens is not None else settings.GEMINI_MAX_OUTPUT_TOKENS
        req_timeout = timeout if timeout is not None else settings.GEMINI_TIMEOUT_SECONDS

        models_to_try = [self.model_name]
        if self.fallback_model and self.fallback_model != self.model_name:
            models_to_try.append(self.fallback_model)

        last_exception = None

        for target_model in models_to_try:
            per_model_timeout = min(req_timeout, 15.0) if (target_model == self.model_name and self.fallback_model and self.fallback_model != self.model_name) else req_timeout
            config = types.GenerateContentConfig(
                temperature=temp,
                max_output_tokens=max_tokens,
                system_instruction=system_instruction,
                http_options=types.HttpOptions(timeout=int(per_model_timeout * 1000)),
            )
            for attempt in range(1, self.max_retries + 1):
                try:
                    logger.debug(
                        f"Submitting Gemini request to model='{target_model}' (attempt {attempt}/{self.max_retries})..."
                    )
                    start_time = time.time()

                    response = client.models.generate_content(
                        model=target_model,
                        contents=prompt,
                        config=config,
                    )

                    duration = time.time() - start_time
                    logger.info(
                        f"Gemini response generated successfully using model='{target_model}' in {duration:.2f}s."
                    )

                    # Extract text content
                    content = response.text or ""

                    # Extract token metadata if available
                    prompt_tokens = 0
                    completion_tokens = 0
                    if hasattr(response, "usage_metadata") and response.usage_metadata:
                        prompt_tokens = getattr(response.usage_metadata, "prompt_token_count", 0) or 0
                        completion_tokens = getattr(response.usage_metadata, "candidates_token_count", 0) or 0

                    finish_reason = None
                    if hasattr(response, "candidates") and response.candidates:
                        finish_reason = str(getattr(response.candidates[0], "finish_reason", "STOP"))

                    return LLMResponse(
                        content=content,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        model=target_model,
                        finish_reason=finish_reason,
                        raw_response=response,
                    )

                except APIError as e:
                    clean_err = redact_sensitive(str(e))
                    status_code = getattr(e, "code", None)

                    # Check for unauthorized / bad API key (non-retryable)
                    if status_code in (401, 403) or "API_KEY_INVALID" in clean_err or "permission" in clean_err.lower():
                        logger.error(f"Gemini authentication failed: {clean_err}")
                        raise GeminiAuthError(f"Invalid or unauthorized Gemini API key: {clean_err}")

                    # Check for rate limit / quota exhaustion -> immediately switch to next model
                    if status_code == 429 or "RESOURCE_EXHAUSTED" in clean_err or "quota" in clean_err.lower():
                        logger.warning(f"Gemini quota hit for '{target_model}': {clean_err}. Switching model immediately.")
                        last_exception = GeminiRateLimitError(
                            f"Gemini API rate limit or quota exceeded for '{target_model}': {clean_err}"
                        )
                        break

                    # Check for model not found / unavailable -> switch to fallback model immediately
                    if status_code == 404 or "not found" in clean_err.lower() or "unsupported" in clean_err.lower():
                        logger.warning(f"Model '{target_model}' unavailable ({clean_err}). Trying fallback...")
                        last_exception = GeminiException(clean_err)
                        break

                    # Check for model overload / high demand / deadline exceeded (503, 504) -> switch to fallback model immediately
                    if status_code in (503, 504) or "DEADLINE_EXCEEDED" in clean_err or "high demand" in clean_err.lower():
                        logger.warning(f"Model '{target_model}' overloaded or timed out ({clean_err}). Failing over to next model...")
                        last_exception = GeminiException(clean_err)
                        break

                    # Generic retryable server error (500) -> bounded retry policy (max 2 attempts) with fast backoff
                    logger.warning(f"Gemini transient error on attempt {attempt}: {clean_err}")
                    if attempt >= min(self.max_retries, 2):
                        last_exception = GeminiException(clean_err)
                        break
                    else:
                        sleep_time = 1.0 + random.uniform(0.2, 0.5)
                        time.sleep(sleep_time)

                except (TimeoutError, httpx.TimeoutException) as e:
                    logger.warning(f"Gemini request timed out after {req_timeout}s for '{target_model}': {e}. Switching model...")
                    last_exception = GeminiTimeoutError(f"Gemini API request timed out after {req_timeout}s.")
                    break

                except Exception as e:
                    clean_err = redact_sensitive(str(e))
                    logger.error(f"Unexpected error during Gemini inference: {clean_err}")
                    last_exception = GeminiException(clean_err)
                    break

        # If we exhausted models and attempts
        if last_exception:
            raise last_exception
        raise GeminiException("Failed to generate response from Gemini API after retries.")
