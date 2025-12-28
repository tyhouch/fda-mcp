"""Drug-related MCP tools."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..clients.openfda import OpenFDAClient
from ..clients.drugsfda import DrugsFDAURLBuilder


# Shared client instance
_openfda_client: OpenFDAClient | None = None


def get_openfda_client() -> OpenFDAClient:
    global _openfda_client
    if _openfda_client is None:
        _openfda_client = OpenFDAClient()
    return _openfda_client


async def search_approved_drugs(
    query: str | None = None,
    target: str | None = None,
    mechanism: str | None = None,
    indication: str | None = None,
    sponsor: str | None = None,
    pathway: str | None = None,
    approval_year: int | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """
    Search for FDA-approved drugs by various criteria.

    Args:
        query: Free text search across all fields
        target: Molecular target (e.g., "GLP-1R", "PD-1", "BTK")
        mechanism: Mechanism of action (e.g., "agonist", "inhibitor")
        indication: Therapeutic indication (e.g., "type 2 diabetes")
        sponsor: Sponsor company name (e.g., "Novo Nordisk")
        pathway: Approval pathway (e.g., "NDA", "BLA", "ANDA")
        approval_year: Filter by approval year
        limit: Maximum number of results (default 20, max 100)

    Returns:
        Dictionary with total count and list of matching drugs
    """
    client = get_openfda_client()

    # Build search query
    search_parts = []

    if query:
        search_parts.append(f'("{query}")')

    if target:
        # Search in pharmacologic class and mechanism fields
        search_parts.append(f'(openfda.pharm_class_epc:"{target}" OR products.active_ingredients.name:"{target}")')

    if mechanism:
        search_parts.append(f'openfda.pharm_class_moa:"{mechanism}"')

    if indication:
        search_parts.append(f'products.marketing_status:"{indication}"')

    if sponsor:
        search_parts.append(f'sponsor_name:"{sponsor}"')

    if pathway:
        search_parts.append(f'application_number:"{pathway}*"')

    if approval_year:
        start = f"{approval_year}-01-01"
        end = f"{approval_year}-12-31"
        search_parts.append(f'submissions.submission_status_date:[{start}+TO+{end}]')

    search_query = "+AND+".join(search_parts) if search_parts else None

    try:
        result = await client.search_drugs(search=search_query, limit=limit)
    except Exception as e:
        return {"error": str(e), "total": 0, "drugs": []}

    drugs = []
    for drug in result.get("results", []):
        # Extract the most relevant submission (usually first approved)
        submissions = drug.get("submissions", [])
        approval_date = None
        for sub in submissions:
            if sub.get("submission_type") == "ORIG" and sub.get("submission_status") == "AP":
                approval_date = sub.get("submission_status_date")
                break

        # Get product info
        products = drug.get("products", [])
        indication_text = ""
        if products:
            indication_text = products[0].get("marketing_status", "")

        # Get OpenFDA metadata
        openfda = drug.get("openfda", {})

        drugs.append({
            "brand_name": openfda.get("brand_name", [""])[0] if openfda.get("brand_name") else "",
            "generic_name": openfda.get("generic_name", [""])[0] if openfda.get("generic_name") else "",
            "nda_number": drug.get("application_number", ""),
            "sponsor": drug.get("sponsor_name", ""),
            "approval_date": approval_date,
            "pathway": drug.get("application_number", "")[:3] if drug.get("application_number") else "",
            "indication": indication_text,
            "has_reviews": True,  # Most approved drugs have review docs
        })

    return {
        "total": result.get("meta", {}).get("results", {}).get("total", len(drugs)),
        "drugs": drugs,
    }


async def get_drug_details(
    nda_number: str | None = None,
    drug_name: str | None = None,
) -> dict[str, Any]:
    """
    Get detailed information about a specific approved drug, including URLs to review documents.

    Args:
        nda_number: The NDA/BLA number (e.g., "209637")
        drug_name: Drug name to search for (e.g., "Ozempic" or "semaglutide")

    Returns:
        Dictionary with drug details and URLs to review documents
    """
    if not nda_number and not drug_name:
        return {"error": "Either nda_number or drug_name must be provided"}

    client = get_openfda_client()

    # Build search query
    if nda_number:
        search = f'application_number:"{nda_number}"'
    else:
        search = f'(openfda.brand_name:"{drug_name}" OR openfda.generic_name:"{drug_name}")'

    try:
        result = await client.search_drugs(search=search, limit=1)
    except Exception as e:
        return {"error": str(e)}

    if not result.get("results"):
        return {"error": f"No drug found for {'NDA ' + nda_number if nda_number else drug_name}"}

    drug = result["results"][0]
    openfda = drug.get("openfda", {})

    # Get NDA number and approval info
    app_number = drug.get("application_number", "")
    nda_num = app_number.replace("NDA", "").replace("BLA", "").replace("ANDA", "").strip()

    # Find original approval date
    submissions = drug.get("submissions", [])
    approval_date = None
    approval_year = None
    for sub in submissions:
        if sub.get("submission_type") == "ORIG" and sub.get("submission_status") == "AP":
            approval_date = sub.get("submission_status_date")
            if approval_date:
                approval_year = approval_date[:4]
            break

    # Build product list
    products = []
    for prod in drug.get("products", []):
        for ingredient in prod.get("active_ingredients", []):
            products.append({
                "strength": ingredient.get("strength", ""),
                "form": prod.get("dosage_form", ""),
                "route": prod.get("route", ""),
            })

    # Get indications (simplified)
    indications = []
    for prod in drug.get("products", []):
        status = prod.get("marketing_status", "")
        if status and status not in indications:
            indications.append(status)

    # Build review document URLs
    review_documents = []
    if approval_year and nda_num:
        for review in DrugsFDAURLBuilder.get_all_review_urls(nda_num, approval_year):
            review_documents.append({
                "type": review["type"],
                "date": approval_date,
                "url": review["url"],
            })

    # Build response
    return {
        "nda_number": app_number,
        "brand_name": openfda.get("brand_name", [""])[0] if openfda.get("brand_name") else "",
        "generic_name": openfda.get("generic_name", [""])[0] if openfda.get("generic_name") else "",
        "sponsor": drug.get("sponsor_name", ""),
        "approval_date": approval_date,
        "pathway": app_number[:3] if app_number else "",
        "products": products[:10],  # Limit to avoid huge responses
        "indications": indications,
        "review_documents": review_documents,
        "label_url": DrugsFDAURLBuilder.get_label_url(nda_num, approval_year) if nda_num else None,
        "approval_letter_url": DrugsFDAURLBuilder.get_approval_letter_url(nda_num, approval_year) if nda_num and approval_year else None,
    }


async def get_drug_label(
    drug_name: str | None = None,
    nda_number: str | None = None,
    section: str | None = None,
) -> dict[str, Any]:
    """
    Get the current prescribing information (package insert) for a drug.

    Args:
        drug_name: Drug name to search for
        nda_number: The NDA/BLA number
        section: Specific section to return (e.g., "warnings", "dosage", "clinical_studies")

    Returns:
        Dictionary with label sections
    """
    if not drug_name and not nda_number:
        return {"error": "Either drug_name or nda_number must be provided"}

    client = get_openfda_client()

    # Build search query
    if nda_number:
        clean_nda = nda_number.replace("NDA", "").replace("BLA", "").replace("ANDA", "").strip()
        search = f'openfda.application_number:"{nda_number}" OR openfda.application_number:"NDA{clean_nda}" OR openfda.application_number:"BLA{clean_nda}"'
    else:
        search = f'(openfda.brand_name:"{drug_name}" OR openfda.generic_name:"{drug_name}")'

    try:
        result = await client.get_drug_label(search=search, limit=1)
    except Exception as e:
        return {"error": str(e)}

    if not result.get("results"):
        return {"error": f"No label found for {'NDA ' + nda_number if nda_number else drug_name}"}

    label = result["results"][0]
    openfda = label.get("openfda", {})

    # Map section names to API field names
    section_map = {
        "indications": "indications_and_usage",
        "dosage": "dosage_and_administration",
        "warnings": "warnings_and_precautions",
        "adverse_reactions": "adverse_reactions",
        "drug_interactions": "drug_interactions",
        "clinical_pharmacology": "clinical_pharmacology",
        "toxicology": "nonclinical_toxicology",
        "clinical_studies": "clinical_studies",
        "contraindications": "contraindications",
        "mechanism": "mechanism_of_action",
        "pharmacokinetics": "clinical_pharmacology",
        "storage": "storage_and_handling",
        "how_supplied": "how_supplied",
        "boxed_warning": "boxed_warning",
    }

    # Build sections dict
    sections = {}
    section_fields = [
        "indications_and_usage",
        "dosage_and_administration",
        "warnings_and_precautions",
        "boxed_warning",
        "contraindications",
        "adverse_reactions",
        "drug_interactions",
        "clinical_pharmacology",
        "mechanism_of_action",
        "nonclinical_toxicology",
        "clinical_studies",
        "how_supplied",
        "storage_and_handling",
    ]

    for field in section_fields:
        if field in label:
            content = label[field]
            if isinstance(content, list):
                content = "\n\n".join(content)
            sections[field] = content

    # If a specific section was requested, filter to just that
    if section:
        api_field = section_map.get(section.lower(), section)
        if api_field in sections:
            sections = {api_field: sections[api_field]}
        else:
            available = list(sections.keys())
            return {"error": f"Section '{section}' not found. Available: {available}"}

    return {
        "drug_name": openfda.get("brand_name", [""])[0] if openfda.get("brand_name") else "",
        "generic_name": openfda.get("generic_name", [""])[0] if openfda.get("generic_name") else "",
        "nda_number": openfda.get("application_number", [""])[0] if openfda.get("application_number") else "",
        "effective_date": label.get("effective_time", ""),
        "sections": sections,
    }
