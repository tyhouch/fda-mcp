# FDA MCP Server Spec

## Overview

A single hosted MCP server providing **search and lookup** for public FDA data sources, focused on drug development and regulatory intelligence. Returns structured metadata and URLs — the agent fetches actual documents using its native tools (WebFetch, Bash, etc.).

```
┌─────────────────────────────────────────────────────────────────┐
│  MCP SERVER: fda                                                │
│  URL: https://fda.fastmcp.app/mcp (or self-hosted)              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  DESIGN PRINCIPLES:                                             │
│  • Returns URLs + metadata, NOT document content                │
│  • Agent uses WebFetch/Bash to get actual documents             │
│  • Focused on drug development, not post-market                 │
│  • Regulatory intelligence, not pharmacy/supply chain           │
│                                                                 │
│  8 tools:                                                       │
│                                                                 │
│  APPROVED DRUGS (openFDA + Drugs@FDA)                           │
│  ├── search_approved_drugs     # Find approved drugs            │
│  ├── get_drug_details          # Approval info + review URLs  ★ │
│  └── get_drug_label            # Prescribing information        │
│                                                                 │
│  SAFETY (FAERS)                                                 │
│  ├── search_adverse_events     # Query FAERS database           │
│  └── get_safety_signals        # Aggregated analysis          ★ │
│                                                                 │
│  CLINICAL TRIALS (ClinicalTrials.gov)                         ★ │
│  ├── search_clinical_trials    # Find trials                    │
│  └── get_trial_details         # Protocol, endpoints, criteria  │
│                                                                 │
│  GUIDANCE (FDA/ICH)                                           ★ │
│  └── search_guidance           # Find guidance + URLs           │
│                                                                 │
│  ★ = Not in existing FDA MCP servers                            │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## What We're NOT Building

Existing FDA MCP servers already cover these. We're focused on regulatory intelligence for drug development, not:

| Skipped Tool | Why |
|--------------|-----|
| `search_drug_ndc` | Pharmacy/dispensing, not development |
| `search_drug_recalls` | Post-market surveillance |
| `search_drug_shortages` | Supply chain, not development |
| `search_device_*` | Add later if customers do combination products |

## Key Design Decision: URLs, Not Content

The MCP server returns **URLs to documents**, not the documents themselves. The agent then fetches what it needs.

```
User: "How did FDA evaluate hepatotoxicity in semaglutide?"
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  Agent calls: mcp__fda__get_drug_details("semaglutide")         │
│                                                                 │
│  Returns:                                                       │
│  {                                                              │
│    "nda_number": "209637",                                      │
│    "review_documents": [                                        │
│      {                                                          │
│        "type": "pharmacology_toxicology",                       │
│        "url": "https://www.accessdata.fda.gov/.../209637..."    │
│      }                                                          │
│    ]                                                            │
│  }                                                              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  Agent calls: WebFetch(url) or Bash("curl ...")                 │
│                                                                 │
│  → Fetches the actual PDF                                       │
│  → Reads/parses it                                              │
│  → Answers the question                                         │
└─────────────────────────────────────────────────────────────────┘
```

**Why this is better:**
1. MCP server stays lightweight (no PDF parsing infrastructure)
2. Agent can decide what to fetch (don't waste tokens on irrelevant docs)
3. Agent can cache/process documents however it wants
4. No large payloads over MCP protocol
5. Simpler to build and maintain

---

## Tool Specifications

### 1. Approved Drugs

#### `search_approved_drugs`

Search for FDA-approved drugs by various criteria.

```python
@mcp.tool
def search_approved_drugs(
    query: str = None,           # Free text search
    target: str = None,          # e.g., "GLP-1R", "PD-1", "BTK"
    mechanism: str = None,       # e.g., "agonist", "inhibitor"
    indication: str = None,      # e.g., "type 2 diabetes"
    sponsor: str = None,         # e.g., "Novo Nordisk"
    pathway: str = None,         # e.g., "505(b)(2)", "BLA"
    approval_year: int = None,   # Filter by year
    limit: int = 20
) -> dict:
    """
    Returns:
    {
        "total": 45,
        "drugs": [
            {
                "brand_name": "Ozempic",
                "generic_name": "semaglutide",
                "nda_number": "209637",
                "sponsor": "Novo Nordisk",
                "approval_date": "2017-12-05",
                "pathway": "NDA",
                "indication": "Type 2 diabetes mellitus",
                "has_reviews": true
            },
            ...
        ]
    }
    """
