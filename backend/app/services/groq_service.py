"""Reusable Groq LLM client with timeouts, retries, streaming, token usage, and structured JSON validation."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.metrics import metrics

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


@dataclass(slots=True)
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass(slots=True)
class GroqCompletionResult:
    content: str
    model: str
    usage: TokenUsage | None = None


@dataclass(slots=True)
class GroqStructuredResult(Generic[T]):
    data: T
    model: str
    usage: TokenUsage | None = None


@dataclass(slots=True)
class GroqStreamEvent:
    delta: str = ""
    model: str | None = None
    usage: TokenUsage | None = None
    done: bool = False


def _parse_usage(raw_usage: Any) -> TokenUsage | None:
    if not isinstance(raw_usage, dict):
        return None
    try:
        prompt = int(raw_usage.get("prompt_tokens") or 0)
        completion = int(raw_usage.get("completion_tokens") or 0)
        total = int(raw_usage.get("total_tokens") or (prompt + completion))
    except (TypeError, ValueError):
        return None
    if prompt == 0 and completion == 0 and total == 0:
        return None
    usage = TokenUsage(
        prompt_tokens=max(0, prompt),
        completion_tokens=max(0, completion),
        total_tokens=max(0, total),
    )
    metrics.record_groq_usage(
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        total_tokens=usage.total_tokens,
    )
    return usage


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

    def _resolve_model(self, model: str | None) -> str:
        candidate = (model or self.settings.groq_model or "").strip()
        return candidate or "openai/gpt-oss-120b"

    async def chat_completion_with_usage(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 800,
        response_format: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> GroqCompletionResult:
        if not self.configured:
            raise GroqNotConfiguredError("GROQ_API_KEY is not configured.")

        resolved_model = self._resolve_model(model)
        request_timeout = timeout or max(1.0, float(self.settings.groq_timeout_seconds))
        max_retries = max(0, int(self.settings.groq_max_retries))
        payload: dict[str, Any] = {
            "model": resolved_model,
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

            usage = _parse_usage(data.get("usage"))
            response_model = data.get("model") if isinstance(data.get("model"), str) else resolved_model
            return GroqCompletionResult(
                content=content.strip(),
                model=response_model,
                usage=usage,
            )

        raise GroqAPIError("Groq API request failed after retries.") from last_exc

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 800,
        response_format: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> str:
        result = await self.chat_completion_with_usage(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format=response_format,
            timeout=timeout,
        )
        return result.content

    async def structured_completion_with_usage(
        self,
        messages: list[dict[str, str]],
        response_model: type[T],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 900,
        timeout: float | None = None,
    ) -> GroqStructuredResult[T]:
        result = await self.chat_completion_with_usage(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            timeout=timeout,
        )
        try:
            parsed = _extract_json_object(result.content)
        except json.JSONDecodeError as exc:
            raise GroqValidationError("Groq API did not return valid JSON.") from exc

        try:
            validated = response_model.model_validate(parsed)
        except ValidationError as exc:
            raise GroqValidationError("Groq JSON output failed schema validation.") from exc

        return GroqStructuredResult(data=validated, model=result.model, usage=result.usage)

    async def structured_completion(
        self,
        messages: list[dict[str, str]],
        response_model: type[T],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 900,
        timeout: float | None = None,
    ) -> T:
        result = await self.structured_completion_with_usage(
            messages,
            response_model,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        return result.data

    async def stream_chat_completion_events(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 700,
        timeout: float = 60.0,
    ) -> AsyncIterator[GroqStreamEvent]:
        if not self.configured:
            raise GroqNotConfiguredError("GROQ_API_KEY is not configured.")

        resolved_model = self._resolve_model(model)
        max_retries = max(0, int(self.settings.groq_max_retries))
        payload: dict[str, Any] = {
            "model": resolved_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }

        for attempt in range(max_retries + 1):
            emitted_any = False
            latest_usage: TokenUsage | None = None
            response_model: str = resolved_model
            try:
                async with self._client_factory(timeout=timeout) as client:
                    async with client.stream(
                        "POST",
                        self.endpoint,
                        headers=self._headers(),
                        json=payload,
                    ) as response:
                        status_code = getattr(response, "status_code", 200)
                        if status_code == 429:
                            if attempt < max_retries:
                                await asyncio.sleep(_retry_delay(attempt, response))
                                continue
                            raise GroqRateLimitError("Groq API rate limit exceeded.")
                        if status_code in {500, 502, 503, 504} and attempt < max_retries:
                            await asyncio.sleep(_retry_delay(attempt, response))
                            continue
                        if status_code == 400 and "stream_options" in payload:
                            payload.pop("stream_options", None)
                            continue
                        response.raise_for_status()
                        async for line in response.aiter_lines():
                            if not line or not line.startswith("data:"):
                                continue
                            raw = line[5:].strip()
                            if raw == "[DONE]":
                                break
                            try:
                                chunk = json.loads(raw)
                            except ValueError:
                                continue
                            if isinstance(chunk.get("model"), str):
                                response_model = chunk["model"]
                            if chunk.get("usage"):
                                latest_usage = _parse_usage(chunk["usage"])
                            try:
                                choices = chunk.get("choices") or []
                                if choices:
                                    delta = choices[0].get("delta", {}).get("content")
                                    if isinstance(delta, str) and delta:
                                        emitted_any = True
                                        yield GroqStreamEvent(delta=delta, model=response_model)
                            except (AttributeError, KeyError, IndexError, TypeError):
                                continue
                        yield GroqStreamEvent(
                            done=True, model=response_model, usage=latest_usage
                        )
                        return
            except GroqServiceError:
                raise
            except httpx.TimeoutException as exc:
                if not emitted_any and attempt < max_retries:
                    await asyncio.sleep(_retry_delay(attempt))
                    continue
                raise GroqTimeoutError("Groq API streaming request timed out.") from exc
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code if exc.response is not None else 0
                if code == 429 and not emitted_any:
                    if attempt < max_retries:
                        await asyncio.sleep(_retry_delay(attempt, exc.response))
                        continue
                    raise GroqRateLimitError("Groq API rate limit exceeded.") from exc
                if code in {500, 502, 503, 504} and not emitted_any and attempt < max_retries:
                    await asyncio.sleep(_retry_delay(attempt, exc.response))
                    continue
                raise GroqAPIError(f"Groq API streaming returned HTTP {code}.") from exc
            except httpx.HTTPError as exc:
                if not emitted_any and attempt < max_retries:
                    await asyncio.sleep(_retry_delay(attempt))
                    continue
                raise GroqAPIError("Groq API streaming transport failure.") from exc

    async def stream_chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 700,
        timeout: float = 60.0,
    ) -> AsyncIterator[str]:
        async for event in self.stream_chat_completion_events(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        ):
            if event.delta:
                yield event.delta
