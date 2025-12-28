"""FDA MCP Server - Regulatory intelligence for drug development."""

from fastmcp import FastMCP

from .tools.drugs import search_approved_drugs, get_drug_details, get_drug_label
from .tools.safety import search_adverse_events, get_safety_signals
from .tools.trials import search_clinical_trials, get_trial_details
from .tools.guidance import search_guidance

# Create the MCP server
mcp = FastMCP(
    "fda",
    instructions=(
        "Search FDA regulatory data for drug development: approved drugs, "
        "safety reports, clinical trials, and guidance. Returns URLs to documents "
        "for the agent to fetch with WebFetch."
    ),
)

# Register drug tools
mcp.tool(search_approved_drugs)
mcp.tool(get_drug_details)
mcp.tool(get_drug_label)

# Register safety tools
mcp.tool(search_adverse_events)
mcp.tool(get_safety_signals)

# Register clinical trials tools
mcp.tool(search_clinical_trials)
mcp.tool(get_trial_details)

# Register guidance tool
mcp.tool(search_guidance)


def main():
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