```

**Data source:** openFDA `/drug/drugsfda.json`

---

#### `get_drug_details`

Get detailed information about a specific approved drug, including URLs to all review documents.

```python
@mcp.tool
def get_drug_details(
    nda_number: str = None,      # e.g., "209637"
    drug_name: str = None        # e.g., "Ozempic" or "semaglutide"
) -> dict:
    """
    Returns:
    {
        "nda_number": "209637",
        "brand_name": "Ozempic",
        "generic_name": "semaglutide",
        "sponsor": "Novo Nordisk Inc",
        "approval_date": "2017-12-05",
        "pathway": "NDA",
        "products": [
            {"strength": "0.5 mg/0.5 mL", "form": "injection", "route": "subcutaneous"},
            {"strength": "1 mg/0.5 mL", "form": "injection", "route": "subcutaneous"}
        ],
        "indications": ["Type 2 diabetes mellitus", "Cardiovascular risk reduction"],
        
        # URLs to review documents - agent fetches these with WebFetch
        "review_documents": [
            {
                "type": "medical",
                "date": "2017-12-05",
                "url": "https://www.accessdata.fda.gov/drugsatfda_docs/nda/2017/209637Orig1s000MedR.pdf"
            },
            {
                "type": "pharmacology_toxicology",
                "date": "2017-12-05",
                "url": "https://www.accessdata.fda.gov/drugsatfda_docs/nda/2017/209637Orig1s000PharmR.pdf"
            },
            {
                "type": "clinical_pharmacology",
                "date": "2017-12-05",
                "url": "https://www.accessdata.fda.gov/drugsatfda_docs/nda/2017/209637Orig1s000ClinPharmR.pdf"
            },
            {
                "type": "chemistry",
                "date": "2017-12-05",
                "url": "https://www.accessdata.fda.gov/drugsatfda_docs/nda/2017/209637Orig1s000ChemR.pdf"
            },
            {
                "type": "statistical",
                "date": "2017-12-05",
                "url": "https://www.accessdata.fda.gov/drugsatfda_docs/nda/2017/209637Orig1s000StatR.pdf"
            },
            {
                "type": "summary",
                "date": "2017-12-05",
                "url": "https://www.accessdata.fda.gov/drugsatfda_docs/nda/2017/209637Orig1s000SumR.pdf"
            }
        ],
        "label_url": "https://www.accessdata.fda.gov/drugsatfda_docs/label/2017/209637lbl.pdf",
        "approval_letter_url": "https://www.accessdata.fda.gov/drugsatfda_docs/appletter/2017/209637Orig1s000ltr.pdf"
    }
    """
```

**Data source:** openFDA `/drug/drugsfda.json` + Drugs@FDA URL patterns

**Note:** The agent can then call `WebFetch(url)` on whichever review document is relevant to the user's question.

---

#### `get_drug_label`

Get the current prescribing information (package insert). This one returns actual content since labels are structured text in openFDA.

```python
@mcp.tool
def get_drug_label(
    drug_name: str = None,
    nda_number: str = None,
    section: str = None          # e.g., "warnings", "dosage", "clinical_studies"
) -> dict:
    """
    Returns:
    {
        "drug_name": "Ozempic",
        "nda_number": "209637",
        "effective_date": "2024-03-15",
        "sections": {
            "indications_and_usage": "...",
            "dosage_and_administration": "...",
            "warnings_and_precautions": "...",
            "adverse_reactions": "...",
            "drug_interactions": "...",
            "clinical_pharmacology": "...",
            "nonclinical_toxicology": "...",
            "clinical_studies": "..."
        }
    }
    """
```

**Data source:** openFDA `/drug/label.json`

---

### 2. Safety Data (FAERS)

#### `search_adverse_events`

Query FDA Adverse Event Reporting System.

```python
@mcp.tool
def search_adverse_events(
    drug_name: str = None,
    drug_class: str = None,      # e.g., "GLP-1 receptor agonist"
    reaction: str = None,        # e.g., "hepatotoxicity"
    serious: bool = None,        # Filter to serious events only
    outcome: str = None,         # "death", "hospitalization", etc.
    date_from: str = None,       # "2020-01-01"
    date_to: str = None,
    limit: int = 100
) -> dict:
    """
    Returns:
    {
        "total_reports": 15234,
        "query": {...},
        "top_reactions": [
            {"reaction": "nausea", "count": 3420},
            {"reaction": "vomiting", "count": 2105},
            {"reaction": "diarrhoea", "count": 1876}
        ],
        "serious_outcomes": {
            "death": 45,
            "hospitalization": 892,
            "life_threatening": 234
        },
        "reports_by_year": {
            "2020": 2340,
            "2021": 4521,
            "2022": 5234,
            "2023": 3139
        }
    }
    """
