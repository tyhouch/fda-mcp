"""ClinicalTrials.gov API v2 client."""

from __future__ import annotations

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from typing import Any


class ClinicalTrialsClient:
    """Client for ClinicalTrials.gov API v2."""

    BASE_URL = "https://clinicaltrials.gov/api/v2"

    def __init__(self):
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                timeout=30.0,
                headers={"Accept": "application/json"},
            )
        return self._client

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
        """Make a request to ClinicalTrials.gov API."""
        client = await self._get_client()
        response = await client.get(endpoint, params=params)
        response.raise_for_status()
        return response.json()

    async def search_studies(
        self,
        query: str | None = None,
        condition: str | None = None,
        intervention: str | None = None,
        sponsor: str | None = None,
        phase: str | None = None,
        status: str | None = None,
        has_results: bool | None = None,
        page_size: int = 20,
        page_token: str | None = None,
    ) -> dict:
        """
        Search for clinical trials.

        Args:
            query: Free text search query
            condition: Disease or condition
            intervention: Drug or intervention name
            sponsor: Sponsor organization
            phase: Trial phase (PHASE1, PHASE2, PHASE3, PHASE4)
            status: Trial status (RECRUITING, COMPLETED, ACTIVE_NOT_RECRUITING, etc.)
            has_results: Filter to trials with posted results
            page_size: Number of results per page (max 1000)
            page_token: Token for pagination

        Returns:
            Search results with studies array
        """
        params = {
            "format": "json",
            "pageSize": min(page_size, 1000),
        }

        # Build query filter
        query_parts = []
        if query:
            query_parts.append(query)
        if condition:
            query_parts.append(f"AREA[Condition]{condition}")
        if intervention:
            query_parts.append(f"AREA[InterventionName]{intervention}")
        if sponsor:
            query_parts.append(f"AREA[LeadSponsorName]{sponsor}")

        if query_parts:
            params["query.term"] = " AND ".join(query_parts)

        # Add filters
        if phase:
            # Convert to API format: "1" -> "PHASE1", "1/2" -> "PHASE1, PHASE2"
            phase_map = {"1": "PHASE1", "2": "PHASE2", "3": "PHASE3", "4": "PHASE4"}
            if "/" in phase:
                phases = [phase_map.get(p.strip(), f"PHASE{p.strip()}") for p in phase.split("/")]
                params["filter.overallStatus"] = ",".join(phases)
            else:
                params["query.term"] = params.get("query.term", "") + f" AND AREA[Phase]{phase_map.get(phase, phase)}"

        if status:
            status_map = {
                "recruiting": "RECRUITING",
                "completed": "COMPLETED",
                "active": "ACTIVE_NOT_RECRUITING",
                "not_yet_recruiting": "NOT_YET_RECRUITING",
                "suspended": "SUSPENDED",
                "terminated": "TERMINATED",
                "withdrawn": "WITHDRAWN",
            }
            params["filter.overallStatus"] = status_map.get(status.lower(), status.upper())

        if has_results is not None:
            params["filter.resultsFirstSubmitDate"] = "MIN" if has_results else None

        if page_token:
            params["pageToken"] = page_token

        # Fields to return
        params["fields"] = ",".join([
            "NCTId",
            "BriefTitle",
            "OfficialTitle",
            "LeadSponsorName",
            "Phase",
            "OverallStatus",
            "EnrollmentCount",
            "StartDate",
            "PrimaryCompletionDate",
            "CompletionDate",
            "PrimaryOutcomeMeasure",
            "ResultsFirstSubmitDate",
        ])

        return await self._request("/studies", params)

    async def get_study(self, nct_id: str) -> dict:
        """
        Get full details for a specific study.

        Args:
            nct_id: The NCT identifier (e.g., "NCT04123456")

        Returns:
            Complete study record
        """
        params = {"format": "json"}
        return await self._request(f"/studies/{nct_id}", params)
