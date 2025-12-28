"""Guidance document search tool."""

from typing import Any
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type


# FDA Guidance document index - key ICH and FDA guidance documents
# This is a curated index; in production this could be dynamically scraped/updated
GUIDANCE_INDEX = [
    # ICH Quality Guidelines
    {
        "id": "ICH-Q1A",
        "title": "Q1A(R2) Stability Testing of New Drug Substances and Products",
        "type": "ICH",
        "status": "Final",
        "date": "2003-11-01",
        "topics": ["quality", "stability", "drug substance", "drug product"],
        "url": "https://www.fda.gov/media/71707/download",
        "summary": "Guidance on stability testing protocols for new drug substances and products.",
    },
    {
        "id": "ICH-Q2",
        "title": "Q2(R1) Validation of Analytical Procedures",
        "type": "ICH",
        "status": "Final",
        "date": "2005-11-01",
        "topics": ["quality", "analytical", "validation", "methods"],
        "url": "https://www.fda.gov/media/71725/download",
        "summary": "Guidance on validation of analytical procedures for pharmaceuticals.",
    },
    {
        "id": "ICH-Q3A",
        "title": "Q3A(R2) Impurities in New Drug Substances",
        "type": "ICH",
        "status": "Final",
        "date": "2008-06-01",
        "topics": ["quality", "impurities", "drug substance", "chemistry"],
        "url": "https://www.fda.gov/media/71279/download",
        "summary": "Guidance on reporting, identification, and qualification of impurities.",
    },
    # ICH Safety Guidelines
    {
        "id": "ICH-M3",
        "title": "M3(R2) Nonclinical Safety Studies for Human Pharmaceuticals",
        "type": "ICH",
        "status": "Final",
        "date": "2010-01-01",
        "topics": ["nonclinical", "toxicology", "safety", "timing"],
        "url": "https://www.fda.gov/media/71542/download",
        "summary": "Guidance on timing and scope of nonclinical studies to support clinical trials.",
    },
    {
        "id": "ICH-S1",
        "title": "S1A Guideline on the Need for Carcinogenicity Studies",
        "type": "ICH",
        "status": "Final",
        "date": "1996-01-01",
        "topics": ["nonclinical", "carcinogenicity", "toxicology"],
        "url": "https://www.fda.gov/media/72274/download",
        "summary": "Guidance on when carcinogenicity studies are needed.",
    },
    {
        "id": "ICH-S2",
        "title": "S2(R1) Guidance on Genotoxicity Testing",
        "type": "ICH",
        "status": "Final",
        "date": "2012-06-01",
        "topics": ["nonclinical", "genotoxicity", "toxicology", "mutagenicity"],
        "url": "https://www.fda.gov/media/72272/download",
        "summary": "Guidance on genotoxicity testing and data interpretation.",
    },
    {
        "id": "ICH-S5",
        "title": "S5(R3) Detection of Reproductive and Developmental Toxicity",
        "type": "ICH",
        "status": "Final",
        "date": "2020-06-01",
        "topics": ["nonclinical", "reproductive", "developmental", "toxicology"],
        "url": "https://www.fda.gov/media/77677/download",
        "summary": "Guidance on reproductive and developmental toxicity testing.",
    },
    {
        "id": "ICH-S6",
        "title": "S6(R1) Preclinical Safety Evaluation of Biotechnology-Derived Pharmaceuticals",
        "type": "ICH",
        "status": "Final",
        "date": "2012-05-01",
        "topics": ["biologics", "nonclinical", "biotechnology", "preclinical"],
        "url": "https://www.fda.gov/media/85548/download",
        "summary": "Guidance on nonclinical safety evaluation of biologics.",
    },
    {
        "id": "ICH-S7A",
        "title": "S7A Safety Pharmacology Studies",
        "type": "ICH",
        "status": "Final",
        "date": "2001-07-01",
        "topics": ["nonclinical", "safety pharmacology", "cardiovascular", "CNS"],
        "url": "https://www.fda.gov/media/72257/download",
        "summary": "Core battery of safety pharmacology studies for human pharmaceuticals.",
    },
    {
        "id": "ICH-S7B",
        "title": "S7B Nonclinical Evaluation of QT/QTc Interval Prolongation",
        "type": "ICH",
        "status": "Final",
        "date": "2005-10-01",
        "topics": ["nonclinical", "cardiovascular", "QT", "arrhythmia", "hERG"],
        "url": "https://www.fda.gov/media/72267/download",
        "summary": "Nonclinical testing strategy for assessing proarrhythmic potential.",
    },
    {
        "id": "ICH-S9",
        "title": "S9 Nonclinical Evaluation for Anticancer Pharmaceuticals",
        "type": "ICH",
        "status": "Final",
        "date": "2010-03-01",
        "topics": ["oncology", "nonclinical", "anticancer", "toxicology"],
        "url": "https://www.fda.gov/media/72297/download",
        "summary": "Nonclinical development approaches for anticancer drugs.",
    },
    # ICH Efficacy Guidelines
    {
        "id": "ICH-E6",
        "title": "E6(R2) Good Clinical Practice",
        "type": "ICH",
        "status": "Final",
        "date": "2018-03-01",
        "topics": ["clinical", "GCP", "clinical trials", "ethics"],
        "url": "https://www.fda.gov/media/93884/download",
        "summary": "International ethical and scientific quality standard for clinical trials.",
    },
    {
        "id": "ICH-E8",
        "title": "E8(R1) General Considerations for Clinical Studies",
        "type": "ICH",
        "status": "Final",
        "date": "2022-06-01",
        "topics": ["clinical", "clinical trials", "study design"],
        "url": "https://www.fda.gov/media/157915/download",
        "summary": "General principles for design and conduct of clinical studies.",
    },
    {
        "id": "ICH-E9",
        "title": "E9(R1) Statistical Principles for Clinical Trials",
        "type": "ICH",
        "status": "Final",
        "date": "2021-05-01",
        "topics": ["clinical", "statistics", "clinical trials", "estimands"],
        "url": "https://www.fda.gov/media/148173/download",
        "summary": "Statistical principles for design, conduct, analysis of clinical trials.",
    },
    # FDA-specific Guidance
    {
        "id": "FDA-IND",
        "title": "IND Applications for Clinical Investigations",
        "type": "FDA",
        "status": "Final",
        "date": "2015-09-01",
        "topics": ["IND", "clinical", "regulatory", "submission"],
        "url": "https://www.fda.gov/media/77779/download",
        "summary": "Content and format requirements for IND applications.",
    },
    {
        "id": "FDA-MAPP",
        "title": "Manual of Policies and Procedures (MAPP) 6030.4",
        "type": "FDA",
        "status": "Final",
        "date": "2023-01-01",
        "topics": ["review", "NDA", "BLA", "regulatory"],
        "url": "https://www.fda.gov/media/72115/download",
        "summary": "FDA review procedures for NDAs and BLAs.",
    },
    {
        "id": "FDA-505b2",
        "title": "505(b)(2) Applications",
        "type": "FDA",
        "status": "Final",
        "date": "2023-10-01",
        "topics": ["505(b)(2)", "NDA", "regulatory", "approval pathway"],
        "url": "https://www.fda.gov/media/172487/download",
        "summary": "Guidance on 505(b)(2) new drug applications.",
    },
    {
        "id": "FDA-BIOSIMILAR",
        "title": "Scientific Considerations in Demonstrating Biosimilarity",
        "type": "FDA",
        "status": "Final",
        "date": "2015-04-01",
        "topics": ["biosimilar", "biologics", "comparability"],
        "url": "https://www.fda.gov/media/82647/download",
        "summary": "Scientific principles for demonstrating biosimilarity.",
    },
    {
        "id": "FDA-ACCELERATED",
        "title": "Expedited Programs for Serious Conditions",
        "type": "FDA",
        "status": "Final",
        "date": "2014-05-01",
        "topics": ["accelerated approval", "breakthrough", "fast track", "priority review"],
        "url": "https://www.fda.gov/media/86377/download",
        "summary": "FDA expedited development and review programs.",
    },
    {
        "id": "FDA-HEPATOTOX",
        "title": "Drug-Induced Liver Injury: Premarketing Clinical Evaluation",
        "type": "FDA",
        "status": "Final",
        "date": "2009-07-01",
        "topics": ["hepatotoxicity", "liver", "safety", "clinical"],
        "url": "https://www.fda.gov/media/116737/download",
        "summary": "Guidance on evaluating drug-induced liver injury in clinical trials.",
    },
    {
        "id": "FDA-PEDIATRIC",
        "title": "Pediatric Study Plans: Content of and Process for Submitting",
        "type": "FDA",
        "status": "Final",
        "date": "2020-03-01",
        "topics": ["pediatric", "PREA", "clinical", "development"],
        "url": "https://www.fda.gov/media/86340/download",
        "summary": "Requirements for pediatric study plans.",
    },
    # Therapeutic Area Guidance
    {
        "id": "FDA-DIABETES",
        "title": "Type 2 Diabetes Mellitus: Evaluating the Safety of New Drugs",
        "type": "FDA",
        "status": "Final",
        "date": "2020-03-01",
        "topics": ["diabetes", "cardiovascular", "safety", "clinical trials"],
        "url": "https://www.fda.gov/media/135936/download",
        "summary": "Cardiovascular safety evaluation for type 2 diabetes drugs.",
    },
    {
        "id": "FDA-ONCOLOGY-EOP",
        "title": "Clinical Trial Endpoints for Approval of Cancer Drugs",
        "type": "FDA",
        "status": "Final",
        "date": "2018-12-01",
        "topics": ["oncology", "endpoints", "clinical trials", "efficacy"],
        "url": "https://www.fda.gov/media/71195/download",
        "summary": "Acceptable endpoints for cancer drug approval.",
    },
    {
        "id": "FDA-ALZHEIMER",
        "title": "Early Alzheimer's Disease: Developing Drugs for Treatment",
        "type": "FDA",
        "status": "Final",
        "date": "2018-02-01",
        "topics": ["alzheimer", "neurology", "clinical trials", "endpoints"],
        "url": "https://www.fda.gov/media/110903/download",
        "summary": "Clinical trial design for early Alzheimer's disease.",
    },
]


