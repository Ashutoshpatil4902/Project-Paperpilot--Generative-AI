"""Opt-in loopback Chat Completions provider. No remote fallback or proxy."""

import json
import os

import httpx

from .generation import InvalidOutput


class ProviderUnavailable(Exception):
    pass


class RateLimitError(Exception):
    pass


class AuthenticationError(Exception):
    pass


class LocalChat:
    """Use a trusted local OpenAI-compatible server with JSON output enabled."""

    def __init__(self, model: str, *, port: int = 11434, api_key: str = "",
                 timeout: float = 20, transport=None):
        if not model.strip() or type(port) is not int or not 1 <= port <= 65535 or not timeout > 0:
            raise ValueError("Invalid local model configuration")
        self.model = model
        self._url = f"http://127.0.0.1:{port}/v1/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._timeout = timeout
        self._transport = transport

    @classmethod
    def from_env(cls):
        return cls(os.getenv("LLM_MODEL", ""), port=int(os.getenv("LLM_PORT", "11434")),
                   api_key=os.getenv("LLM_API_KEY", ""),
                   timeout=min(20, float(os.getenv("ANSWER_TIMEOUT_SECONDS", "60")) / 3))

    def complete(self, instruction: str, data: dict) -> dict:
        payload = {
            "model": self.model, "temperature": 0, "max_tokens": 1024,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": instruction},
                         {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
        }
        try:
            with httpx.Client(timeout=self._timeout, trust_env=False, follow_redirects=False,
                              transport=self._transport) as client:
                response = client.post(self._url, headers=self._headers, json=payload)
        except httpx.TimeoutException:
            raise TimeoutError("Local model timed out") from None
        except (httpx.HTTPError, UnicodeError):
            raise ProviderUnavailable() from None
        if response.status_code in (401, 403):
            raise AuthenticationError()
        if response.status_code == 429:
            raise RateLimitError()
        if not response.is_success:
            raise ProviderUnavailable()
        try:
            choice = response.json()["choices"][0]
            if choice.get("finish_reason") != "stop":
                raise InvalidOutput()
            result = json.loads(choice["message"]["content"])
        except (ValueError, TypeError, LookupError, AttributeError):
            raise InvalidOutput() from None
        if not isinstance(result, dict):
            raise InvalidOutput()
        return result
