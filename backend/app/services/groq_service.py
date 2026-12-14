"""Reusable Groq LLM client with timeouts, retries and structured JSON validation."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Callable
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class GroqServiceError(RuntimeError):
    """Base error for Groq integration failures."""


class GroqNotConfiguredError(GroqServiceError):
    """Raised when GROQ_API_KEY is missing."""


class GroqRateLimitError(GroqServiceError):
    """Raised when Groq rate limits persist after retries."""


class GroqTimeoutError(GroqServiceError):
    """Raised when a Groq request times out."""


class GroqAPIError(GroqServiceError):
    """Raised on upstream HTTP or transport failures."""


class GroqValidationError(GroqServiceError):
    """Raised when Groq output cannot be parsed or fails schema validation."""


def _extract_json_object(raw: str) -> Any:
    cleaned = raw.strip()
    cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def _retry_delay(attempt: int, response: httpx.Response | None = None) -> float:
    if response is not None:
        retry_after = response.headers.get("retry-after") or response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(5.0, max(0.1, float(retry_after)))
            except ValueError:
                pass
    return min(4.0, 0.4 * (2**attempt))


class GroqService:
    """Provider client for Groq's OpenAI-compatible chat completions API."""

    def __init__(
        self,
        settings: Settings,
        *,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.settings = settings
        self._client_factory = client_factory or httpx.AsyncClient

    @property
    def configured(self) -> bool:
        return bool(self.settings.groq_api_key)

    @property
    def endpoint(self) -> str:
        return f"{self.settings.groq_base_url.rstrip('/')}/chat/completions"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.groq_api_key}",
            "Content-Type": "application/json",
        }

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
        max_tokens: int = 800,
        response_format: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> str:
        if not self.configured:
            raise GroqNotConfiguredError("GROQ_API_KEY is not configured.")

        request_timeout = timeout or max(1.0, float(self.settings.groq_timeout_seconds))
        max_retries = max(0, int(self.settings.groq_max_retries))
        payload: dict[str, Any] = {
            "model": self.settings.groq_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format

        last_exc: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                async with self._client_factory(timeout=request_timeout) as client:
                    response = await client.post(
                        self.endpoint,
                        headers=self._headers(),
                        json=payload,
                    )
                    status_code = getattr(response, "status_code", 200)
                    if status_code == 429:
                        if attempt < max_retries:
                            await asyncio.sleep(_retry_delay(attempt, response))
                            continue
                        raise GroqRateLimitError("Groq API rate limit exceeded.")
                    if status_code in {500, 502, 503, 504} and attempt < max_retries:
                        await asyncio.sleep(_retry_delay(attempt, response))
                        continue
                    if (
                        status_code == 400
                        and "response_format" in payload
                        and "response_format" in getattr(response, "text", "").lower()
                    ):
                        payload.pop("response_format", None)
                        continue
                    response.raise_for_status()
                    data = response.json()
            except GroqServiceError:
                raise
            except httpx.TimeoutException as exc:
                last_exc = exc
                if attempt < max_retries:
                    await asyncio.sleep(_retry_delay(attempt))
                    continue
                raise GroqTimeoutError("Groq API request timed out.") from exc
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code if exc.response is not None else 0
                if code == 429:
                    if attempt < max_retries:
                        await asyncio.sleep(_retry_delay(attempt, exc.response))
                        continue
                    raise GroqRateLimitError("Groq API rate limit exceeded.") from exc
                if code in {500, 502, 503, 504} and attempt < max_retries:
                    last_exc = exc
                    await asyncio.sleep(_retry_delay(attempt, exc.response))
                    continue
                raise GroqAPIError(f"Groq API returned HTTP {code}.") from exc
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < max_retries:
                    await asyncio.sleep(_retry_delay(attempt))
                    continue
                raise GroqAPIError("Groq API transport failure.") from exc
            except Exception as exc:  # noqa: BLE001 - wrap unexpected client errors safely
                raise GroqAPIError("Groq API request failed.") from exc

            try:
                content = data["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError) as exc:
                raise GroqValidationError("Groq API returned an unexpected payload shape.") from exc

            if not isinstance(content, str) or not content.strip():
                raise GroqValidationError("Groq API returned empty message content.")
            return content.strip()

        raise GroqAPIError("Groq API request failed after retries.") from last_exc

    async def structured_completion(
        self,
        messages: list[dict[str, str]],
        response_model: type[T],
        *,
        temperature: float = 0.2,
        max_tokens: int = 900,
        timeout: float | None = None,
    ) -> T:
        raw = await self.chat_completion(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            timeout=timeout,
        )
        try:
            parsed = _extract_json_object(raw)
        except json.JSONDecodeError as exc:
            raise GroqValidationError("Groq API did not return valid JSON.") from exc

        try:
            return response_model.model_validate(parsed)
        except ValidationError as exc:
            raise GroqValidationError("Groq JSON output failed schema validation.") from exc

    async def stream_chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.4,
        max_tokens: int = 700,
        timeout: float = 60.0,
    ) -> AsyncIterator[str]:
        if not self.configured:
            raise GroqNotConfiguredError("GROQ_API_KEY is not configured.")

        async with self._client_factory(timeout=timeout) as client:
            async with client.stream(
                "POST",
                self.endpoint,
                headers=self._headers(),
                json={
                    "model": self.settings.groq_model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if raw == "[DONE]":
                        break
                    try:
                        payload = json.loads(raw)
                        delta = payload["choices"][0]["delta"].get("content")
                    except (ValueError, KeyError, IndexError, TypeError):
                        continue
                    if isinstance(delta, str) and delta:
                        yield delta
