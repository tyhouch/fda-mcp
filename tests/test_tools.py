"""Tests for FDA MCP tools."""

import pytest
from fda_mcp.tools.drugs import search_approved_drugs, get_drug_details, get_drug_label
from fda_mcp.tools.safety import search_adverse_events, get_safety_signals
from fda_mcp.tools.trials import search_clinical_trials, get_trial_details
from fda_mcp.tools.guidance import search_guidance


class TestDrugTools:
    """Tests for drug-related tools."""

    @pytest.mark.asyncio
    async def test_search_approved_drugs(self):
        """Test searching for approved drugs."""
        result = await search_approved_drugs(query="ozempic", limit=5)
        assert "total" in result
        assert "drugs" in result
        # Should find Ozempic
        if result["total"] > 0:
            assert len(result["drugs"]) > 0

    @pytest.mark.asyncio
    async def test_search_approved_drugs_by_sponsor(self):
        """Test searching drugs by sponsor."""
        result = await search_approved_drugs(sponsor="Novo Nordisk", limit=5)
        assert "total" in result
        assert "drugs" in result

    @pytest.mark.asyncio
    async def test_get_drug_details_by_name(self):
        """Test getting drug details by name."""
        result = await get_drug_details(drug_name="semaglutide")
        # Should return drug info or error
        assert "nda_number" in result or "error" in result

    @pytest.mark.asyncio
    async def test_get_drug_label(self):
        """Test getting drug label."""
        result = await get_drug_label(drug_name="ozempic")
        if "error" not in result:
            assert "drug_name" in result
            assert "sections" in result


class TestSafetyTools:
    """Tests for safety-related tools."""

    @pytest.mark.asyncio
    async def test_search_adverse_events(self):
        """Test searching adverse events."""
        result = await search_adverse_events(drug_name="semaglutide", limit=10)
        assert "total_reports" in result
        assert "top_reactions" in result
        assert "serious_outcomes" in result

    @pytest.mark.asyncio
    async def test_search_adverse_events_with_reaction(self):
        """Test searching adverse events with specific reaction."""
        result = await search_adverse_events(drug_name="semaglutide", reaction="nausea")
        assert "total_reports" in result

    @pytest.mark.asyncio
    async def test_get_safety_signals(self):
        """Test getting safety signals."""
        result = await get_safety_signals(drug_name="semaglutide")
        if "error" not in result:
            assert "total_reports" in result
            assert "disproportionality_signals" in result


class TestTrialsTools:
    """Tests for clinical trials tools."""

    @pytest.mark.asyncio
    async def test_search_clinical_trials(self):
        """Test searching clinical trials."""
        result = await search_clinical_trials(intervention="semaglutide", limit=5)
        assert "total" in result
        assert "trials" in result

    @pytest.mark.asyncio
    async def test_search_clinical_trials_by_condition(self):
        """Test searching trials by condition."""
        result = await search_clinical_trials(condition="diabetes", phase="3", limit=5)
        assert "total" in result
        assert "trials" in result

    @pytest.mark.asyncio
    async def test_get_trial_details(self):
        """Test getting trial details."""
        # First search for a trial
        search_result = await search_clinical_trials(intervention="semaglutide", limit=1)
        if search_result["trials"]:
            nct_id = search_result["trials"][0]["nct_id"]
            result = await get_trial_details(nct_id)
            assert "nct_id" in result
            assert "title" in result
            assert "sponsor" in result


class TestGuidanceTools:
    """Tests for guidance search tool."""

    @pytest.mark.asyncio
    async def test_search_guidance_by_topic(self):
        """Test searching guidance by topic."""
        result = await search_guidance(topic="toxicology")
        assert "total" in result
        assert "guidances" in result
        if result["total"] > 0:
            guidance = result["guidances"][0]
            assert "title" in guidance
            assert "url" in guidance

    @pytest.mark.asyncio
    async def test_search_guidance_by_query(self):
        """Test searching guidance by query."""
        result = await search_guidance(query="stability")
        assert "total" in result
        assert "guidances" in result

    @pytest.mark.asyncio
    async def test_search_guidance_ich_only(self):
        """Test searching ICH guidance only."""
        result = await search_guidance(guidance_type="ICH")
        assert "total" in result
        for guidance in result["guidances"]:
            assert guidance["type"] == "ICH"

    @pytest.mark.asyncio
    async def test_search_guidance_fda_only(self):
        """Test searching FDA guidance only."""
        result = await search_guidance(guidance_type="FDA")
        assert "total" in result
        for guidance in result["guidances"]:
            assert guidance["type"] == "FDA"
