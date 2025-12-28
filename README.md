# FDA MCP Server

MCP server for FDA regulatory data - drug development intelligence.

## Tools

- `search_approved_drugs` - Search FDA-approved drugs
- `get_drug_details` - Get drug details with review document URLs
- `get_drug_label` - Get prescribing information
- `search_adverse_events` - Query FAERS database
- `get_safety_signals` - Get aggregated safety signals
- `search_clinical_trials` - Search ClinicalTrials.gov
- `get_trial_details` - Get full trial protocol
- `search_guidance` - Search FDA/ICH guidance documents

## Installation

```bash
pip install -e .
```

## Usage

```bash
python -m fda_mcp.server
```