async def search_guidance(
    query: str | None = None,
    topic: str | None = None,
    product_type: str | None = None,
    guidance_type: str | None = None,
    status: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """
    Search FDA and ICH guidance documents.

    Returns URLs to guidance documents - agent can fetch with WebFetch.

    Args:
        query: Free text search
        topic: Topic filter (e.g., "toxicology", "diabetes", "biosimilar")
        product_type: Product type ("drug", "biologic", "device")
        guidance_type: Source ("FDA", "ICH", "both")
        status: Document status ("final", "draft", "both")
        limit: Maximum number of results

    Returns:
        Dictionary with matching guidance documents and URLs
    """
    results = []

    for guidance in GUIDANCE_INDEX:
        score = 0

        # Type filter
        if guidance_type and guidance_type.lower() not in ["both", ""]:
            if guidance["type"].lower() != guidance_type.lower():
                continue

        # Status filter
        if status and status.lower() not in ["both", ""]:
            if guidance["status"].lower() != status.lower():
                continue

        # Query matching
        if query:
            query_lower = query.lower()
            if query_lower in guidance["title"].lower():
                score += 10
            if query_lower in guidance["summary"].lower():
                score += 5
            for t in guidance["topics"]:
                if query_lower in t.lower():
                    score += 3
            if score == 0:
                continue

        # Topic matching
        if topic:
            topic_lower = topic.lower()
            topic_match = False
            for t in guidance["topics"]:
                if topic_lower in t.lower() or t.lower() in topic_lower:
                    topic_match = True
                    score += 5
            if topic_lower in guidance["title"].lower():
                topic_match = True
                score += 3
            if topic_lower in guidance["summary"].lower():
                topic_match = True
                score += 2
            if not topic_match:
                continue

        # Product type matching (rough heuristic)
        if product_type:
            product_lower = product_type.lower()
            if product_lower == "biologic":
                if "biologic" in guidance["topics"] or "biologics" in guidance["topics"] or "biotechnology" in guidance["topics"]:
                    score += 3
                else:
                    continue
            elif product_lower == "drug":
                # Most guidance applies to drugs, don't filter strictly
                score += 1

        # If no filters, include all
        if not query and not topic and not product_type:
            score = 1

        if score > 0:
            results.append({
                "id": guidance["id"],
                "title": guidance["title"],
                "type": guidance["type"],
                "status": guidance["status"],
                "date": guidance["date"],
                "topics": guidance["topics"],
                "url": guidance["url"],
                "summary": guidance["summary"],
                "_score": score,
            })

    # Sort by score descending
    results.sort(key=lambda x: x["_score"], reverse=True)

    # Remove score from output and limit results
    for r in results:
        del r["_score"]

    return {
        "total": len(results),
        "guidances": results[:limit],
    }
