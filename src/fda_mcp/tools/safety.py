"""Safety-related MCP tools (FAERS)."""

from __future__ import annotations

from typing import Any
from collections import defaultdict

from ..clients.openfda import OpenFDAClient


# Shared client instance
_openfda_client: OpenFDAClient | None = None


def get_openfda_client() -> OpenFDAClient:
    global _openfda_client
    if _openfda_client is None:
        _openfda_client = OpenFDAClient()
    return _openfda_client


async def search_adverse_events(
    drug_name: str | None = None,
    drug_class: str | None = None,
    reaction: str | None = None,
    serious: bool | None = None,
    outcome: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """
    Query FDA Adverse Event Reporting System (FAERS).

    Args:
        drug_name: Drug name to search for
        drug_class: Drug class (e.g., "GLP-1 receptor agonist")
        reaction: Specific reaction to search for (e.g., "hepatotoxicity")
        serious: Filter to serious events only
        outcome: Outcome filter ("death", "hospitalization", "life_threatening", etc.)
        date_from: Start date (YYYY-MM-DD format)
        date_to: End date (YYYY-MM-DD format)
        limit: Maximum number of results

    Returns:
        Dictionary with event counts and top reactions
    """
    client = get_openfda_client()

    # Build search query
    search_parts = []

    if drug_name:
        search_parts.append(f'(patient.drug.medicinalproduct:"{drug_name}" OR patient.drug.openfda.brand_name:"{drug_name}" OR patient.drug.openfda.generic_name:"{drug_name}")')

    if drug_class:
        search_parts.append(f'patient.drug.openfda.pharm_class_epc:"{drug_class}"')

    if reaction:
        search_parts.append(f'patient.reaction.reactionmeddrapt:"{reaction}"')

    if serious is True:
        search_parts.append("serious:1")
    elif serious is False:
        search_parts.append("serious:2")

    if outcome:
        outcome_map = {
            "death": "seriousnessdeath:1",
            "hospitalization": "seriousnesshospitalization:1",
            "life_threatening": "seriousnesslifethreatening:1",
            "disability": "seriousnessdisabling:1",
            "congenital_anomaly": "seriousnesscongenitalanomali:1",
            "other": "seriousnessother:1",
        }
        if outcome.lower() in outcome_map:
            search_parts.append(outcome_map[outcome.lower()])

    if date_from or date_to:
        start = date_from.replace("-", "") if date_from else "19000101"
        end = date_to.replace("-", "") if date_to else "20991231"
        search_parts.append(f"receivedate:[{start}+TO+{end}]")

    search_query = "+AND+".join(search_parts) if search_parts else None

    # Get total count and top reactions
    try:
        # First, get top reactions count
        reactions_result = await client.search_adverse_events(
            search=search_query,
            count="patient.reaction.reactionmeddrapt.exact",
            limit=20,
        )

        top_reactions = [
            {"reaction": r["term"], "count": r["count"]}
            for r in reactions_result.get("results", [])
        ]

        # Get serious outcomes breakdown
        outcomes = {}
        outcome_fields = [
            ("death", "seriousnessdeath"),
            ("hospitalization", "seriousnesshospitalization"),
            ("life_threatening", "seriousnesslifethreatening"),
            ("disability", "seriousnessdisabling"),
            ("congenital_anomaly", "seriousnesscongenitalanomali"),
        ]

        for outcome_name, field in outcome_fields:
            try:
                outcome_result = await client.search_adverse_events(
                    search=f"{search_query}+AND+{field}:1" if search_query else f"{field}:1",
                    limit=1,
                )
                outcomes[outcome_name] = outcome_result.get("meta", {}).get("results", {}).get("total", 0)
            except Exception:
                outcomes[outcome_name] = 0

        # Get reports by year
        try:
            year_result = await client.search_adverse_events(
                search=search_query,
                count="receivedate",
                limit=100,
            )
            # Aggregate by year
            reports_by_year = defaultdict(int)
            for r in year_result.get("results", []):
                year = r.get("time", "")[:4]
                if year:
                    reports_by_year[year] += r["count"]
            reports_by_year = dict(sorted(reports_by_year.items(), reverse=True)[:10])
        except Exception:
            reports_by_year = {}

        # Get total count
        total_result = await client.search_adverse_events(search=search_query, limit=1)
        total_reports = total_result.get("meta", {}).get("results", {}).get("total", 0)

    except Exception as e:
        return {"error": str(e), "total_reports": 0}

    return {
        "total_reports": total_reports,
        "query": {
            "drug_name": drug_name,
            "drug_class": drug_class,
            "reaction": reaction,
            "serious": serious,
            "outcome": outcome,
            "date_from": date_from,
            "date_to": date_to,
        },
        "top_reactions": top_reactions,
        "serious_outcomes": outcomes,
        "reports_by_year": reports_by_year,
    }


async def get_safety_signals(
    drug_name: str | None = None,
    drug_class: str | None = None,
    compare_to: str | None = None,
) -> dict[str, Any]:
    """
    Get aggregated safety signal analysis for a drug or class.

    Calculates proportional reporting ratios (PRO) for adverse events,
    which can indicate potential safety signals.

    Args:
        drug_name: Drug name to analyze
        drug_class: Drug class to analyze
        compare_to: Compare to another drug or class

    Returns:
        Dictionary with disproportionality signals and comparisons
    """
    if not drug_name and not drug_class:
        return {"error": "Either drug_name or drug_class must be provided"}

    client = get_openfda_client()

    # Build search for target drug/class
    if drug_name:
        target_search = f'(patient.drug.medicinalproduct:"{drug_name}" OR patient.drug.openfda.brand_name:"{drug_name}" OR patient.drug.openfda.generic_name:"{drug_name}")'
    else:
        target_search = f'patient.drug.openfda.pharm_class_epc:"{drug_class}"'

    try:
        # Get top reactions for target
        target_reactions = await client.search_adverse_events(
            search=target_search,
            count="patient.reaction.reactionmeddrapt.exact",
            limit=50,
        )

        target_total_result = await client.search_adverse_events(search=target_search, limit=1)
        target_total = target_total_result.get("meta", {}).get("results", {}).get("total", 1)

        # Get total FAERS database size (approximate via a broad query)
        all_events_result = await client.search_adverse_events(limit=1)
        database_total = all_events_result.get("meta", {}).get("results", {}).get("total", 1)

        # Calculate PRO for each reaction
        signals = []
        for reaction_data in target_reactions.get("results", [])[:20]:
            reaction = reaction_data["term"]
            reaction_count = reaction_data["count"]

            # Get count of this reaction in entire database
            try:
                all_reaction_result = await client.search_adverse_events(
                    search=f'patient.reaction.reactionmeddrapt:"{reaction}"',
                    limit=1,
                )
                all_reaction_count = all_reaction_result.get("meta", {}).get("results", {}).get("total", 1)
            except Exception:
                continue

            # Calculate PRO (Proportional Reporting Ratio)
            # PRO = (a/b) / (c/d)
            # a = reports with drug AND reaction
            # b = reports with drug
            # c = reports with reaction (without drug)
            # d = all reports (without drug)

            a = reaction_count
            b = target_total
            c = all_reaction_count - a
            d = database_total - b

            if c > 0 and d > 0 and b > 0:
                pro = (a / b) / (c / d)

                # Only include if PRO > 1 (potential signal)
                if pro > 1.0 and a >= 5:  # Minimum 5 cases
                    # Approximate 95% CI using log-normal distribution
                    import math
                    se = math.sqrt(1/a + 1/b + 1/c + 1/d) if a > 0 and b > 0 and c > 0 and d > 0 else 0
                    log_pro = math.log(pro) if pro > 0 else 0
                    ci_low = math.exp(log_pro - 1.96 * se)
                    ci_high = math.exp(log_pro + 1.96 * se)

                    # Determine signal strength
                    if ci_low > 2.0:
                        strength = "strong"
                    elif ci_low > 1.5:
                        strength = "moderate"
                    elif ci_low > 1.0:
                        strength = "weak"
                    else:
                        strength = "possible"

                    signals.append({
                        "reaction": reaction,
                        "count": a,
                        "pro": round(pro, 2),
                        "pro_ci": [round(ci_low, 2), round(ci_high, 2)],
                        "signal_strength": strength,
                    })

        # Sort by PRO descending
        signals.sort(key=lambda x: x["pro"], reverse=True)

        # Compare to another drug if requested
        comparison = None
        if compare_to:
            compare_search = f'(patient.drug.medicinalproduct:"{compare_to}" OR patient.drug.openfda.brand_name:"{compare_to}" OR patient.drug.openfda.generic_name:"{compare_to}")'

            compare_reactions = await client.search_adverse_events(
                search=compare_search,
                count="patient.reaction.reactionmeddrapt.exact",
                limit=20,
            )

            compare_total_result = await client.search_adverse_events(search=compare_search, limit=1)
            compare_total = compare_total_result.get("meta", {}).get("results", {}).get("total", 1)

            comparison = {
                "comparator": compare_to,
                "comparator_total_reports": compare_total,
                "top_reactions": [
                    {"reaction": r["term"], "count": r["count"]}
                    for r in compare_reactions.get("results", [])[:10]
                ],
            }

    except Exception as e:
        return {"error": str(e)}

    return {
        "drug": drug_name or drug_class,
        "total_reports": target_total,
        "disproportionality_signals": signals[:15],  # Top 15 signals
        "class_comparison": comparison,
    }
