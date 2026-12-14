from typing import Any

import httpx
from fastapi import HTTPException


class OpenAICompatibleClient:
    """Client for an OpenAI-compatible model server.

    The app creates one at startup and reuses it for every request, so connections
    to the upstream are pooled instead of reopened. Call aclose() on shutdown.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str | None = None,
        timeout: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers=headers,
            timeout=timeout,
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def chat_completions(self, body: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await self._client.post("/v1/chat/completions", json=body)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(
                status_code=502,
                detail="Model backend is unavailable or returned an invalid response.",
            ) from exc

    async def stream_chat_completions(self, body: dict[str, Any]) -> list[str]:
        try:
            async with self._client.stream("POST", "/v1/chat/completions", json=body) as response:
                response.raise_for_status()
                return [chunk async for chunk in response.aiter_text()]
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail="Model backend is unavailable or returned an invalid streaming response.",
            ) from exc

    async def models(self) -> dict[str, Any]:
        try:
            response = await self._client.get("/v1/models", timeout=10.0)
            response.raise_for_status()
            payload = response.json()
            if payload.get("data") is None:
                payload["data"] = []
            return payload
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(
                status_code=502,
                detail="Model backend is unavailable or returned an invalid model list.",
            ) from exc
