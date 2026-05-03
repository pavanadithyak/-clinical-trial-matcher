import re

def explain_eligibility(trial: dict) -> str:
    """
    Extract and simplify eligibility criteria from a trial study dict.
    Returns plain-language bullet points a clinician can scan quickly.
    No LLM call needed — structured parsing of the raw text.
    """
    protocol = trial.get("protocolSection", {})
    eligibility = protocol.get("eligibilityModule", {})
    raw = eligibility.get("eligibilityCriteria", "")

    if not raw:
        return "No eligibility criteria available for this trial."

    # Split on common section headers
    sections = re.split(r"(?i)(inclusion criteria|exclusion criteria)", raw)
    output = []
    current_section = "Criteria"

    for chunk in sections:
        chunk = chunk.strip()
        if not chunk:
            continue
        if re.match(r"(?i)inclusion criteria", chunk):
            current_section = "INCLUSION (patient must have)"
        elif re.match(r"(?i)exclusion criteria", chunk):
            current_section = "EXCLUSION (patient must NOT have)"
        else:
            output.append(f"\n{current_section}:")
            # Extract numbered/bulleted items
            items = re.split(r"\n\s*[\d\-\*\•]+\.?\s+", chunk)
            for item in items:
                item = item.strip()
                if len(item) > 10:
                    output.append(f"  • {item[:300]}")

    return "\n".join(output) if output else raw[:500]