```

**Data source:** openFDA `/drug/event.json`

---

#### `get_safety_signals`

Get aggregated safety signal analysis for a drug or class.

```python
@mcp.tool
def get_safety_signals(
    drug_name: str = None,
    drug_class: str = None,
    compare_to: str = None       # Compare to another drug/class
) -> dict:
    """
    Returns:
    {
        "drug": "semaglutide",
        "total_reports": 15234,
        "disproportionality_signals": [
            {
                "reaction": "pancreatitis",
                "count": 234,
                "pro": 2.3,                    # Proportional reporting ratio
                "pro_ci": [1.8, 2.9],
                "signal_strength": "moderate"
            }
        ],
        "class_comparison": {                   # If compare_to provided
            "reaction": "pancreatitis",
            "this_drug": 234,
            "comparator": 189,
            "class_average": 210
        }
    }
    """
```

**Data source:** openFDA `/drug/event.json` with aggregation

---

### 3. Clinical Trials

#### `search_clinical_trials`

Search ClinicalTrials.gov.

```python
@mcp.tool
def search_clinical_trials(
    query: str = None,           # Free text
    condition: str = None,       # e.g., "type 2 diabetes"
    intervention: str = None,    # e.g., "semaglutide"
    target: str = None,          # e.g., "GLP-1"
    sponsor: str = None,
    phase: str = None,           # "1", "2", "3", "4", "1/2", "2/3"
    status: str = None,          # "recruiting", "completed", "active"
    results_available: bool = None,
    limit: int = 20
) -> dict:
    """
    Returns:
    {
        "total": 342,
        "trials": [
            {
                "nct_id": "NCT04123456",
                "title": "A Phase 2 Study of XYZ in Type 2 Diabetes",
                "sponsor": "Novo Nordisk",
                "phase": "Phase 2",
                "status": "Completed",
                "enrollment": 450,
                "start_date": "2021-03-01",
                "completion_date": "2023-06-15",
                "primary_endpoint": "Change in HbA1c from baseline",
                "has_results": true
            }
        ]
    }
    """
```

**Data source:** ClinicalTrials.gov API v2

---

#### `get_trial_details`

Get full details for a specific trial.

```python
@mcp.tool
def get_trial_details(
    nct_id: str                  # e.g., "NCT04123456"
) -> dict:
    """
    Returns:
    {
        "nct_id": "NCT04123456",
        "title": "...",
        "official_title": "...",
        "sponsor": "...",
        "collaborators": [...],
        "status": "Completed",
        "phase": "Phase 2",
        "study_type": "Interventional",
        "design": {
            "allocation": "Randomized",
            "intervention_model": "Parallel Assignment",
            "masking": "Double (Participant, Investigator)",
            "primary_purpose": "Treatment"
        },
        "enrollment": {
            "count": 450,
            "type": "Actual"
        },
        "arms": [
            {
                "name": "Semaglutide 0.5mg",
                "type": "Experimental",
                "description": "..."
            },
            {
                "name": "Placebo",
                "type": "Placebo Comparator",
                "description": "..."
            }
        ],
        "endpoints": {
            "primary": [
                {
                    "measure": "Change in HbA1c",
                    "time_frame": "Week 26",
                    "description": "..."
                }
            ],
            "secondary": [...]
        },
        "eligibility": {
            "criteria": "Inclusion:\n- Age 18-75\n- HbA1c 7.0-10.0%\n...",
            "gender": "All",
            "min_age": "18 Years",
            "max_age": "75 Years"
        },
        "results": {                         # If available
            "primary_outcome": {
                "measure": "Change in HbA1c",
                "arms": [
                    {"arm": "Semaglutide 0.5mg", "value": "-1.2%", "ci": "..."},
                    {"arm": "Placebo", "value": "-0.3%", "ci": "..."}
                ],
                "p_value": "<0.001"
            }
        }
    }
    """
```

**Data source:** ClinicalTrials.gov API v2

---

### 4. Guidance Documents

#### `search_guidance`

Search FDA and ICH guidance documents. Returns URLs — agent fetches if needed.

```python
@mcp.tool
def search_guidance(
    query: str = None,           # Free text search
    topic: str = None,           # e.g., "toxicology", "diabetes", "biosimilar"
    product_type: str = None,    # "drug", "biologic", "device"
    guidance_type: str = None,   # "FDA", "ICH", "both"
    status: str = None,          # "final", "draft", "both"
    limit: int = 20
) -> dict:
    """
    Returns:
    {
        "total": 23,
        "guidances": [
            {
                "id": "UCM074951",
                "title": "M3(R2) Nonclinical Safety Studies for Human Pharmaceuticals",
                "type": "ICH",
                "status": "Final",
                "date": "2010-01-01",
                "topics": ["nonclinical", "toxicology", "safety"],
                "url": "https://www.fda.gov/media/71542/download",
                "summary": "Guidance on timing and scope of nonclinical studies to support clinical trials and marketing."
            },
            {
                "id": "UCM070561",
                "title": "S6(R1) Preclinical Safety Evaluation of Biotechnology-Derived Pharmaceuticals",
                "type": "ICH",
                "status": "Final", 
                "date": "2012-05-01",
                "topics": ["biologics", "nonclinical", "biotechnology"],
                "url": "https://www.fda.gov/media/85548/download",
                "summary": "Guidance on nonclinical safety evaluation of biologics."
            }
        ]
    }
    """
