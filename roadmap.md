# FDA MCP Server Roadmap

> Living document - updated as implementation progresses

## Status: MVP Complete

## Completed

- [x] PRD finalized (`plan/prd.md`)
- [x] Project structure (pyproject.toml, src/, tests/)
- [x] openFDA API client with retry logic
- [x] Drugs@FDA URL builder
- [x] ClinicalTrials.gov API client
- [x] `search_approved_drugs` - openFDA drugsfda endpoint
- [x] `get_drug_details` - drug info + review document URLs
- [x] `get_drug_label` - prescribing information from openFDA
- [x] `search_adverse_events` - FAERS query wrapper
- [x] `get_safety_signals` - aggregated disproportionality analysis
- [x] `search_clinical_trials` - ClinicalTrials.gov search
- [x] `get_trial_details` - full protocol details
- [x] `search_guidance` - FDA/ICH guidance search
- [x] Main server.py with all 8 tools registered
- [x] Integration tests (14 passing)

## Backlog

### Deployment
- [ ] Docker configuration
- [ ] FastMCP Cloud deployment
- [ ] CI/CD pipeline

### Polish
- [ ] Additional unit tests for edge cases
- [ ] Rate limit handling improvements
- [ ] Caching layer (optional)

---

## Implementation Log

### 2025-12-27
- Started implementation
- Created project structure
- Implemented all 3 API clients (openFDA, Drugs@FDA URL builder, ClinicalTrials.gov)
- Implemented all 8 tools:
  - Drug tools: search_approved_drugs, get_drug_details, get_drug_label
  - Safety tools: search_adverse_events, get_safety_signals
  - Trials tools: search_clinical_trials, get_trial_details
  - Guidance tool: search_guidance
- Created test suite (14 tests, all passing)
- Server starts successfully via `python -m fda_mcp.server`

---

## Quick Start

```bash
# Install
pip install -e .

# Run server (STDIO mode)
python -m fda_mcp.server

# Run tests
pytest tests/ -v
```

## Tools Summary

| Tool | Status | Description |
|------|--------|-------------|
| `search_approved_drugs` | ✅ | Search FDA-approved drugs |
| `get_drug_details` | ✅ | Get drug details + review doc URLs |
| `get_drug_label` | ✅ | Get prescribing information |
| `search_adverse_events` | ✅ | Query FAERS database |
| `get_safety_signals` | ✅ | Aggregated safety analysis |
| `search_clinical_trials` | ✅ | Search ClinicalTrials.gov |
| `get_trial_details` | ✅ | Get full trial protocol |
| `search_guidance` | ✅ | Search FDA/ICH guidance |

---

## API Notes

### openFDA
- Base URL: `https://api.fda.gov`
- Rate limits: 240/min (no key), 4000/min (with key)
- Key endpoints:
  - `/drug/drugsfda.json` - approved drugs
  - `/drug/label.json` - drug labels
  - `/drug/event.json` - FAERS adverse events

### ClinicalTrials.gov
- API v2: `https://clinicaltrials.gov/api/v2`
- No authentication required
- Returns JSON by default

### Drugs@FDA URLs
- Review docs: `https://www.accessdata.fda.gov/drugsatfda_docs/nda/{year}/{nda}Orig1s000{type}R.pdf`
- Labels: `https://www.accessdata.fda.gov/drugsatfda_docs/label/{year}/{nda}lbl.pdf`
