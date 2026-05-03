import os
import asyncio
from dotenv import load_dotenv
from fastmcp import FastMCP, Context
from fastmcp.settings import Settings

from sharp import get_sharp_context
from tools.fhir import get_patient_conditions, get_patient_demographics
from tools.trials import search_clinical_trials, get_trial_by_nct
from tools.eligibility import explain_eligibility

load_dotenv()

# DEMO_MODE: uses hardcoded fixture patient — no FHIR server needed.
# Set DEMO_MODE=true in .env when recording demo video to guarantee
# conditions are available regardless of public FHIR sandbox status.
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"

FIXTURE_PATIENT = {
    "patient_id": "demo-patient-001",
    "conditions": ["Type 2 Diabetes Mellitus", "Essential Hypertension"],
    "demographics": {
        "name": "Demo Patient",
        "birthDate": "1965-04-12",
        "gender": "male",
        "city": "Austin",
        "state": "TX",
    },
}

settings = Settings(sse_path="/sse")
mcp = FastMCP("clinical-trial-matcher", settings=settings)

# Add PromptOpinion FHIR context extension support
# This modifies the initialize response to include the ai.promptopinion/fhir-context extension
# ServerCapabilities has extra="allow", so we can add arbitrary fields like "extensions"
original_create = mcp._mcp_server.create_initialization_options

def custom_create_initialization_options(*args, **kwargs):
    options = original_create(*args, **kwargs)
    # Add the extensions field to capabilities
    if not hasattr(options.capabilities, 'extensions'):
        setattr(options.capabilities, 'extensions', {})
    options.capabilities.extensions = {
        "ai.promptopinion/fhir-context": {
            "scopes": [
                {"name": "patient/Patient.rs", "required": True},
                {"name": "patient/Condition.rs"}
            ]
        }
    }
    return options

mcp._mcp_server.create_initialization_options = custom_create_initialization_options


@mcp.tool()
async def match_trials_for_patient(ctx: Context, patient_id: str = "") -> dict:
    """
    Find recruiting clinical trials matching this patient's active conditions.
    Reads patient context from SHARP headers automatically when called from
    the Prompt Opinion platform. Pass patient_id explicitly for direct testing.
    Returns ranked trial matches across the patient's top 3 active conditions.
    """
    if DEMO_MODE:
        pid = FIXTURE_PATIENT["patient_id"]
        conditions = FIXTURE_PATIENT["conditions"]
    else:
        sharp = get_sharp_context(ctx)
        pid = patient_id or sharp["patient_id"]
        if not pid:
            return {"error": "No patient_id provided and no SHARP context found. Pass patient_id explicitly or ensure the Prompt Opinion platform is injecting SHARP headers."}
        result = await get_patient_conditions(pid, sharp["fhir_url"], sharp["token"])
        if result["error"]:
            return {"error": result["error"], "note": "This is a server connectivity issue, not a missing-conditions issue."}
        conditions = result["conditions"]
        if not conditions:
            return {"patient_id": pid, "error": "No active conditions found for this patient in FHIR.", "conditions": []}

    all_studies = []
    seen_nct = set()
    for cond in conditions[:3]:
        r = await search_clinical_trials(cond, max_results=5)
        for study in r.get("studies", []):
            nct = study.get("protocolSection", {}).get("identificationModule", {}).get("nctId", "")
            if nct and nct not in seen_nct:
                seen_nct.add(nct)
                all_studies.append(study)

    return {
        "patient_id": pid,
        "demo_mode": DEMO_MODE,
        "conditions_searched": conditions,
        "trial_count": len(all_studies),
        "trials": all_studies,
    }


@mcp.tool()
async def search_trials(condition: str, location: str = "", max_results: int = 10) -> dict:
    """
    Search ClinicalTrials.gov for recruiting trials by condition and optional location.
    Example: condition='type 2 diabetes', location='Texas', max_results=10.
    Results are cached 5 minutes to prevent API rate limiting.
    """
    r = await search_clinical_trials(condition, location=location, max_results=max_results)
    return {
        "condition": condition,
        "location": location or "any",
        "count": len(r.get("studies", [])),
        "trials": r.get("studies", []),
        "error": r.get("error"),
    }


@mcp.tool()
async def get_trial_details(nct_id: str) -> dict:
    """
    Get full details for a specific trial by NCT ID.
    Example: nct_id='NCT04280705'.
    Returns complete protocol including eligibility, sites, contacts, and phase.
    """
    return await get_trial_by_nct(nct_id)


@mcp.tool()
async def get_patient_summary(ctx: Context, patient_id: str = "") -> dict:
    """
    Get a summary of the current patient: demographics and active conditions.
    Reads from SHARP context headers when called from Prompt Opinion platform.
    Use this before match_trials_for_patient to preview what will be searched.
    """
    if DEMO_MODE:
        return {
            "patient_id": FIXTURE_PATIENT["patient_id"],
            "demo_mode": True,
            "demographics": FIXTURE_PATIENT["demographics"],
            "conditions": FIXTURE_PATIENT["conditions"],
            "condition_count": len(FIXTURE_PATIENT["conditions"]),
        }

    sharp = get_sharp_context(ctx)
    pid = patient_id or sharp["patient_id"]
    if not pid:
        return {"error": "No patient_id found in SHARP context or arguments."}

    demographics_result, conditions_result = await asyncio.gather(
        get_patient_demographics(pid, sharp["fhir_url"], sharp["token"]),
        get_patient_conditions(pid, sharp["fhir_url"], sharp["token"]),
    )
    return {
        "patient_id": pid,
        "demo_mode": False,
        "demographics": demographics_result,
        "conditions": conditions_result["conditions"],
        "condition_count": len(conditions_result["conditions"]),
        "error": conditions_result["error"] or demographics_result.get("error"),
    }


@mcp.tool()
async def explain_trial_eligibility(nct_id: str) -> dict:
    """
    Explain the eligibility criteria for a specific trial in plain language.
    Splits raw criteria text into clear inclusion and exclusion bullet points
    a clinician can scan in seconds. Provide the NCT ID from search results.
    """
    trial = await get_trial_by_nct(nct_id)
    if "error" in trial:
        return trial
    plain = explain_eligibility(trial)
    protocol = trial.get("protocolSection", {})
    id_module = protocol.get("identificationModule", {})
    return {
        "nct_id": nct_id,
        "title": id_module.get("briefTitle", ""),
        "eligibility_plain": plain,
    }


# Health check endpoint — keeps Render.com free tier warm,
# lets Prompt Opinion verify server is alive before tool invocation.
@mcp.custom_route("/health", methods=["GET"])
async def health_check(request):
    from starlette.responses import JSONResponse
    return JSONResponse({"status": "ok", "tools": 5, "demo_mode": DEMO_MODE})


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    print(f"Starting clinical-trial-matcher on port {port}")
    print(f"Demo mode: {DEMO_MODE}")
    print(f"Health check: http://localhost:{port}/health")
    print(f"MCP SSE endpoint: http://localhost:{port}/sse")
    mcp.run(transport="sse", host="0.0.0.0", port=port)
