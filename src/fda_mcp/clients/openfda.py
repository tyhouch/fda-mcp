"""OpenFDA API client with retry logic."""

from __future__ import annotations

import os
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type


class OpenFDAClient:
    """Client for the openFDA API."""

    BASE_URL = "https://api.fda.gov"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("OPENFDA_API_KEY")
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                timeout=30.0,
                headers=self._get_headers(),
            )
        return self._client

    def _get_headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    @retry(
        retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError)),
        wait=wait_exponential(multiplier=1, min=1, max=60),
        stop=stop_after_attempt(5),
    )
    async def _request(self, endpoint: str, params: dict[str, Any] | None = None) -> dict:
        """Make a request to the openFDA API with retry logic."""
        client = await self._get_client()
        response = await client.get(endpoint, params=params)
        response.raise_for_status()
        return response.json()

    async def search_drugs(
        self,
        search: str | None = None,
        limit: int = 20,
        skip: int = 0,
    ) -> dict:
        """Search the drugsfda endpoint for approved drugs."""
        params = {"limit": min(limit, 100)}
        if skip > 0:
            params["skip"] = skip
        if search:
            params["search"] = search

        return await self._request("/drug/drugsfda.json", params)

    async def get_drug_label(
        self,
        search: str | None = None,
        limit: int = 1,
    ) -> dict:
        """Get drug label information."""
        params = {"limit": min(limit, 100)}
        if search:
            params["search"] = search

        return await self._request("/drug/label.json", params)

    async def search_adverse_events(
        self,
        search: str | None = None,
        count: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> dict:
        """Search FAERS adverse event reports."""
        params = {"limit": min(limit, 1000)}
        if skip > 0:
            params["skip"] = skip
        if search:
            params["search"] = search
        if count:
            params["count"] = count

        return await self._request("/drug/event.json", params)

    def build_search_query(self, **kwargs) -> str:
        """Build an openFDA search query from keyword arguments."""
        parts = []
        for field, value in kwargs.items():
            if value is not None:
                # Escape special characters and wrap in quotes if needed
                if isinstance(value, str) and " " in value:
                    value = f'"{value}"'
                parts.append(f"{field}:{value}")
        return "+AND+".join(parts) if parts else ""
