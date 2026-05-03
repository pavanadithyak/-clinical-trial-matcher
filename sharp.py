# Extracts SHARP healthcare context headers from every MCP tool call.
# SHARP = Standardised Healthcare Agent Remote Protocol.
# The host (Prompt Opinion platform) injects these headers automatically.
# This server never does OAuth — it just reads the forwarded context.

from fastmcp import Context

def get_sharp_context(ctx: Context) -> dict:
    """Read SHARP headers from request context. Returns defaults if absent."""
    try:
        request = ctx.get_http_request()
        headers = request.headers
    except (ValueError, AttributeError):
        headers = {}
    return {
        "patient_id": headers.get("x-sharp-patient-id", ""),
        "fhir_url": headers.get("x-sharp-fhir-server-url", "https://r4.smarthealthit.org"),
        "token": headers.get("x-sharp-fhir-access-token", ""),
    }
