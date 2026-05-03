import httpx
from functools import lru_cache
import time

CT_BASE = "https://clinicaltrials.gov/api/v2/studies"

# Simple in-memory cache: (condition, location) → (timestamp, results)
# Prevents rate limiting when multiple judges test simultaneously
_cache: dict = {}
CACHE_TTL = 300  # 5 minutes

async def search_clinical_trials(
    condition: str,
    location: str = "",
    max_results: int = 10
) -> dict:
    """
    Search ClinicalTrials.gov API v2 for recruiting trials.
    Returns dict with 'studies' list and 'error' key.
    Results cached 5 minutes to prevent rate limiting.
    """
    cache_key = f"{condition}|{location}|{max_results}"
    now = time.time()
    if cache_key in _cache:
        ts, data = _cache[cache_key]
        if now - ts < CACHE_TTL:
            return data

    params = {
        "query.cond": condition,
        "filter.overallStatus": "RECRUITING",
        "pageSize": max_results,
        "fields": "NCTId,BriefTitle,Phase,EligibilityCriteria,LocationCity,LocationState,OverallContactName,OverallContactPhone",
    }
    if location:
        params["query.locn"] = location

    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(CT_BASE, params=params, timeout=15, headers={"User-Agent": "ClinicalTrialMatcher/1.0"})
            r.raise_for_status()
            data = r.json()
        result = {"studies": data.get("studies", []), "error": None}
        _cache[cache_key] = (now, result)
        return result
    except httpx.TimeoutException:
        return {"studies": [], "error": "ClinicalTrials.gov timed out"}
    except Exception as e:
        return {"studies": [], "error": str(e)}

async def get_trial_by_nct(nct_id: str) -> dict:
    """Fetch full trial details by NCT ID (e.g. NCT04280705)."""
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{CT_BASE}/{nct_id}", timeout=15)
            r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e), "nct_id": nct_id}
