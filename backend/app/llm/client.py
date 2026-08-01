import asyncio
from typing import Any

import httpx

from app.core.exceptions import (
    InvalidLLMJsonError,
    InvalidLLMResponseError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from app.llm.parser import parse_structured_output
from app.llm.provider import ResponseModel


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: float = 30,
        max_retries: int = 2,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._client = client

    @property
    def model(self) -> str:
        return self._model

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[ResponseModel],
    ) -> ResponseModel:
        content = await self._request_completion(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
        )
        try:
            return parse_structured_output(content, response_schema)
        except InvalidLLMJsonError:
            repaired_content = await self._request_completion(
                system_prompt=(
                    "Repair the supplied content into valid JSON matching the given schema. "
                    "Return JSON only, without Markdown fences or commentary."
                ),
                user_prompt=content,
                response_schema=response_schema,
            )
            try:
                return parse_structured_output(repaired_content, response_schema)
            except InvalidLLMResponseError as exc:
                raise InvalidLLMResponseError(
                    "The provider returned unusable structured output after one repair."
                ) from exc

    async def _request_completion(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[ResponseModel],
    ) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": response_schema.__name__,
                    "strict": True,
                    "schema": response_schema.model_json_schema(),
                },
            },
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        used_json_object_fallback = False

        for attempt in range(self._max_retries + 1):
            try:
                response = await self._post(payload, headers)
                if response.status_code == 400 and not used_json_object_fallback:
                    payload["response_format"] = {"type": "json_object"}
                    used_json_object_fallback = True
                    response = await self._post(payload, headers)
                if response.status_code == 429 or response.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        "Transient provider failure", request=response.request, response=response
                    )
                if response.is_error:
                    raise LLMUnavailableError("The LLM provider rejected the request.")
                return self._extract_content(response)
            except httpx.TimeoutException as exc:
                if attempt == self._max_retries:
                    raise LLMTimeoutError("The LLM provider timed out.") from exc
            except (httpx.NetworkError, httpx.HTTPStatusError) as exc:
                if attempt == self._max_retries:
                    raise LLMUnavailableError("The LLM provider is unavailable.") from exc
            if attempt < self._max_retries:
                await asyncio.sleep(0.25 * (attempt + 1))

        raise LLMUnavailableError("The LLM provider is unavailable.")

    async def _post(
        self, payload: dict[str, Any], headers: dict[str, str]
    ) -> httpx.Response:
        url = f"{self._base_url}/chat/completions"
        if self._client is not None:
            return await self._client.post(
                url, json=payload, headers=headers, timeout=self._timeout_seconds
            )
        async with httpx.AsyncClient() as client:
            return await client.post(
                url, json=payload, headers=headers, timeout=self._timeout_seconds
            )

    @staticmethod
    def _extract_content(response: httpx.Response) -> str:
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise InvalidLLMResponseError(
                "The provider response does not contain message content."
            ) from exc
        if not isinstance(content, str) or not content.strip():
            raise InvalidLLMResponseError("The provider returned empty message content.")
        return content
