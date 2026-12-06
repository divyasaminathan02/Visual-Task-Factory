"""Modular VLM provider adapters with strict ground-truth isolation and typed errors."""

from abc import ABC, abstractmethod
import base64
import hashlib
import os
from pathlib import Path
import time
import httpx

from src.core.schemas import (
    ModelProviderConfig,
    ModelResponse,
    ProviderType,
    TokenUsage,
)


class ProviderError(Exception):
    """Base exception for VLM provider failures."""


class PermanentProviderError(ProviderError):
    """Non-retryable error (auth 401/403, missing API key, invalid config/model)."""


class RetryableProviderError(ProviderError):
    """Transient error (timeout, 429 rate limit, 5xx, network failure)."""


class InvalidProviderResponseError(ProviderError):
    """Provider returned malformed JSON or missing message content."""


def _encode_image_b64(image_path: Path) -> str:
    return base64.b64encode(Path(image_path).read_bytes()).decode("ascii")


def _redact_secret(text: str, secret: str | None) -> str:
    if secret and secret in text:
        return text.replace(secret, "***REDACTED***")
    return text


class BaseVLMClient(ABC):
    """Abstract VLM inference interface.

    Strictly isolated from ground truth, metadata, validation reports, and scoring:
    implementations receive ONLY `image_path` and `prompt`.
    """

    def __init__(self, config: ModelProviderConfig) -> None:
        self.config = config

    @abstractmethod
    def predict(self, image_path: Path, prompt: str) -> ModelResponse:
        """Run inference on a single image + prompt."""
        raise NotImplementedError


class MockVLMClient(BaseVLMClient):
    """Deterministic offline mock VLM for testing without API costs."""

    def predict(self, image_path: Path, prompt: str) -> ModelResponse:
        t0 = time.perf_counter()
        if not Path(image_path).exists():
            raise PermanentProviderError(f"Image file not found: {image_path}")

        mode = self.config.mock_mode
        if mode == "always_error":
            raise RetryableProviderError("Simulated transient rate limit (429)")
        if mode == "permanent_error":
            raise PermanentProviderError("Simulated authentication failure (401)")
        if mode == "ambiguous":
            raw = "It is somewhere between 40 and 50."
        elif mode == "constant":
            raw = self.config.mock_constant_response or "safe"
        else:
            # Deterministic pseudo-response derived strictly from image bytes + prompt + seed
            img_digest = hashlib.sha256(Path(image_path).read_bytes()[:4096]).hexdigest()
            seed_val = self.config.seed if self.config.seed is not None else 0
            h = hashlib.sha256(f"{seed_val}:{img_digest}:{prompt}".encode("utf-8")).digest()
            idx = h[0]
            low = prompt.lower()
            if "safety zone" in low:
                raw = ["safe", "caution", "danger"][idx % 3]
            elif "status led" in low:
                raw = ["green", "amber", "red", "off"][idx % 4]
            elif "'true' or 'false'" in low:
                raw = "true" if (idx % 2 == 0) else "false"
            elif "warning indicator" in low:
                raw = ["NONE", "OVERPRESSURE", "OVERPRESSURE, HIGH TEMP"][idx % 3]
            elif "measurement unit" in low:
                raw = ["PSI", "°C", "bar", "kPa", "°F"][idx % 5]
            elif "minor tick intervals" in low:
                raw = str([4, 10][idx % 2])
            elif "highest reading" in low or "positioned" in low:
                raw = "MAIN BOILER PRESSURE"
            else:
                raw = f"{round(10.0 + (idx / 255.0) * 150.0, 2)}"

        latency_ms = round((time.perf_counter() - t0) * 1000.0 + 1.5, 3)
        return ModelResponse(
            raw_text=raw,
            model_name=self.config.model_name,
            provider=ProviderType.MOCK,
            latency_ms=latency_ms,
            token_usage=TokenUsage(prompt_tokens=64, completion_tokens=8, total_tokens=72),
            finish_reason="stop",
        )


