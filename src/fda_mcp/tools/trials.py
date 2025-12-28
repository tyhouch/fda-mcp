"""Clinical trials MCP tools (ClinicalTrials.gov)."""

from __future__ import annotations

from typing import Any

from ..clients.clinicaltrials import ClinicalTrialsClient


# Shared client instance
_trials_client: ClinicalTrialsClient | None = None


def get_trials_client() -> ClinicalTrialsClient:
    global _trials_client
    if _trials_client is None:
        _trials_client = ClinicalTrialsClient()
    return _trials_client


async def search_clinical_trials(
    query: str | None = None,
    condition: str | None = None,
    intervention: str | None = None,
    target: str | None = None,
    sponsor: str | None = None,
    phase: str | None = None,
    status: str | None = None,
    results_available: bool | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """
    Search ClinicalTrials.gov for clinical trials.

    Args:
        query: Free text search
        condition: Disease or condition (e.g., "type 2 diabetes")
        intervention: Drug or intervention name (e.g., "semaglutide")
        target: Molecular target (e.g., "GLP-1")
        sponsor: Sponsor organization
        phase: Trial phase ("1", "2", "3", "4", "1/2", "2/3")
        status: Trial status ("recruiting", "completed", "active")
        results_available: Filter to trials with posted results
        limit: Maximum number of results (default 20)

    Returns:
        Dictionary with total count and list of matching trials
    """
    client = get_trials_client()

    # Combine query and target if both provided
    full_query = query
    if target:
        target_query = f'"{target}"'
        full_query = f"{query} AND {target_query}" if query else target_query

    try:
        result = await client.search_studies(
            query=full_query,
            condition=condition,
            intervention=intervention,
            sponsor=sponsor,
            phase=phase,
            status=status,
            has_results=results_available,
            page_size=min(limit, 100),
        )
    except Exception as e:
        return {"error": str(e), "total": 0, "trials": []}

    trials = []
    for study in result.get("studies", []):
        protocol = study.get("protocolSection", {})
        id_module = protocol.get("identificationModule", {})
        status_module = protocol.get("statusModule", {})
        sponsor_module = protocol.get("sponsorCollaboratorsModule", {})
        design_module = protocol.get("designModule", {})
        outcomes_module = protocol.get("outcomesModule", {})
        results_section = study.get("resultsSection")

        # Get primary endpoint
        primary_outcomes = outcomes_module.get("primaryOutcomes", [])
        primary_endpoint = primary_outcomes[0].get("measure", "") if primary_outcomes else ""

        # Get enrollment
        enrollment = design_module.get("enrollmentInfo", {})

        trials.append({
            "nct_id": id_module.get("nctId", ""),
            "title": id_module.get("briefTitle", ""),
            "sponsor": sponsor_module.get("leadSponsor", {}).get("name", ""),
            "phase": ", ".join(design_module.get("phases", [])),
            "status": status_module.get("overallStatus", ""),
            "enrollment": enrollment.get("count", 0),
            "start_date": status_module.get("startDateStruct", {}).get("date", ""),
            "completion_date": status_module.get("primaryCompletionDateStruct", {}).get("date", ""),
            "primary_endpoint": primary_endpoint,
            "has_results": results_section is not None,
        })

    return {
        "total": result.get("totalCount", len(trials)),
        "trials": trials,
    }


async def get_trial_details(nct_id: str) -> dict[str, Any]:
    """
    Get full details for a specific clinical trial.

    Args:
        nct_id: The NCT identifier (e.g., "NCT04123456")

    Returns:
        Dictionary with complete trial protocol information
    """
    if not nct_id:
        return {"error": "nct_id is required"}

    # Normalize NCT ID format
    nct_id = nct_id.upper().strip()
    if not nct_id.startswith("NCT"):
        nct_id = f"NCT{nct_id}"

    client = get_trials_client()

    try:
        study = await client.get_study(nct_id)
    except Exception as e:
        return {"error": str(e)}

    protocol = study.get("protocolSection", {})
    results_section = study.get("resultsSection")

    # Extract modules
    id_module = protocol.get("identificationModule", {})
    status_module = protocol.get("statusModule", {})
    sponsor_module = protocol.get("sponsorCollaboratorsModule", {})
    description_module = protocol.get("descriptionModule", {})
    design_module = protocol.get("designModule", {})
    arms_module = protocol.get("armsInterventionsModule", {})
    outcomes_module = protocol.get("outcomesModule", {})
    eligibility_module = protocol.get("eligibilityModule", {})

    # Build arms list
    arms = []
    for arm in arms_module.get("armGroups", []):
        arms.append({
            "name": arm.get("label", ""),
            "type": arm.get("type", ""),
            "description": arm.get("description", ""),
        })

    # Build endpoints
    primary_endpoints = []
    for outcome in outcomes_module.get("primaryOutcomes", []):
        primary_endpoints.append({
            "measure": outcome.get("measure", ""),
            "time_frame": outcome.get("timeFrame", ""),
            "description": outcome.get("description", ""),
        })

    secondary_endpoints = []
    for outcome in outcomes_module.get("secondaryOutcomes", []):
        secondary_endpoints.append({
            "measure": outcome.get("measure", ""),
            "time_frame": outcome.get("timeFrame", ""),
            "description": outcome.get("description", ""),
        })

    # Build eligibility
    eligibility = {
        "criteria": eligibility_module.get("eligibilityCriteria", ""),
        "gender": eligibility_module.get("sex", ""),
        "min_age": eligibility_module.get("minimumAge", ""),
        "max_age": eligibility_module.get("maximumAge", ""),
        "healthy_volunteers": eligibility_module.get("healthyVolunteers", ""),
    }

    # Build design info
    design_info = design_module.get("designInfo", {})
    design = {
        "allocation": design_info.get("allocation", ""),
        "intervention_model": design_info.get("interventionModel", ""),
        "masking": design_info.get("maskingInfo", {}).get("masking", ""),
        "primary_purpose": design_info.get("primaryPurpose", ""),
    }

    # Get enrollment
    enrollment_info = design_module.get("enrollmentInfo", {})

    # Build results if available
    results = None
    if results_section:
        outcome_measures = results_section.get("outcomeMeasuresModule", {})
        primary_results = outcome_measures.get("outcomeMeasures", [])

        if primary_results:
            first_result = primary_results[0]
            result_arms = []
            for group in first_result.get("groups", []):
                result_arms.append({
                    "arm": group.get("title", ""),
                    "value": "",  # Would need to parse from classes
                })

            results = {
                "primary_outcome": {
                    "measure": first_result.get("title", ""),
                    "arms": result_arms,
                }
            }

    # Build collaborators list
    collaborators = [
        collab.get("name", "")
        for collab in sponsor_module.get("collaborators", [])
    ]

    return {
        "nct_id": id_module.get("nctId", ""),
        "title": id_module.get("briefTitle", ""),
        "official_title": id_module.get("officialTitle", ""),
        "sponsor": sponsor_module.get("leadSponsor", {}).get("name", ""),
        "collaborators": collaborators,
        "status": status_module.get("overallStatus", ""),
        "phase": ", ".join(design_module.get("phases", [])),
        "study_type": design_module.get("studyType", ""),
        "brief_summary": description_module.get("briefSummary", ""),
        "design": design,
        "enrollment": {
            "count": enrollment_info.get("count", 0),
            "type": enrollment_info.get("type", ""),
        },
        "arms": arms,
        "endpoints": {
            "primary": primary_endpoints,
            "secondary": secondary_endpoints,
        },
        "eligibility": eligibility,
        "dates": {
            "start": status_module.get("startDateStruct", {}).get("date", ""),
            "primary_completion": status_module.get("primaryCompletionDateStruct", {}).get("date", ""),
            "completion": status_module.get("completionDateStruct", {}).get("date", ""),
        },
        "results": results,
    }