```

**Data source:** Pre-indexed guidance database (FDA website scrape) or FDA guidance search

**Note:** Agent can call `WebFetch(url)` on any guidance document it needs to read in detail.

---

## Implementation

### File Structure

```
fda-mcp/
├── pyproject.toml
├── requirements.txt
├── README.md
├── src/
│   └── fda_mcp/
│       ├── __init__.py
│       ├── server.py              # Main FastMCP server
│       ├── tools/
│       │   ├── __init__.py
│       │   ├── drugs.py           # search_approved_drugs, get_drug_details, get_drug_label
│       │   ├── safety.py          # search_adverse_events, get_safety_signals
│       │   ├── trials.py          # search_clinical_trials, get_trial_details
│       │   └── guidance.py        # search_guidance
│       └── clients/
│           ├── __init__.py
│           ├── openfda.py         # openFDA API client
│           ├── drugsfda.py        # Drugs@FDA URL builder
│           └── clinicaltrials.py  # ClinicalTrials.gov client
└── tests/
    └── ...
```

**Note:** No PDF parsing needed! We just return URLs — the agent fetches documents with its native tools.

### Main Server (`server.py`)

```python
from fastmcp import FastMCP

mcp = FastMCP(
    "fda",
    description="Search FDA regulatory data for drug development: approved drugs, safety reports, clinical trials, and guidance. Returns URLs to documents."
)

# Import and register tools
from .tools.drugs import (
    search_approved_drugs,
    get_drug_details,
    get_drug_label
)
from .tools.safety import (
    search_adverse_events,
    get_safety_signals
)
from .tools.trials import (
    search_clinical_trials,
    get_trial_details
)
from .tools.guidance import (
    search_guidance
)

# Register all 8 tools
mcp.tool(search_approved_drugs)
mcp.tool(get_drug_details)          # ★ Includes review doc URLs
mcp.tool(get_drug_label)
mcp.tool(search_adverse_events)
mcp.tool(get_safety_signals)        # ★ Aggregated analysis
mcp.tool(search_clinical_trials)    # ★ ClinicalTrials.gov
mcp.tool(get_trial_details)         # ★ ClinicalTrials.gov
mcp.tool(search_guidance)           # ★ FDA/ICH guidance
```

### Dependencies (`requirements.txt`)

```
fastmcp>=2.0.0
httpx>=0.25.0           # Async HTTP client
tenacity>=8.2.0         # Retry logic
pydantic>=2.0.0         # Data validation
```

**That's it.** No PDF parsing libraries needed — the server just queries APIs and builds URLs.

---

## Deployment Options

### Option 1: FastMCP Cloud (Easiest)

```bash
# Just push to GitHub, configure on fastmcp.cloud
# URL: https://fda.fastmcp.app/mcp
```

**Pros:**
- Zero infrastructure management
- Auto-deploys on push
- Free during beta

**Cons:**
- Less control over caching/performance
- Dependent on FastMCP Cloud availability

### Option 2: Self-Hosted (More Control)

```bash
# Deploy as a standard Python service
uvicorn fda_mcp.server:mcp.app --host 0.0.0.0 --port 8000
```

**Options:**
- Railway, Render, Fly.io
- AWS Lambda + API Gateway
- Google Cloud Run
- Your own VPS

### Option 3: Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src/ ./src/
CMD ["uvicorn", "fda_mcp.server:mcp.app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Caching Strategy

The server is mostly stateless — it just queries APIs and returns results. Minimal caching needed:

- **openFDA responses:** Cache for 24 hours (data updates weekly)
- **Drugs@FDA URL lookups:** Cache for 7 days (rarely changes)
- **ClinicalTrials.gov:** Cache for 1 hour (updates daily)

Can use simple in-memory caching or let FastMCP Cloud handle it.

---

## Rate Limiting

openFDA limits: 240/min without key, 4000/min with key.

```python
from tenacity import retry, wait_exponential, stop_after_attempt

