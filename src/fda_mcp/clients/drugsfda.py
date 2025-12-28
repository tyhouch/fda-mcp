"""Drugs@FDA URL builder for review documents and labels."""

from __future__ import annotations

from datetime import datetime


class DrugsFDAURLBuilder:
    """Builds URLs for Drugs@FDA documents (reviews, labels, letters)."""

    BASE_URL = "https://www.accessdata.fda.gov/drugsatfda_docs"

    # Review document type suffixes
    REVIEW_TYPES = {
        "medical": "MedR",
        "pharmacology_toxicology": "PharmR",
        "clinical_pharmacology": "ClinPharmR",
        "chemistry": "ChemR",
        "statistical": "StatR",
        "summary": "SumR",
        "risk_assessment": "RiskR",
        "clinical": "ClinR",
        "microbiology": "MicroR",
        "other": "OtherR",
    }

    @classmethod
    def get_label_url(cls, nda_number: str, year: int | str | None = None) -> str:
        """
        Build URL for a drug label PDF.

        Args:
            nda_number: The NDA/BLA number (e.g., "209637")
            year: The year of the label (defaults to current year)

        Returns:
            URL to the label PDF
        """
        if year is None:
            year = datetime.now().year
        return f"{cls.BASE_URL}/label/{year}/{nda_number}lbl.pdf"

    @classmethod
    def get_approval_letter_url(
        cls,
        nda_number: str,
        year: int | str,
        supplement: str = "Orig1s000"
    ) -> str:
        """
        Build URL for an approval letter.

        Args:
            nda_number: The NDA/BLA number
            year: The approval year
            supplement: The supplement identifier (default: Orig1s000 for original)

        Returns:
            URL to the approval letter PDF
        """
        return f"{cls.BASE_URL}/appletter/{year}/{nda_number}{supplement}ltr.pdf"

    @classmethod
    def get_review_url(
        cls,
        nda_number: str,
        year: int | str,
        review_type: str,
        supplement: str = "Orig1s000"
    ) -> str:
        """
        Build URL for a review document.

        Args:
            nda_number: The NDA/BLA number
            year: The approval year
            review_type: Type of review (medical, pharmacology_toxicology, etc.)
            supplement: The supplement identifier

        Returns:
            URL to the review PDF
        """
        suffix = cls.REVIEW_TYPES.get(review_type, "R")
        return f"{cls.BASE_URL}/nda/{year}/{nda_number}{supplement}{suffix}.pdf"

    @classmethod
    def get_all_review_urls(
        cls,
        nda_number: str,
        year: int | str,
        supplement: str = "Orig1s000"
    ) -> list[dict[str, str]]:
        """
        Build URLs for all standard review documents.

        Args:
            nda_number: The NDA/BLA number
            year: The approval year
            supplement: The supplement identifier

        Returns:
            List of dicts with type and url keys
        """
        reviews = []
        for review_type, suffix in cls.REVIEW_TYPES.items():
            reviews.append({
                "type": review_type,
                "url": f"{cls.BASE_URL}/nda/{year}/{nda_number}{supplement}{suffix}.pdf"
            })
        return reviews
