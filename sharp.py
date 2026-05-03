# Extracts FHIR context headers from PromptOpinion platform.
# PromptOpinion injects these headers automatically when SHARP Context is enabled.
# This server never does OAuth — it just reads the forwarded context.

from fastmcp import Context

def get_sharp_context(ctx: Context) -> dict:
    """Read FHIR context headers from PromptOpinion platform.
    
    Supports both PromptOpinion's official headers (X-Patient-ID, X-FHIR-Server-URL, X-FHIR-Access-Token)
    and legacy SHARP headers for backwards compatibility.
    """
    try:
        request = ctx.get_http_request()
        headers = request.headers
    except (ValueError, AttributeError):
        headers = {}
    
    # HTTP headers are case-insensitive, check all variations
    def get_header(possible_names):
        for name in possible_names:
            if name in headers:
                return headers[name]
        return ""
    
    patient_id = get_header(["x-patient-id", "X-Patient-ID", "x-sharp-patient-id"])
    fhir_url = get_header(["x-fhir-server-url", "X-FHIR-Server-URL", "x-sharp-fhir-server-url"])
    token = get_header(["x-fhir-access-token", "X-FHIR-Access-Token", "x-sharp-fhir-access-token"])
    
    return {
        "patient_id": patient_id,
        "fhir_url": fhir_url or "https://r4.smarthealthit.org",
        "token": token,
    }
