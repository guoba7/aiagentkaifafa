"""OpenAI-compatible chat-completions provider backed by httpx.

Works with any third-party LLM exposing an OpenAI-compatible /chat/completions
endpoint by overriding base_url.
"""

from typing import Any

import httpx

from app.services.llm.base import ChatMessage, LLMError, LLMProvider, LLMResponse


class OpenAICompatProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float = 60.0,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    @property
    def _url(self) -> str:
        return f"{self.base_url}/chat/completions"

    async def chat(self, messages: list[ChatMessage], **kwargs: Any) -> LLMResponse:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": kwargs.pop("model", self.model),
            "messages": [m.model_dump() for m in messages],
        }
        payload.update(kwargs)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                resp = await client.post(self._url, headers=headers, json=payload)
                resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise LLMError(
                    f"llm http {exc.response.status_code}: {exc.response.text[:200]}"
                ) from exc
            except httpx.HTTPError as exc:
                raise LLMError(f"llm request failed: {exc}") from exc

        data = resp.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise LLMError(f"unexpected llm response: {str(data)[:200]}") from exc

        return LLMResponse(
            content=content,
            model=data.get("model", self.model),
            usage=data.get("usage"),
            raw=data,
        )
