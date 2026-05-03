import httpx

TIMEOUT = 10

async def get_patient_conditions(patient_id: str, fhir_url: str, token: str = "") -> dict:
    """
    Fetch active conditions for a patient from a FHIR R4 server.
    Returns a result dict with 'conditions' list and 'error' key if something went wrong.
    Never raises — caller checks result['error'].
    """
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    url = f"{fhir_url}/Condition?patient={patient_id}&clinical-status=active"
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=headers, timeout=TIMEOUT)
            r.raise_for_status()
            bundle = r.json()
        conditions = []
        for entry in bundle.get("entry", []):
            resource = entry.get("resource", {})
            cc = resource.get("code", {})
            text = cc.get("text") or (cc.get("coding", [{}])[0].get("display", ""))
            if text:
                conditions.append(text)
        return {"conditions": conditions, "error": None}
    except httpx.TimeoutException:
        return {"conditions": [], "error": f"FHIR server timed out after {TIMEOUT}s — server may be down, not a patient data issue"}
    except httpx.HTTPStatusError as e:
        return {"conditions": [], "error": f"FHIR HTTP {e.response.status_code}: {e.response.text[:200]}"}
    except Exception as e:
        return {"conditions": [], "error": f"FHIR fetch failed: {str(e)}"}

async def get_patient_demographics(patient_id: str, fhir_url: str, token: str = "") -> dict:
    """Fetch patient demographics from FHIR R4. Returns dict with patient fields or error."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    url = f"{fhir_url}/Patient/{patient_id}"
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=headers, timeout=TIMEOUT)
            r.raise_for_status()
            p = r.json()
        name_entry = p.get("name", [{}])[0]
        given = " ".join(name_entry.get("given", []))
        family = name_entry.get("family", "")
        addr = p.get("address", [{}])[0]
        return {
            "name": f"{given} {family}".strip() or None,
            "birthDate": p.get("birthDate"),
            "gender": p.get("gender"),
            "city": addr.get("city"),
            "state": addr.get("state"),
            "error": None,
        }
    except Exception as e:
        return {"name": None, "birthDate": None, "gender": None, "city": None, "state": None, "error": str(e)}