class OllamaVLMClient(BaseVLMClient):
    """Adapter for local open-weight VLMs served via Ollama (/api/chat)."""

    def predict(self, image_path: Path, prompt: str) -> ModelResponse:
        base_url = (self.config.base_url or "http://localhost:11434").rstrip("/")
        url = f"{base_url}/api/chat"
        payload = {
            "model": self.config.model_name,
            "stream": False,
            "options": {
                "temperature": self.config.temperature,
                "num_predict": self.config.max_tokens,
            },
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                    "images": [_encode_image_b64(image_path)],
                }
            ],
        }
        if self.config.seed is not None:
            payload["options"]["seed"] = self.config.seed

        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=self.config.timeout_s) as client:
                resp = client.post(url, json=payload)
        except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
            raise RetryableProviderError(f"Ollama transport error: {exc}") from exc

        if resp.status_code in (400, 404):
            raise PermanentProviderError(f"Ollama config/model error ({resp.status_code}): {resp.text[:200]}")
        if resp.status_code == 429 or resp.status_code >= 500:
            raise RetryableProviderError(f"Ollama server error ({resp.status_code})")
        if resp.status_code != 200:
            raise PermanentProviderError(f"Ollama unexpected status ({resp.status_code})")

        try:
            data = resp.json()
            text = data["message"]["content"]
        except Exception as exc:
            raise InvalidProviderResponseError(f"Malformed Ollama response: {exc}") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        pt = data.get("prompt_eval_count")
        ct = data.get("eval_count")
        usage = TokenUsage(
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=(pt + ct) if (pt is not None and ct is not None) else None,
        )
        return ModelResponse(
            raw_text=text,
            model_name=self.config.model_name,
            provider=ProviderType.OLLAMA,
            latency_ms=latency_ms,
            token_usage=usage,
            finish_reason="stop" if data.get("done") else None,
        )


class OpenAICompatibleVLMClient(BaseVLMClient):
    """Adapter for OpenAI-compatible vision endpoints including Google Gemini."""

    GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"

    def predict(self, image_path: Path, prompt: str) -> ModelResponse:
        is_gemini = self.config.provider == ProviderType.GEMINI
        default_env = "GEMINI_API_KEY" if is_gemini else "VLM_API_KEY"
        env_name = self.config.api_key_env or default_env
        api_key = os.environ.get(env_name)
        if not api_key:
            raise PermanentProviderError(
                f"Missing API key environment variable: {env_name}"
            )

        default_url = self.GEMINI_BASE_URL if is_gemini else "https://api.openai.com/v1"
        base_url = (self.config.base_url or default_url).rstrip("/")
        url = f"{base_url}/chat/completions"
        b64 = _encode_image_b64(image_path)
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.config.model_name,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    ],
                }
            ],
        }
        # Gemini's OpenAI-compatible layer does not support the `seed` parameter
        if self.config.seed is not None and not is_gemini and "generativelanguage.googleapis.com" not in base_url:
            payload["seed"] = self.config.seed

        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=self.config.timeout_s) as client:
                resp = client.post(url, headers=headers, json=payload)
        except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
            raise RetryableProviderError(_redact_secret(f"HTTP transport error: {exc}", api_key)) from exc

        if resp.status_code in (401, 403):
            raise PermanentProviderError(f"Authentication failed ({resp.status_code}) for env {env_name}")
        if resp.status_code in (400, 404):
            raise PermanentProviderError(
                _redact_secret(f"Invalid request/model ({resp.status_code}): {resp.text[:200]}", api_key)
            )
        if resp.status_code == 429 or resp.status_code >= 500:
            raise RetryableProviderError(f"Retryable provider status ({resp.status_code})")
        if resp.status_code != 200:
            raise PermanentProviderError(f"Unexpected status ({resp.status_code})")

        try:
            data = resp.json()
            choice = data["choices"][0]
            text = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")
            u = data.get("usage") or {}
        except Exception as exc:
            raise InvalidProviderResponseError(f"Malformed OpenAI-compatible response: {exc}") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        usage = TokenUsage(
            prompt_tokens=u.get("prompt_tokens"),
            completion_tokens=u.get("completion_tokens"),
            total_tokens=u.get("total_tokens"),
        )
        return ModelResponse(
            raw_text=text,
            model_name=self.config.model_name,
            provider=self.config.provider,
            latency_ms=latency_ms,
            token_usage=usage,
            finish_reason=finish_reason,
        )


def create_vlm_client(config: ModelProviderConfig) -> BaseVLMClient:
    """Factory returning the configured VLM client."""
    if config.provider == ProviderType.MOCK:
        return MockVLMClient(config)
    if config.provider == ProviderType.OLLAMA:
        return OllamaVLMClient(config)
    if config.provider in (ProviderType.OPENAI_COMPATIBLE, ProviderType.GEMINI):
        return OpenAICompatibleVLMClient(config)
    raise PermanentProviderError(f"Unsupported provider: {config.provider}")