@retry(
    wait=wait_exponential(multiplier=1, min=1, max=60),
    stop=stop_after_attempt(5)
)
async def call_openfda(endpoint: str, params: dict):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"https://api.fda.gov/{endpoint}",
            params=params,
            headers={"Authorization": f"Bearer {OPENFDA_API_KEY}"} if OPENFDA_API_KEY else {}
        )
        response.raise_for_status()
        return response.json()
```

---

## Usage Examples

Once deployed, anyone can use it:

### In Claude Code / Claude Desktop

```json
{
  "mcpServers": {
    "fda": {
      "url": "https://fda.fastmcp.app/mcp"
    }
  }
}
```

### Example Agent Workflow

```
User: "How did FDA evaluate hepatotoxicity in semaglutide?"

Agent:
1. Calls mcp__fda__get_drug_details(drug_name="semaglutide")
   → Gets NDA 209637 + URLs to all review documents

2. Identifies pharmacology_toxicology review URL
   → https://www.accessdata.fda.gov/drugsatfda_docs/nda/2017/209637Orig1s000PharmR.pdf

3. Calls WebFetch(url) or Bash("curl -o review.pdf <url>")
   → Fetches the actual PDF

4. Reads and analyzes the document
   → Finds hepatotoxicity discussion in Section 4.2

5. Returns answer with citation
   → "In the pharm/tox review (p. 45), FDA noted elevated ALT in 
      the 26-week rat study at doses >1mg/kg..."
```

### In Claude Agent SDK

```python
from claude_agent_sdk import query, ClaudeAgentOptions

options = ClaudeAgentOptions(
    mcp_servers={
        "fda": {"url": "https://fda.fastmcp.app/mcp"}
    },
    allowed_tools=[
        "mcp__fda__*",
        "WebFetch",      # To fetch document URLs
        "Read", "Bash"   # To process fetched docs
    ]
)

async for msg in query(
    prompt="What GLP-1 drugs are approved for diabetes? Get the pharm/tox review for the most recent one.",
    options=options
):
    print(msg)
```

---

## MVP Scope

### Phase 1: Core Drug Tools (Week 1)
- [ ] `search_approved_drugs` (openFDA wrapper)
- [ ] `get_drug_details` (openFDA + Drugs@FDA URL builder) ★
- [ ] `get_drug_label` (openFDA wrapper)
- [ ] `search_adverse_events` (openFDA FAERS wrapper)
- [ ] Deploy to FastMCP Cloud

### Phase 2: Differentiators (Week 2)
- [ ] `get_safety_signals` (FAERS aggregation) ★
- [ ] `search_clinical_trials` (ClinicalTrials.gov) ★
- [ ] `get_trial_details` (ClinicalTrials.gov) ★
- [ ] `search_guidance` (FDA/ICH index) ★

### Phase 3: Polish (Week 3)
- [ ] Documentation + examples
- [ ] Error handling + rate limit handling
- [ ] Open source release

**★ = Our differentiators vs existing FDA MCP servers**

**Total: ~2-3 weeks to functional server with 8 focused tools.**

---

## Summary

**8 tools, focused on drug development regulatory intelligence:**

| Tool | Data Source | Returns | Differentiator? |
|------|-------------|---------|-----------------|
| `search_approved_drugs` | openFDA | List of drugs | |
| `get_drug_details` | openFDA + Drugs@FDA | Drug info + **review URLs** | ★ |
| `get_drug_label` | openFDA | Label content | |
| `search_adverse_events` | openFDA FAERS | Event counts | |
| `get_safety_signals` | openFDA FAERS | **Aggregated signals** | ★ |
| `search_clinical_trials` | ClinicalTrials.gov | Trial list | ★ |
| `get_trial_details` | ClinicalTrials.gov | Protocol details | ★ |
| `search_guidance` | FDA/ICH index | Guidance list + **URLs** | ★ |

**5 of 8 tools are things existing FDA MCP servers don't have.**

**Not included (available in other servers, not critical for IND work):**
- NDC directory, drug recalls, drug shortages
- Device tools (510k, classifications, MDR, recalls)

**Key insight:** The MCP server is a **search index** for regulatory intelligence, not a general FDA data wrapper. Agent fetches what it needs.

---

## Open Source Strategy

This could be a great open source project:
- Useful to anyone working with FDA data
- Marketing for Flint (attribution in README)
- Community contributions for edge cases
- Establishes Flint as a thought leader in regulatory AI

**License:** MIT or Apache 2.0

**Repo:** `github.com/flint-ai/fda-mcp` (or similar)
